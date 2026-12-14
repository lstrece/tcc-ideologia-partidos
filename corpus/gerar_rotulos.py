"""Gera rotulos_especialistas.csv a partir dos microdados do survey de especialistas.

Entrada: df_experts.csv (Bolognesi, Ribeiro e Codato; Harvard Dataverse,
         doi:10.7910/DVN/MFIXKW). Os microdados NAO sao redistribuidos neste
         repositorio: baixe o arquivo no Dataverse e informe o caminho.
Saida:   rotulos_especialistas.csv (uma linha por partido e rodada: media,
         mediana e desvio-padrao da escala 0-10, n de respostas e objetivo
         predominante).

Uso: python gerar_rotulos.py caminho/para/df_experts.csv [saida.csv]
"""
import sys

import pandas as pd

SIGLAS = {  # chave do survey -> sigla usada no corpus
    "p_cdo_b": "PCdoB", "sdd": "SOLIDARIEDADE", "progressistas": "PP", "progre": "PP",
    "patri": "PATRIOTA", "cdd": "CIDADANIA", "podemos": "PODE", "rep": "REPUBLICANOS",
}
OBJ = {"progressistas": "progre"}  # chaves que mudam entre ideol_ e obj_


def main(entrada, saida):
    d = pd.read_csv(entrada, sep=";", encoding="utf-8-sig", dtype=str)
    linhas = []
    for col in [c for c in d.columns if c.startswith("ideol_")]:
        _, aa, chave = col.split("_", 2)
        x = pd.to_numeric(d[col], errors="coerce").dropna()
        obj_col = f"obj_{aa}_{OBJ.get(chave, chave)}"
        o = d[obj_col].dropna() if obj_col in d else pd.Series(dtype=str)
        o = o[o.isin(["policy-seeking", "office-seeking", "vote-seeking"])]
        vc = o.value_counts()
        linhas.append(dict(
            onda=2000 + int(aa), chave_survey=chave, sigla=SIGLAS.get(chave, chave.upper()),
            ideologia_media=round(x.mean(), 3), ideologia_mediana=float(x.median()),
            ideologia_dp=round(x.std(), 3), n_respostas=len(x),
            objetivo_predominante=vc.index[0] if len(vc) else "",
            objetivo_pct=round(100 * vc.iloc[0] / len(o), 1) if len(vc) else None))
    r = pd.DataFrame(linhas).sort_values(["onda", "ideologia_media"])
    r.to_csv(saida, index=False)
    print(f"{len(r)} linhas gravadas em {saida}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "rotulos_especialistas.csv")
