"""Extrai (com OCR quando preciso), limpa e mascara (v2) os documentos pos-2022.

Uso (na pasta coleta_documentos_partidarios, a que tem dados_tcc):
    python pos_2022/processar_pos_2022.py [--ocr] [--prazo-ocr SEGUNDOS]
Le    pos_2022/catalogo_pos_2022.csv e dados_tcc/pdfs/
Grava dados_tcc/textos/limpos/*_limpo.txt, dados_tcc/textos/mascarados_v2/*_mascarado.txt,
      dados_tcc/textos/mascarados_v2_por_rodada/pos_2022/, dados_tcc/documentos_pos_2022.csv
      e dados_tcc/trechos_teste_pos_2022.jsonl (sem rotulo: a rodada 2026 do survey ainda nao saiu).
Nao altera documentos.csv nem trechos_treino*.jsonl.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import pandas as pd

aqui = Path(__file__).resolve().parent
sys.path.insert(0, str(aqui.parent / "mascaramento_v2"))
import coletar_e_tratar as ct  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--saida", default="dados_tcc")
ap.add_argument("--ocr", action="store_true")
ap.add_argument("--prazo-ocr", type=int, default=0)
a = ap.parse_args()

v2 = aqui.parent / "mascaramento_v2"
print(ct.carregar_pessoas(v2 / "nomes_lideres.txt"), "pessoas,", ct.carregar_fundacoes(v2 / "fundacoes_partidarias.txt"),
      "fundacoes,", ct.carregar_documentos(v2 / "documentos_partidarios.txt"), "documentos")
saida = Path(a.saida)
pdfs, cache_ocr = saida / "pdfs", saida / "ocr_cache"
limpos, masc_dir = saida / "textos" / "limpos", saida / "textos" / "mascarados_v2"
rodada = saida / "textos" / "mascarados_v2_por_rodada" / "pos_2022"
for p in (limpos, masc_dir, rodada, cache_ocr):
    p.mkdir(parents=True, exist_ok=True)
prazo = time.time() + a.prazo_ocr if a.prazo_ocr else None
import re  # noqa: E402
CORRECOES = [(re.compile(x.split("\t")[0]), x.split("\t")[1].strip())
             for x in (aqui / "correcoes_ocr.tsv").read_text(encoding="utf-8").splitlines()
             if x.strip() and not x.startswith("#")]

cat = pd.read_csv(aqui / "catalogo_pos_2022.csv", dtype=str).fillna("")


def tirar_copia_repetida(texto):
    """Alguns PDFs do TSE trazem o estatuto registrado duas vezes (ex.: PP 2025). Corta a 2a copia:
    procura a 1a linha longa que reaparece e, se 80%+ das linhas longas dali em diante ja apareceram
    antes, descarta o texto a partir dela."""
    linhas = texto.splitlines()
    longas = [(i, l.strip()) for i, l in enumerate(linhas) if len(l.strip()) > 80]
    vistos = set()
    for k, (i, l) in enumerate(longas):
        if l in vistos:
            resto = [x for _, x in longas[k:]]
            antes = {x for _, x in longas[:k]}
            if sum(x in antes for x in resto) >= 0.8 * len(resto):
                return "\n".join(linhas[:i]).strip(), True
        vistos.add(l)
    return texto, False


docs, n = [], 0
with open(saida / "trechos_teste_pos_2022.jsonl", "w", encoding="utf-8") as fo:
    for _, r in cat.iterrows():
        info = r.to_dict()
        arq = pdfs / r.arquivo
        if not arq.exists():
            info["situacao"] = "sem_arquivo"; docs.append(info); continue
        pags, pend = ct.extrair_paginas(arq, cache_ocr, a.ocr, prazo)
        limpo, cortou = tirar_copia_repetida(ct.limpar(pags, r.tipo))
        if cortou:
            print(f"  copia repetida removida em {r.arquivo}")
        masc = ct.mascarar(limpo, r.sigla)
        for rx, marca in CORRECOES:
            masc = rx.sub(marca, masc)
        stem = Path(r.arquivo).stem
        (limpos / f"{stem}_limpo.txt").write_text(limpo, encoding="utf-8")
        (masc_dir / f"{stem}_mascarado.txt").write_text(masc, encoding="utf-8")
        (rodada / f"{stem}_mascarado.txt").write_text(masc, encoding="utf-8")
        _, ac, lixo = ct.qualidade(limpo)
        info.update(paginas=len(pags), paginas_sem_texto=pend, palavras=len(masc.split()),
                    acentos_por_mil=round(ac), lixo_por_mil=round(lixo),
                    sha1=hashlib.sha1(masc.encode()).hexdigest(),
                    situacao="ok" if pend <= 0.2 * len(pags) and ac >= 60 else "precisa_ocr",
                    fold=ct.fold_do_partido(r.sigla))
        docs.append(info)
        if info["situacao"] == "ok":
            for i, tr in enumerate(ct.trechos(masc)):
                fo.write(json.dumps(dict(id=f"{r.doc_id}_{i:03d}", doc_id=r.doc_id, sigla=r.sigla, onda=int(r.onda),
                                         tipo=r.tipo, fold=info["fold"], rotulo=None, texto=tr), ensure_ascii=False) + "\n")
                n += 1
        print(f"  {info['situacao']:12} {r.arquivo}: {len(pags)} pags, {pend} sem texto, {info['palavras']} palavras")
pd.DataFrame(docs).to_csv(saida / "documentos_pos_2022.csv", index=False, encoding="utf-8")
print(f"{n} trechos de teste em {saida / 'trechos_teste_pos_2022.jsonl'}")
