"""Lista nomes de pessoas que sobraram nos textos mascarados, para revisao manual.

Usa o reconhecimento de entidades (NER) do spaCy em portugues. Nao altera nenhum texto:
so gera uma tabela para voce decidir o que acrescentar em nomes_lideres.txt
(ou em nomes_manter.txt, se o nome deve continuar no texto).

Instalar uma vez:
    pip install spacy
    python -m spacy download pt_core_news_lg
Uso:
    python mascaramento_v2/revisar_nomes_ner.py dados_tcc/textos/mascarados_v2
Grava nomes_para_revisar.csv (nome, ocorrencias, documentos), do mais ao menos frequente.
"""
import collections
import csv
import re
import sys
from pathlib import Path

import spacy

PARTICULAS = {"de", "da", "do", "dos", "das", "e", "di"}


def parece_nome(txt):
    palavras = [p for p in txt.split() if p.lower() not in PARTICULAS]
    if not palavras or len(palavras) > 7 or "[" in txt:
        return False
    # nomes de verdade: palavras so com letras, com inicial maiuscula ou tudo em maiusculas
    return all(re.fullmatch(r"[A-ZÀ-Ú][a-zà-ú'’]+|[A-ZÀ-Ú]{3,}", p) for p in palavras)


def main(pasta, saida="nomes_para_revisar.csv", manter=str(Path(__file__).resolve().parent / "nomes_manter.txt")):
    manter = {l.strip().lower() for l in Path(manter).read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.startswith("#")} if Path(manter).exists() else set()
    nlp = spacy.load("pt_core_news_lg", disable=["parser", "lemmatizer"])
    cont, docs = collections.Counter(), collections.defaultdict(set)
    for f in sorted(Path(pasta).glob("*.txt")):
        texto = f.read_text(encoding="utf-8")
        for i in range(0, len(texto), 100_000):
            for ent in nlp(texto[i:i + 100_000]).ents:
                nome = " ".join(ent.text.split())
                if ent.label_ == "PER" and parece_nome(nome) and nome.lower() not in manter:
                    cont[nome] += 1
                    docs[nome].add(f.name.split("_")[0])
    with open(saida, "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        w.writerow(["nome", "ocorrencias", "documentos"])
        for nome, n in cont.most_common():
            w.writerow([nome, n, " ".join(sorted(docs[nome]))])
    print(f"{len(cont)} nomes candidatos gravados em {saida}")


if __name__ == "__main__":
    main(*sys.argv[1:2] or ["dados_tcc/textos/mascarados_v2"])
