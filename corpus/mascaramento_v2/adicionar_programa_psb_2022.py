"""Acrescenta ao corpus o "Manifesto e Programa do PSB", aprovado no XV Congresso (30/04/2022).

Uso, na pasta coleta_documentos_partidarios (a que tem dados_tcc):
    python mascaramento_v2/adicionar_programa_psb_2022.py

O que faz:
 1. baixa o PDF para dados_tcc/pdfs/PSB_programa_20220430.pdf (pula se ja existir);
 2. extrai e limpa o texto com as mesmas funcoes do coletar_e_tratar.py, tira as listas de
    nomes do livreto (ficha tecnica e nominata do Diretorio) e grava
    dados_tcc/textos/limpos/PSB_programa_20220430_limpo.txt;
 3. acrescenta o documento (D079) ao catalogo_documentos.csv e ao dados_tcc/documentos.csv,
    se ainda nao estiver la;
 4. roda o remascarar.py, que mascara o texto, refaz as pastas por rodada e o
    trechos_treino_v2.jsonl. O manifesto de 1985 deixa de valer para 2022.

Se o download falhar, abra o link (URL abaixo) no navegador, salve o PDF em dados_tcc/pdfs/ com o
nome PSB_programa_20220430.pdf e rode o script de novo.
"""
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import coletar_e_tratar as ct  # noqa: E402

URL = "https://www.autorreformapsb.com.br/wp-content/uploads/2022/07/Manifesto_e_Programa_do_PSB.pdf"
ARQ = "PSB_programa_20220430.pdf"
LINHA = dict(doc_id="D079", sigla="PSB", onda=2022, tipo="programa",
             titulo="Manifesto e Programa do PSB (XV Congresso Constituinte da Autorreforma)",
             data_documento="2022-04-30", url=URL, fonte="Site da Autorreforma do PSB",
             status="link_verificado", arquivo=ARQ,
             observacao="aprovado no XV Congresso (28 a 30/04/2022); substitui o manifesto de 1985")


def cortar_listas(texto):
    """Tira do livreto as partes que so listam pessoas: ficha catalografica, ficha tecnica
    (Executiva Nacional, comissao, creditos de imagens) e a nominata do Diretorio Nacional,
    Conselho de Etica e delegados. Sao centenas de nomes sem conteudo programatico."""
    i = texto.find("Liberdade sem socialismo")
    if i > 0:
        texto = texto[i:]
    texto = re.sub(r"Ficha T[ée]cnica PARTIDO SOCIALISTA BRASILEIRO.*?(?=Os socialistas brasileiros devem pensar)",
                   "", texto, count=1, flags=re.S)
    texto = re.sub(r"\n\s*Diret[óo]rio Nacional - 2022/2025.*?(?=Da Esquerda Democr[áa]tica ao Partido)",
                   "\n", texto, count=1, flags=re.S)
    return texto


def main():
    saida = Path("dados_tcc")
    pdf = saida / "pdfs" / ARQ
    if not (pdf.exists() and pdf.stat().st_size > 0):
        import requests
        try:
            import truststore
            truststore.inject_into_ssl()
        except ImportError:
            pass
        s = requests.Session()
        s.headers["User-Agent"] = ct.USER_AGENT
        print("Baixando", URL)
        ct._baixar_pdf(URL, pdf, s)
    print(f"PDF: {pdf} ({pdf.stat().st_size // 1024} KB)")

    paginas, pendentes = ct.extrair_paginas(pdf, saida / "ocr_cache")
    limpo = cortar_listas(ct.limpar(paginas, "programa"))
    palavras, acentos, lixo = ct.qualidade(limpo)
    print(f"{len(paginas)} paginas, {pendentes} sem texto, {palavras} palavras, "
          f"{acentos:.0f} acentos/mil, {lixo:.0f} lixo/mil")
    # paginas "sem texto" aqui sao capas e separadores do livreto; o texto embutido e mantido.
    # So para se o documento inteiro parecer escaneado.
    if palavras < 1000 or acentos < 60:
        sys.exit("O PDF parece escaneado: rode o coletar_e_tratar.py com --ocr antes.")
    (saida / "textos" / "limpos" / (Path(ARQ).stem + "_limpo.txt")).write_text(limpo, encoding="utf-8")

    cat = pd.read_csv("catalogo_documentos.csv", dtype=str)
    if ARQ not in set(cat.arquivo.fillna("")):
        cat = pd.concat([cat, pd.DataFrame([{k: LINHA[k] for k in cat.columns if k in LINHA}])], ignore_index=True)
        cat.to_csv("catalogo_documentos.csv", index=False, encoding="utf-8")
        print("Acrescentado ao catalogo_documentos.csv")

    docs = pd.read_csv(saida / "documentos.csv", dtype=str)
    if ARQ not in set(docs.arquivo.fillna("")):
        rot = pd.read_csv("rotulos_especialistas.csv")
        r = rot[(rot.sigla == "PSB") & (rot.onda == 2022)].iloc[0]
        nova = dict(LINHA, paginas=len(paginas), paginas_sem_texto=pendentes, palavras=palavras,
                    acentos_por_mil=round(acentos), lixo_por_mil=round(lixo), situacao="ok",
                    ideologia_media=r.ideologia_media, ideologia_dp=r.ideologia_dp,
                    n_respostas=r.n_respostas, objetivo_predominante=r.objetivo_predominante,
                    fold=ct.fold_do_partido("PSB"), texto_repetido_em_outra_onda=False)
        docs = pd.concat([docs, pd.DataFrame([{k: nova.get(k, "") for k in docs.columns}])], ignore_index=True)
        docs.to_csv(saida / "documentos.csv", index=False, encoding="utf-8")
        print("Acrescentado ao dados_tcc/documentos.csv")

    subprocess.run([sys.executable, str(AQUI / "remascarar.py")], check=True)


if __name__ == "__main__":
    main()
