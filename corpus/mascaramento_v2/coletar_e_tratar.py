"""
Coleta e tratamento de documentos partidarios (2018-2022) para o TCC.

Etapas
  1. download   - baixa os PDFs listados em catalogo_documentos.csv para <saida>/pdfs/
  2. extracao   - extrai o texto de cada PDF (pypdf)
  3. limpeza    - remove cabecalhos/rodapes repetidos, numeros de pagina, despachos do TSE
  4. mascaramento - troca nomes, siglas e numeros dos partidos por [PARTIDO]
  5. rotulagem  - junta a media dos especialistas (rotulos_especialistas.csv) por sigla + onda
  6. trechos    - divide cada documento em trechos para treino, com dobra (fold) por partido

Uso (Windows, Linux ou Mac):
    pip install requests pypdf pandas truststore
    python coletar_e_tratar.py                      # roda tudo
    python coletar_e_tratar.py --pular-download     # so processa PDFs que ja estao em pdfs/
    python coletar_e_tratar.py --pular-download --ocr   # faz OCR das paginas escaneadas (precisa de
                                                        # tesseract com idioma "por" e pdftoppm/poppler)
O OCR fica guardado em <saida>/ocr_cache/ e e reaproveitado nas proximas execucoes,
mesmo em um computador sem tesseract.

Se o download de algum arquivo falhar (o site do TSE as vezes recusa acessos
automaticos), abra o link no navegador, salve o PDF em <saida>/pdfs/ com o nome
indicado em <saida>/falhas_download.csv e rode de novo com --pular-download.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    sys.exit("Instale as dependencias: pip install requests pypdf pandas")

USER_AGENT = "TCC-coleta-documentos-partidarios/1.0 (pesquisa academica)"
N_FOLDS = 5
TAM_TRECHO = 400        # palavras por trecho
SOBREPOSICAO = 50       # palavras repetidas entre trechos vizinhos

# ---------------------------------------------------------------------------
# 1. Download
# ---------------------------------------------------------------------------

def _baixar_pdf(url, destino, sessao, tentativas=4):
    """Download em blocos (aguenta PDFs escaneados de 50-90 MB) com novas tentativas."""
    ultimo = None
    for n in range(1, tentativas + 1):
        try:
            with sessao.get(url, stream=True, timeout=(30, 300)) as r:
                r.raise_for_status()
                tmp = destino.with_suffix(".parcial")
                with open(tmp, "wb") as f:
                    for bloco in r.iter_content(1 << 20):
                        f.write(bloco)
                esperado = int(r.headers.get("Content-Length") or 0)
                if esperado and tmp.stat().st_size < esperado:
                    raise IOError(f"incompleto: {tmp.stat().st_size} de {esperado} bytes")
                tmp.replace(destino)
                return r.url
        except Exception as e:  # noqa: BLE001
            ultimo = e
            print(f"    tentativa {n} falhou: {str(e)[:80]}")
            time.sleep(5 * n)
    raise ultimo


def baixar(url, destino, sessao):
    """Baixa url em destino. Paginas do Plone (TSE) que devolvem HTML sao seguidas
    ate o link do arquivo (@@download / @@display-file / .pdf)."""
    final = _baixar_pdf(url, destino, sessao)
    if destino.read_bytes()[:4] != b"%PDF":
        html = destino.read_text(encoding="utf-8", errors="ignore")
        destino.unlink()
        m = re.search(r'href="([^"]+(?:@@download|@@display-file)[^"]*)"', html) or \
            re.search(r'href="([^"]+\.pdf)"', html, re.I)
        if not m:
            raise ValueError("a resposta nao e um PDF e nao contem link para o arquivo")
        _baixar_pdf(urljoin(final, m.group(1)), destino, sessao)
        if destino.read_bytes()[:4] != b"%PDF":
            destino.unlink()
            raise ValueError("o link encontrado tambem nao devolveu um PDF")


def etapa_download(cat, pasta_pdfs, pasta_saida):
    import requests
    try:  # usa os certificados do Windows/Mac (resolve "CERTIFICATE_VERIFY_FAILED" em alguns sites)
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass
    sessao = requests.Session()
    sessao.headers["User-Agent"] = USER_AGENT
    falhas = []
    unicos = cat[cat.url.notna() & (cat.url != "")].drop_duplicates("url")
    for _, row in unicos.iterrows():
        destino = pasta_pdfs / row.arquivo
        if destino.exists() and destino.stat().st_size > 0:
            continue
        try:
            baixar(row.url, destino, sessao)
            print(f"  ok   {row.arquivo}")
        except Exception as e:  # noqa: BLE001
            print(f"  FALHA {row.arquivo}: {e}")
            falhas.append(dict(arquivo=row.arquivo, url=row.url, erro=str(e)))
        time.sleep(1.5)  # educado com os servidores
    with open(pasta_saida / "falhas_download.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["arquivo", "url", "erro"])
        w.writeheader(); w.writerows(falhas)
    print(f"Download: {len(unicos) - len(falhas)}/{len(unicos)} arquivos. Falhas em falhas_download.csv")

# ---------------------------------------------------------------------------
# 2-3. Extracao e limpeza
# ---------------------------------------------------------------------------

LINHAS_RUIDO = re.compile(
    r"(RELATOR|RELATORA|REQUERENTE|ADVOGAD|MINISTR[OA]\b|AC[ÓO]RD[ÃA]O|PETI[ÇC][ÃA]O|"
    r"REGISTRO DE PARTIDO POL[ÍI]TICO|DJe|PJe|Documento assinado|Assinado eletronicamente|"
    r"Num\.\s*\d+\s*-\s*P[áa]g|N[úu]mero do documento|Este documento foi gerado|"
    r"TABELI|CART[ÓO]RIO|Of[íi]cio de Registro|Registro Civil|Pessoas? Jur[íi]dicas?|PROTOCOLO|"
    r"microfilm|Selo|SEDE NACIONAL|\bCEP\b|\bFone\b|\bTel\.?:|Aut[êe]ntic|RASURA|reprodu[çc][ãa]o fiel|"
    r"Escrevente|Substitut[oa]\b|Registro de T[íi]tulos|Confere com o original|"
    r"https?://|www\.|@)", re.I)

# --- OCR (opcional): usado so nas paginas sem texto ou com texto ilegivel ---
OCR_DPI = 250
RE_ACENTO = re.compile(r"[áéíóúâêôãõçÁÉÍÓÚÂÊÔÃÕÇ]")
RE_LIXO = re.compile(r"[~!|<>{}\[\]\\]|[a-zà-ú][0-9]|[0-9][a-zà-ú]{2}|[a-z][A-Z]{2}")


def qualidade(texto):
    """(palavras, acentos por mil, lixo por mil). Portugues normal: 150-220 acentos/mil."""
    w = [x for x in texto.split() if not RE_LINHA_CARIMBO.search(x)]
    if not w:
        return 0, 0, 0
    return len(w), 1000 * sum(bool(RE_ACENTO.search(x)) for x in w) / len(w), \
        1000 * sum(bool(RE_LIXO.search(x)) for x in w) / len(w)


RE_LINHA_CARIMBO = re.compile(r"pje\.tse|ConsultaDocumento|\d{15,}")


def pagina_ruim(texto):
    corpo = "\n".join(l for l in texto.splitlines() if not LINHAS_RUIDO.search(l))
    n, acentos, lixo = qualidade(corpo)
    return n < 40 or (n >= 80 and acentos < 100) or lixo > 60


def ocr_disponivel():
    import shutil
    return shutil.which("tesseract") and shutil.which("pdftoppm")


def ocr_pagina(pdf, n, pasta_tmp):
    import subprocess
    base = pasta_tmp / f"p{n}"
    subprocess.run(["pdftoppm", "-r", str(OCR_DPI), "-f", str(n), "-l", str(n), "-gray", "-png",
                    "-singlefile", str(pdf), str(base)], check=True, capture_output=True)
    img = base.with_suffix(".png")
    r = subprocess.run(["tesseract", str(img), "stdout", "-l", "por", "--psm", "1"],
                       check=True, capture_output=True)
    img.unlink(missing_ok=True)
    return r.stdout.decode("utf-8", errors="ignore")


def extrair_paginas(caminho, pasta_cache=None, usar_ocr=False, prazo=None):
    """Texto por pagina. Paginas ruins sao lidas do cache de OCR (dados_tcc/ocr_cache)
    ou, se --ocr estiver ligado e houver tesseract, passam por OCR em portugues."""
    import tempfile
    leitor = PdfReader(str(caminho))
    paginas, pendentes = [], 0
    for i, p in enumerate(leitor.pages, 1):
        try:
            txt = p.extract_text() or ""
        except Exception:  # noqa: BLE001
            txt = ""
        if pagina_ruim(txt) and pasta_cache is not None:
            cache = pasta_cache / f"{Path(caminho).stem}_p{i:03d}.txt"
            if cache.exists():
                txt = cache.read_text(encoding="utf-8")
            elif usar_ocr and (prazo is None or time.time() < prazo):
                with tempfile.TemporaryDirectory() as tmp:
                    txt = ocr_pagina(caminho, i, Path(tmp))
                cache.write_text(txt, encoding="utf-8")
            else:
                pendentes += 1
        paginas.append(txt)
    return paginas, pendentes


RE_ESTRUTURA = re.compile(
    r"^(Art\.?\s*\d|§|Par[áa]grafo|CAP[ÍI]TULO|T[ÍI]TULO|SE[ÇC][ÃA]O|Se[çc][ãa]o|SUBSE|"
    r"[IVXL]{1,6}\s*[-–—.)]|[a-z]\)|\d{1,3}\s*[.)–-]\s|•|-\s)")
RE_SIMBOLO = re.compile(r"[\"'`|*_=~^<>{}\\—]")


def _limpar_tokens(s):
    """Remove fragmentos de OCR: tokens so de simbolos ou com 2+ simbolos estranhos."""
    toks = [t for t in s.split() if not re.fullmatch(r"[\W_]+", t) or t in ("§", "-", "–")]
    toks = [t for t in toks if len(RE_SIMBOLO.findall(t)) < 2]
    return " ".join(toks)


MARCAS_DESPACHO = [
    r"este Tribunal", r"Tribunal Superior Eleitoral", r"\bdeferi", r"\bRelat(or|ora)\b", r"\bMinistr[oa]s?\b",
    r"\bvoto\b", r"Em sess[ãa]o", r"\bRequerente\b", r"\bEMENTA\b", r"anota[çc][ãa]o", r"unanimidade",
    r"Procurador", r"Certid[ãa]o", r"\bPJe\b", r"Secretaria Judici[áa]ria", r"Ac[óo]rd[ãa]o", r"Peti[çc][ãa]o",
]
RE_MARCAS = [re.compile(m, re.I) for m in MARCAS_DESPACHO]
RE_LINHA_ART = re.compile(r"^\s*Art(igo|\.|\s)", re.I | re.M)


def pagina_de_despacho(texto):
    """Pagina do despacho/certidao do TSE: varias marcas de decisao e poucos artigos."""
    marcas = sum(bool(r.search(texto)) for r in RE_MARCAS)
    artigos = len(RE_LINHA_ART.findall(texto))
    return marcas >= 3 and artigos <= 2


RE_INICIO_ESTATUTO = re.compile(
    r"(^|\n)\s*(ESTATUTO\b(?!S?,)|E S T A T U T O|T[ÍI]TULO\s+(I|1)\b|CAP[ÍI]TULO\s+(I|1)\b|PRE[ÂA]MBULO|"
    r"Art(igo|\.)?\s*[1lI]\s*[º°o.ª:–-])")


def _artigos(texto):
    return len(RE_LINHA_ART.findall(texto))


def tirar_despacho(paginas, max_ini=6, max_fim=3):
    """Remove as paginas do despacho/certidao do TSE no inicio e no fim do PDF do estatuto."""
    n = len(paginas)
    desp = [i for i in range(min(max_ini, n - 1)) if pagina_de_despacho(paginas[i])]
    ini = 0
    # corta ate a ultima pagina de despacho se a maioria das anteriores tambem for despacho
    if desp and len(desp) >= 0.5 * (desp[-1] + 1):
        ini = desp[-1] + 1
        # o despacho as vezes continua numa pagina sem marcas: avanca ate o inicio do estatuto
        for k in range(ini, min(ini + 3, n)):
            if RE_INICIO_ESTATUTO.search(paginas[k]):
                if all(_artigos(paginas[i]) <= 2 for i in range(ini, k)):
                    ini = k
                break
    fim = n
    while fim - 1 > ini and n - fim < max_fim and pagina_de_despacho(paginas[fim - 1]):
        fim -= 1
    return paginas[ini:fim]


def _linha_util(s):
    letras = sum(c.isalpha() for c in s)
    return letras >= 3 and letras / max(len(s), 1) >= 0.5


def limpar(paginas, tipo=""):
    if tipo == "estatuto":
        paginas = tirar_despacho(paginas)
    # linhas que se repetem em muitas paginas = cabecalho/rodape
    contagem = Counter()
    for pg in paginas:
        contagem.update({l.strip() for l in pg.splitlines() if l.strip()})
    limite = max(3, int(0.3 * len(paginas)))
    repetidas = {l for l, n in contagem.items() if n >= limite and len(l) < 150}

    linhas = []
    for pg in paginas:
        for l in pg.splitlines():
            s = l.strip()
            if not s or s in repetidas:
                continue
            if re.fullmatch(r"(p[áa]g(ina)?\.?\s*)?\d{1,4}(\s*(de|/|\|)\s*\d{1,4})?", s, re.I):
                continue  # numero de pagina
            if LINHAS_RUIDO.search(s) and len(s) < 220:
                continue  # despacho/carimbo do TSE, cartorio, assinaturas, enderecos
            s = _limpar_tokens(s)
            if not _linha_util(s):
                continue  # restos de carimbo, pontuacao solta
            linhas.append(s)

    # estatutos baixados do TSE comecam com o despacho do tribunal: corta ate o inicio do estatuto
    # junta linhas quebradas no meio da frase
    unidas = []
    for s in linhas:
        if unidas:
            ant = unidas[-1]
            titulo = ant.isupper() and len(ant) < 120
            if not titulo and not RE_ESTRUTURA.match(s) and not re.search(r"[.:;!?]$", ant):
                unidas[-1] = re.sub(r"-$", "", ant) + ("" if ant.endswith("-") else " ") + s
                continue
        unidas.append(s)
    texto = "\n".join(unidas)
    texto = re.sub(r"(?<![R\w])\$\s?(\d)", r"§ \1", texto)  # OCR le "§" como "$" (preserva R$)
    texto = re.sub(r"[ \t]+", " ", texto)
    return unicodedata.normalize("NFC", texto).strip()


# ---------------------------------------------------------------------------
# 4. Mascaramento da identidade partidaria
# ---------------------------------------------------------------------------

# Nomes por extenso: case-insensitive. Siglas: case-sensitive (evita apagar palavras
# comuns como "podemos", "cidadania", "solidariedade", "novo", "rede", "agir").
NOMES = [
    "Partido dos Trabalhadores", "Partido da Social Democracia Brasileira",
    "Partido do Movimento Democr[áa]tico Brasileiro", "Movimento Democr[áa]tico Brasileiro",
    "Partido Democr[áa]tico Trabalhista", "Partido Comunista do Brasil", "Partido Socialista Brasileiro",
    "Partido Trabalhista Crist[ãa]o", "Partido da Mobiliza[çc][ãa]o Nacional", "Partido Popular Socialista",
    "Partido Verde", "Partido Trabalhista do Brasil", "Partido Progressista", "Progressistas",
    "Partido Socialista dos Trabalhadores Unificado", "Partido Comunista Brasileiro",
    "Partido Renovador Trabalhista Brasileiro", "Partido Social Democrata Crist[ãa]o", "Democracia Crist[ãa]",
    "Partido da Causa Oper[áa]ria", "Partido Trabalhista Nacional", "Partido Republicano Brasileiro",
    "Partido Socialismo e Liberdade", "Partido da Rep[úu]blica", "Partido Liberal", "Partido Social Democr[áa]tico",
    "Rede Sustentabilidade", "Partido Novo", "Partido da Mulher Brasileira", "Unidade Popular",
    "Uni[ãa]o Brasil", "Democratas", "Partido Social Liberal", "Partido Trabalhista Brasileiro",
    "Partido Ecol[óo]gico Nacional", "Partido Republicano da Ordem Social", "Partido Social Crist[ãa]o",
    "Partido Humanista da Solidariedade", "Partido Republicano Progressista", "Partido P[áa]tria Livre",
    "Partido Renova[çc][ãa]o Democr[áa]tica", "Movimento Democr[áa]tico",
    "Partido de Reedifica[çc][ãa]o da Ordem Nacional", "Partido Miss[ãa]o", "Esquerda Democr\\w{0,2}[áa]tica",
    "Uni[ãa]o 44", "Cidadania 23", "Podemos 19", "Republicanos 10", "Solidariedade 77", "Avante 70",
]
SIGLAS = [
    "PT", "PSDB", "PMDB", "MDB", "PDT", "PCdoB", "PCd0B", "PC do B", "UNIAS BRASIL", "PSB", "PTC", "AGIR", "PMN", "MOBILIZA",
    "PPS", "CIDADANIA", "PV", "AVANTE", "PTdoB", "PT do B", "PP", "PROGRESSISTAS", "PSTU", "PCB", "PRTB",
    "PSDC", "DC", "PCO", "PODEMOS", "PODE", "PTN", "PRB", "REPUBLICANOS", "PSOL", "PR", "PL", "PSD",
    "SOLIDARIEDADE", "SD", "NOVO", "REDE", "PMB", "DEMOCRATA", "UP", "UNI[ÃA]O BRASIL", "DEM",
    "PSL", "PTB", "PATRIOTA", "PATRI", "PEN", "PROS", "PSC", "PHS", "PRP", "PPL", "PRD", "PRONA", "MISS[ÃA]O",
]
GENTILICOS = r"\b(petistas?|tucan[oa]s?|emedebistas?|pedetistas?|psolistas?|pessebistas?|peemedebistas?|comunas)\b"

RE_NOMES = re.compile(r"\b(" + "|".join(sorted(NOMES, key=len, reverse=True)) + r")\b", re.I)
RE_SIGLAS = re.compile(r"(?<![\w-])(" + "|".join(sorted(SIGLAS, key=len, reverse=True)) + r")(?![A-Za-zÀ-ú-])")
RE_GENT = re.compile(GENTILICOS, re.I)
RE_NUMERO = re.compile(r"\b(n[úu]mero|legenda|n[ºo°]\.?)\s*(\d{2})\b", re.I)
RE_URL = re.compile(r"(https?://\S+|www\.\S+|\S+@\S+\.\S+)")


# --- Pessoas e fundacoes (versao 2 do mascaramento) ----------------------------
# Os nomes ficam em arquivos editaveis: nomes_lideres.txt (pessoas -> [PESSOA]) e
# fundacoes_partidarias.txt (fundacoes, institutos, escolas e editoras -> [FUNDACAO]).
# A busca e tolerante ao que o OCR faz com os nomes:
#   - ignora acentos ("Joao" = "João") e aceita espaco ausente ou duplicado entre palavras;
#   - nomes compostos ignoram maiusculas/minusculas;
#   - nomes de uma palavra so (ex.: "Covas", "Lula") exigem inicial maiuscula ou tudo em
#     maiusculas, para nao apagar palavras comuns ("covas", "lula");
#   - palavras com 6+ letras aceitam 1 caractere errado ("Guimaraes" lido como "Guimarãcs").

RE_PESSOAS = None
RE_FUNDACOES = None
_ACENTOS = {
    "a": "aáàâãä", "e": "eéèêë", "i": "iíìîï", "o": "oóòôõö", "u": "uúùûü", "c": "cç", "n": "nñ",
}
_BASE = {ch: base for base, grupo in _ACENTOS.items() for ch in grupo}


def _classe(ch):
    base = _BASE.get(ch.lower())
    if base is None:
        return re.escape(ch)
    grupo = _ACENTOS[base]
    return "[" + grupo + grupo.upper() + "]"


def _palavra(p, tolerante):
    letras = [_classe(c) for c in p]
    if not tolerante or sum(c.isalpha() for c in p) < 6:
        return "".join(letras)
    # 1 erro de OCR em qualquer posicao, menos a primeira: letra trocada, sobrando ou faltando
    variantes = {"".join(letras)}
    for i in range(1, len(p)):
        variantes.add("".join(letras[:i]) + r"\S" + "".join(letras[i + 1:]))  # trocada
        variantes.add("".join(letras[:i]) + "".join(letras[i + 1:]))  # faltando
        variantes.add("".join(letras[:i]) + r"\S" + "".join(letras[i:]))  # sobrando
    variantes.add("".join(letras) + r"[^\W\d_]")  # letra sobrando no fim
    return "(?:" + "|".join(sorted(variantes, key=len, reverse=True)) + ")"


def _padrao_nome(nome, tolerante=True, sep=r"[\s\-–]*"):
    # sep padrao aceita espaco ausente ("UlyssesGuimarães"); nomes de partido usam sep obrigatorio
    partes = nome.split()
    return sep.join(_palavra(p, tolerante) for p in partes)


def _ler_lista(caminho):
    p = Path(caminho)
    if not p.exists():
        return []
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]


def _compilar(nomes):
    compostos = [n for n in nomes if len(n.split()) > 1]
    simples = [n for n in nomes if len(n.split()) == 1]
    pads = []
    if compostos:
        alt = "|".join(_padrao_nome(n) for n in sorted(compostos, key=len, reverse=True))
        pads.append(re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)", re.I))
    if simples:
        formas = set()
        for n in simples:
            for f in {n[:1].upper() + n[1:], n.upper()} if not n.isupper() else {n}:
                formas.add(_padrao_nome(f, tolerante=len(n) >= 7))
        alt = "|".join(sorted(formas, key=len, reverse=True))
        pads.append(re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)"))
    return pads


def carregar_pessoas(caminho):
    global RE_PESSOAS
    nomes = _ler_lista(caminho)
    RE_PESSOAS = _compilar(nomes) if nomes else None
    return len(nomes)


def carregar_fundacoes(caminho):
    global RE_FUNDACOES
    linhas = _ler_lista(caminho)
    nomes = [l for l in linhas if not l.startswith("=")]
    siglas = [l[1:].strip() for l in linhas if l.startswith("=")]
    pads = []
    if nomes:
        alt = "|".join(_padrao_nome(n) for n in sorted(nomes, key=len, reverse=True))
        pads.append(re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)", re.I))
    if siglas:
        pads.append(re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, siglas)) + r")(?![\w-])"))
    RE_FUNDACOES = pads or None
    return len(linhas)


# Nomes do proprio partido que sao palavras comuns ("Novo", "Rede", "Avante"...): so sao
# mascarados no documento do proprio partido, nas formas "Capitalizada" e MAIUSCULA, e
# tambem com um caractere trocado (erros de OCR como "Bodemos" ou "MOYIMENTO").
ALIASES = {
    "PODE": ["Podemos"], "REPUBLICANOS": ["Republicanos", "Republicano"], "PRB": ["Republicano"],
    "AVANTE": ["Avante"], "NOVO": ["Novo"], "CIDADANIA": ["Cidadania"], "PPS": ["Popular Socialista"],
    "SOLIDARIEDADE": ["Solidariedade"], "PP": ["Progressistas", "Progressista"], "AGIR": ["Agir"],
    "PTC": ["Trabalhista Cristão"], "PMN": ["Mobiliza", "Mobilização Nacional"], "REDE": ["Rede", "Sustentabilidade"],
    "PMB": ["Democrata", "Mulher Brasileira"], "UNIAO": ["União Brasil"], "MDB": ["Movimento Democrático"],
    "UP": ["Unidade Popular"], "PL": ["Liberal"], "PR": ["República"], "PCdoB": ["Comunista do Brasil"],
    "PCB": ["Comunista Brasileiro"], "PCO": ["Causa Operária"], "PSTU": ["Socialista dos Trabalhadores"],
    "PDT": ["Democrático Trabalhista"], "PSB": ["Socialista Brasileiro"], "PSDB": ["Social Democracia"],
    "PSD": ["Social Democrático"], "PSOL": ["Socialismo e Liberdade"], "PV": ["Verde"], "DC": ["Democracia Cristã"],
    "PRTB": ["Renovador Trabalhista"], "PT": ["Trabalhadores"],
    "PRD": ["Renovação Democrática"], "MISSAO": ["Missão"],  # partidos criados depois de 2022
}


def _variantes(palavra):
    formas = {palavra[:1].upper() + palavra[1:], palavra.upper()}
    pads = set()
    for f in formas:
        pads.add(re.escape(f))
        if len(f) >= 5:  # tolera 1 caractere errado de OCR (a 1a letra continua maiuscula)
            pads.add(r"[A-ZÀ-Ú]" + re.escape(f[1:]))
            pads.update(re.escape(f[:i]) + r"\S" + re.escape(f[i + 1:]) for i in range(1, len(f)))
    return pads


def re_proprio(sigla):
    pads = set()
    for nome in ALIASES.get(sigla, []):
        partes = nome.split()
        if len(partes) == 1:
            pads |= _variantes(nome)
        else:  # nome composto: cada palavra pode ter um erro de OCR
            pads.add(r"\s+".join("(" + "|".join(sorted(_variantes(p))) + ")" for p in partes))
    if sigla == "PT":  # "Trabalhadores" e palavra comum: so a forma do nome do partido
        pads = {r"Partido\s+dos\s+(" + "|".join(sorted(_variantes("Trabalhadores"))) + ")"}
    if sigla == "PL":
        pads = {r"Partido\s+(" + "|".join(sorted(_variantes("Liberal"))) + ")"}
    if not pads:
        return None
    return re.compile(r"(?<![\w])(" + "|".join(sorted(pads, key=len, reverse=True)) + r")(?![\w])")


# Regras de contexto, para nomes que nao estao na lista (ou que o OCR deformou demais):
#  1. depois de tratamento abreviado de cargo ("Dep.", "Sen.", "Gov.", "Pref.", "Ver.");
#  2. dentro de listas de nomes: um item entre dois [PESSOA] separados por virgula,
#     com 2 a 8 palavras de inicial maiuscula, particulas (de, da...) ou iniciais ("A.");
#  3. "Instituto/Fundação [PESSOA] ..." vira [FUNDACAO].
_NOME_PROPRIO = r"[A-ZÀ-Ú][a-zà-ú'’]+"
_TOKEN_NOME = r"(?:" + _NOME_PROPRIO + r"|d[aeo]s?|e|[A-Za-z]\.)"
RE_TRATAMENTO = re.compile(
    r"\b((?:Dep|Sen|Gov|Pref|Ver|Dra?|Profa?)\.\s*(?:(?:fed|est)\.\s*)?)(" + _NOME_PROPRIO + r"(?:\s+" + _TOKEN_NOME + r"){0,4}\s+" + _NOME_PROPRIO + r")")
RE_ITEM_LISTA = re.compile(
    r"(\[PESSOA\],\s*)(" + _NOME_PROPRIO + r"(?:\s+" + _TOKEN_NOME + r"){0,6}\s+" + _NOME_PROPRIO + r")(\s*,?\s*\[PESSOA\])")
RE_INST_PESSOA = re.compile(r"\b(?:Funda\S{1,3}o|Institut\S|In\dturno)\s+\[PESSOA\]", re.I)


RE_DOCUMENTOS = None


def carregar_documentos(caminho):
    """Documentos fundadores que identificam o partido (ex.: Cartas de Lisboa e de Mendes) -> [DOCUMENTO]."""
    global RE_DOCUMENTOS
    nomes = _ler_lista(caminho)
    RE_DOCUMENTOS = None
    if nomes:
        alt = "|".join(_padrao_nome(n, sep=r"[\s\-–]+") for n in sorted(nomes, key=len, reverse=True))
        RE_DOCUMENTOS = re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)", re.I)
    return len(nomes)


def mascarar_contexto(t):
    t = RE_TRATAMENTO.sub(lambda m: m.group(1) + "[PESSOA]", t)
    for _ in range(5):  # repete: cada passada pode criar novos vizinhos [PESSOA]
        novo = RE_ITEM_LISTA.sub(lambda m: m.group(1) + "[PESSOA]" + m.group(3), t)
        if novo == t:
            break
        t = novo
    return RE_INST_PESSOA.sub("[FUNDACAO]", t)


# Enderecos de site e e-mail deformados pelo OCR ("pdt.ora.br", "secretarianacional&pdt.org.br",
# "www,.podemos.org.br"): qualquer palavra com cara de dominio vira [URL].
RE_DOMINIO = re.compile(r"\S*(?:www|\.(?:org|ora|vrg|or|com|gov|net|jus|ius)\b|\.br\b)\S*", re.I)
RE_EMAIL_OCR = re.compile(r"\S*[@©]\S*(?:\s+(?:org|com|ora)\W{0,2}\s?br\b)?|\S+\s+(?:org|com|ora)\W{0,2}\s?br\b", re.I)
# sigla em minusculas colada ao numero de legenda ("pv43", "prb10", "psol50"), comum em e-mails
RE_SIGLA_NUM = re.compile(r"\b(?:" + "|".join(sorted({x.lower() for x in SIGLAS if x.isalpha()}, key=len, reverse=True)) + r")\d{2}\b", re.I)


def _nomes_planos():
    # NOMES tem trechos como "Democr[áa]tico"; aqui vira o texto simples "Democrático"
    return [re.sub(r"\[(.)(.)\]", r"\1", n) for n in NOMES]


# Nomes compostos de partido deformados pelo OCR: 1 erro por palavra longa ("Partido Libera"),
# uma palavra ilegivel em nomes longos ("Partido Renovador Triâ Brasileiro") ou a ultima
# palavra cortada ("PARTIDO DEMOCRÁTICO TRABALH").
# Nomes de uma palavra so ("Democratas") ficam de fora para nao apagar palavras comuns.
RE_NOMES_OCR = None


def _re_nomes_ocr():
    global RE_NOMES_OCR
    if RE_NOMES_OCR is None:
        compostos = [n for n in _nomes_planos() if len(n.split()) > 1]
        sep = r"[\s\-–]+"
        pads = [_padrao_nome(n, sep=sep) for n in compostos]
        for n in compostos:
            ps = n.split()
            # "Partido ..." com 4+ palavras: uma palavra pode estar ilegivel ("Partido da Sc Democracia Brasileira")
            if ps[0] == "Partido" and len(ps) >= 4:
                for i in range(1, len(ps)):
                    if len(ps[i]) > 3:
                        pads.append(sep.join(r"\S+" if j == i else _palavra(p, True) for j, p in enumerate(ps)))
            # 3+ palavras: a ultima pode estar cortada no fim da linha ("PARTIDO DEMOCRÁTICO TRABALH")
            if len(ps) >= 3 and len(ps[-1]) >= 8:
                pads.append(sep.join(_palavra(p, True) for p in ps[:-1]) + sep + _palavra(ps[-1][:5], False) + r"\w*")
        alt = "|".join(sorted(pads, key=len, reverse=True))
        RE_NOMES_OCR = re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)", re.I)
    return RE_NOMES_OCR


def mascarar(texto, sigla=None):
    t = RE_URL.sub("[URL]", texto)
    t = RE_DOMINIO.sub("[URL]", t)
    t = RE_EMAIL_OCR.sub("[URL]", t)
    t = RE_SIGLA_NUM.sub("[URL]", t)
    for rx in RE_FUNDACOES or []:  # antes das pessoas: "Fundação Perseu Abramo" vira um marcador so
        t = rx.sub("[FUNDACAO]", t)
    if RE_DOCUMENTOS is not None:
        t = RE_DOCUMENTOS.sub("[DOCUMENTO]", t)
    proprio = re_proprio(sigla) if sigla else None
    if proprio is not None:
        t = proprio.sub("[PARTIDO]", t)
    for rx in RE_PESSOAS or []:
        t = rx.sub("[PESSOA]", t)
    t = RE_NOMES.sub("[PARTIDO]", t)
    t = _re_nomes_ocr().sub("[PARTIDO]", t)
    t = RE_SIGLAS.sub("[PARTIDO]", t)
    t = RE_GENT.sub("[MEMBRO_PARTIDO]", t)
    t = RE_NUMERO.sub(lambda m: m.group(1) + " [NUM]", t)
    t = re.sub(r"(\[PARTIDO\][\s/\-–]*){2,}", "[PARTIDO] ", t)
    t = mascarar_contexto(t)
    t = re.sub(r"(\[PESSOA\][\s,;/\-–]*){2,}", "[PESSOA] ", t)  # listas de nomes viram um marcador so
    return t

# ---------------------------------------------------------------------------
# 5-6. Rotulos, trechos e dobras
# ---------------------------------------------------------------------------

def fold_do_partido(sigla):
    # mesmo partido sempre na mesma dobra -> validacao cruzada sem vazamento de identidade
    return int(hashlib.md5(sigla.encode()).hexdigest(), 16) % N_FOLDS


def trechos(texto, tam=TAM_TRECHO, sob=SOBREPOSICAO):
    palavras = texto.split()
    if not palavras:
        return []
    passo = tam - sob
    return [" ".join(palavras[i:i + tam]) for i in range(0, max(len(palavras) - sob, 1), passo)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogo", default="catalogo_documentos.csv")
    ap.add_argument("--rotulos", default="rotulos_especialistas.csv")
    ap.add_argument("--saida", default="dados_tcc")
    ap.add_argument("--pular-download", action="store_true")
    ap.add_argument("--nomes", default="nomes_lideres.txt", help="lista de pessoas a mascarar")
    ap.add_argument("--fundacoes", default="fundacoes_partidarias.txt", help="fundacoes e institutos a mascarar")
    ap.add_argument("--documentos", default="documentos_partidarios.txt", help="documentos fundadores a mascarar")
    ap.add_argument("--ocr", action="store_true",
                    help="faz OCR (tesseract + pdftoppm, idioma por) nas paginas sem texto legivel")
    ap.add_argument("--prazo-ocr", type=int, default=0,
                    help="segundos maximos de OCR nesta execucao (0 = sem limite); o cache permite continuar depois")
    a = ap.parse_args()

    saida = Path(a.saida); pdfs = saida / "pdfs"; cache_ocr = saida / "ocr_cache"
    dir_limpos = saida / "textos" / "limpos"; dir_mascarados = saida / "textos" / "mascarados_v2"  # v2: nao sobrescreve a versao anterior
    for p in (pdfs, dir_limpos, dir_mascarados, cache_ocr):
        p.mkdir(parents=True, exist_ok=True)
    cat = pd.read_csv(a.catalogo, dtype=str).fillna("")
    cat["onda"] = cat["onda"].astype(int)
    rot = pd.read_csv(a.rotulos)
    print(f"{carregar_pessoas(a.nomes)} nomes de pessoas, {carregar_fundacoes(a.fundacoes)} fundacoes e "
          f"{carregar_documentos(a.documentos)} documentos carregados para mascaramento")

    if not a.pular_download:
        print("[1] Download"); etapa_download(cat, pdfs, saida)

    if a.ocr and not ocr_disponivel():
        sys.exit("--ocr pedido, mas tesseract/pdftoppm nao foram encontrados no PATH")
    prazo = time.time() + a.prazo_ocr if a.prazo_ocr else None
    print("[2-4] Extracao, OCR (se preciso), limpeza e mascaramento")
    cache, docs = {}, []
    for _, row in cat.iterrows():
        info = row.to_dict()
        arq = pdfs / row.arquivo if row.arquivo else None
        if not arq or not arq.exists():
            info.update(situacao="sem_arquivo"); docs.append(info); continue
        if row.arquivo not in cache:
            try:
                pags, pendentes = extrair_paginas(arq, cache_ocr, a.ocr, prazo)
            except Exception as e:  # noqa: BLE001
                cache[row.arquivo] = dict(erro=str(e)); pags = None
            if pags is not None:
                bruto = "\n".join(pags)
                limpo = limpar(pags, row.tipo)
                masc = mascarar(limpo, row.sigla)
                (dir_limpos / (Path(row.arquivo).stem + "_limpo.txt")).write_text(limpo, encoding="utf-8")
                (dir_mascarados / (Path(row.arquivo).stem + "_mascarado.txt")).write_text(masc, encoding="utf-8")
                _, acentos, lixo = qualidade(limpo)
                cache[row.arquivo] = dict(
                    paginas=len(pags), paginas_sem_texto=pendentes, chars_brutos=len(bruto),
                    palavras=len(masc.split()), acentos_por_mil=round(acentos), lixo_por_mil=round(lixo),
                    precisa_ocr=pendentes > 0.2 * len(pags) or acentos < 60,
                    sha1=hashlib.sha1(masc.encode()).hexdigest(), texto=masc)
        c = cache[row.arquivo]
        if "erro" in c:
            info.update(situacao="erro_extracao", erro=c["erro"])
        else:
            info.update({k: v for k, v in c.items() if k != "texto"})
            info["situacao"] = "precisa_ocr" if c["precisa_ocr"] else "ok"
        docs.append(info)

    docs = pd.DataFrame(docs)
    docs = docs.merge(rot[["sigla", "onda", "ideologia_media", "ideologia_dp", "n_respostas", "objetivo_predominante"]],
                      on=["sigla", "onda"], how="left")
    docs["fold"] = docs["sigla"].map(fold_do_partido)
    if "sha1" in docs:
        docs["texto_repetido_em_outra_onda"] = docs.duplicated(["sigla", "sha1"], keep=False) & docs["sha1"].notna()
    docs.drop(columns=[c for c in ["precisa_ocr"] if c in docs]).to_csv(
        saida / "documentos_v2.csv", index=False, encoding="utf-8")

    print("[5-6] Trechos rotulados")
    n = 0
    with open(saida / "trechos_treino_v2.jsonl", "w", encoding="utf-8") as f:
        for _, d in docs[docs.situacao == "ok"].iterrows():
            for i, tr in enumerate(trechos(cache[d.arquivo]["texto"])):
                f.write(json.dumps(dict(
                    id=f"{d.doc_id}_{i:03d}", doc_id=d.doc_id, sigla=d.sigla, onda=int(d.onda), tipo=d.tipo,
                    fold=int(d.fold), rotulo=float(d.ideologia_media), rotulo_dp=float(d.ideologia_dp),
                    texto=tr), ensure_ascii=False) + "\n")
                n += 1

    resumo = docs.groupby(["onda", "situacao"]).size().unstack(fill_value=0)
    print(resumo.to_string())
    print(f"\n{n} trechos gravados em {saida / 'trechos_treino_v2.jsonl'}")
    print(f"Tabela por documento: {saida / 'documentos_v2.csv'}")


if __name__ == "__main__":
    main()
