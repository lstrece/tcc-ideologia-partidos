"""Refaz so o mascaramento, a partir dos textos limpos ja gerados (sem baixar PDFs nem OCR).

Uso (na pasta coleta_documentos_partidarios, a que tem a pasta dados_tcc):
    python mascaramento_v2/remascarar.py
Le   dados_tcc/textos/limpos/*_limpo.txt e dados_tcc/documentos.csv
Grava dados_tcc/textos/mascarados_v2/*_mascarado.txt e dados_tcc/trechos_treino_v2.jsonl
Nao altera a pasta mascarados/ nem o trechos_treino.jsonl da versao anterior.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

import coletar_e_tratar as ct


CORTE = {2018: "2018-07-31", 2022: "2022-07-31"}  # mes de aplicacao de cada rodada do survey
CARREGAM = {"programa", "manifesto"}  # tipos que continuam valendo ate serem substituidos


def atribuir_rodadas(docs, rotulos):
    """Regra de rodadas (decidida por Larissa em 08/12/2026).

    - Estatutos: mantem a coluna onda do documentos.csv (versao mais recente aprovada ate 31/07
      do ano da rodada; um estatuto que nao mudou ja aparece nas duas rodadas).
    - Demais documentos: entram na primeira rodada cujo survey e posterior a sua data
      (o que sai depois do survey vai para a rodada seguinte; depois de 31/07/2022 = pos_2022).
    - Programas e manifestos continuam valendo nas rodadas seguintes enquanto o partido nao
      tiver outro programa ou manifesto mais recente (ficam nas duas rodadas se nao mudaram).
    Devolve uma linha por documento e rodada, com o rotulo daquela rodada.
    """
    docs = docs.copy()
    est = docs[(docs.tipo == "estatuto") | (docs.arquivo == "")]
    outros = docs[(docs.tipo != "estatuto") & (docs.arquivo != "")].drop_duplicates("arquivo")
    novas = []
    for _, d in outros.iterrows():
        data = str(d.data_documento)[:10]
        rodadas = [r for r, c in sorted(CORTE.items()) if data <= c]
        if not rodadas:
            ondas = [int(d.onda)] if int(d.onda) > 2022 else [2026]  # periodo de teste, sem rotulo
        elif d.tipo in CARREGAM:
            # programa e manifesto contam como o mesmo tipo: um "Manifesto e Programa" novo
            # substitui tanto o programa quanto o manifesto antigos
            mais_novos = outros[(outros.sigla == d.sigla) & (outros.tipo.isin(CARREGAM))
                                & (outros.data_documento.astype(str) > data)]
            ondas = [r for r in rodadas if not any(str(x)[:10] <= CORTE[r] for x in mais_novos.data_documento)]
        else:
            ondas = rodadas[:1]
        for k, onda in enumerate(ondas):
            linha = d.to_dict()
            linha["onda"] = onda
            if k > 0 or onda != int(d.onda):
                linha["doc_id"] = f"{d.doc_id}_r{onda}"
            novas.append(linha)
    res = pd.concat([est, pd.DataFrame(novas)], ignore_index=True)
    res["onda"] = res["onda"].astype(int)
    rot = rotulos[["sigla", "onda", "ideologia_media", "ideologia_dp"]]
    res = res.drop(columns=[c for c in ["ideologia_media", "ideologia_dp"] if c in res]).merge(
        rot, on=["sigla", "onda"], how="left")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default="dados_tcc")
    ap.add_argument("--limpos", default=None, help="pasta dos *_limpo.txt (padrao: <saida>/textos/limpos)")
    ap.add_argument("--destino", default=None, help="pasta de saida (padrao: <saida>/textos/mascarados_v2)")
    ap.add_argument("--documentos", default=None, help="documentos.csv (padrao: <saida>/documentos.csv)")
    ap.add_argument("--rotulos", default="rotulos_especialistas.csv")
    aqui = Path(__file__).resolve().parent
    ap.add_argument("--nomes", default=str(aqui / "nomes_lideres.txt"))
    ap.add_argument("--fundacoes", default=str(aqui / "fundacoes_partidarias.txt"))
    ap.add_argument("--cartas", default=str(aqui / "documentos_partidarios.txt"), help="documentos fundadores a mascarar")
    a = ap.parse_args()

    saida = Path(a.saida)
    limpos = Path(a.limpos) if a.limpos else saida / "textos" / "limpos"
    destino = Path(a.destino) if a.destino else saida / "textos" / "mascarados_v2"
    destino.mkdir(parents=True, exist_ok=True)
    docs = pd.read_csv(a.documentos or saida / "documentos.csv", dtype={"arquivo": str, "data_documento": str}).fillna(
        {"arquivo": "", "data_documento": ""})

    print(f"{ct.carregar_pessoas(a.nomes)} pessoas, {ct.carregar_fundacoes(a.fundacoes)} fundacoes e "
          f"{ct.carregar_documentos(a.cartas)} documentos carregados")
    textos = {}
    for _, d in docs[docs.arquivo != ""].drop_duplicates("arquivo").iterrows():
        stem = Path(d.arquivo).stem
        f = limpos / f"{stem}_limpo.txt"
        if not f.exists():
            continue
        masc = ct.mascarar(f.read_text(encoding="utf-8"), d.sigla)
        (destino / f"{stem}_mascarado.txt").write_text(masc, encoding="utf-8")
        textos[d.arquivo] = masc
    print(f"{len(textos)} textos mascarados em {destino}")

    # Copia por rodada do survey, usando a coluna "onda" do documentos.csv. Um texto usado nas
    # duas rodadas (estatuto que nao mudou entre 2018 e 2022) aparece nas duas pastas.
    # Documentos com onda depois de 2022 (periodo de teste, sem rotulo) vao para pos_2022.
    docs = atribuir_rodadas(docs, pd.read_csv(a.rotulos))
    docs[[c for c in docs.columns if c != "sha1"]].sort_values(["onda", "sigla", "doc_id"]).to_csv(
        saida / "documentos_rodadas_v2.csv", index=False, encoding="utf-8")
    por_rodada = destino.parent / (destino.name + "_por_rodada")
    # refaz rodada_2018/ e rodada_2022/ do zero, para nao sobrar texto de uma atribuicao antiga.
    # pos_2022/ NAO e tocada aqui: ela e gerada pelo pos_2022/processar_pos_2022.py.
    for f in por_rodada.glob("rodada_*/*_mascarado.txt"):
        f.unlink()
    for _, d in docs[docs.arquivo.isin(list(textos))].iterrows():
        onda = int(d.onda)
        if onda > 2022:
            continue  # periodo de teste: fica a cargo do processar_pos_2022.py
        pasta = por_rodada / f"rodada_{onda}"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / f"{Path(d.arquivo).stem}_mascarado.txt").write_text(textos[d.arquivo], encoding="utf-8")
    (por_rodada / "pos_2022").mkdir(parents=True, exist_ok=True)
    for p in sorted(x for x in por_rodada.iterdir() if x.is_dir()):
        print(f"  {p.name}: {len(list(p.glob('*.txt')))} textos")

    n = 0
    with open(saida / "trechos_treino_v2.jsonl", "w", encoding="utf-8") as fo:
        for _, d in docs[(docs.situacao == "ok") & (docs.onda <= 2022)].iterrows():
            if d.arquivo not in textos or pd.isna(d.ideologia_media):
                continue
            for i, tr in enumerate(ct.trechos(textos[d.arquivo])):
                fo.write(json.dumps(dict(
                    id=f"{d.doc_id}_{i:03d}", doc_id=d.doc_id, sigla=d.sigla, onda=int(d.onda), tipo=d.tipo,
                    fold=int(d.fold), rotulo=float(d.ideologia_media), rotulo_dp=float(d.ideologia_dp),
                    texto=tr), ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} trechos gravados em {saida / 'trechos_treino_v2.jsonl'}")


if __name__ == "__main__":
    sys.exit(main())
