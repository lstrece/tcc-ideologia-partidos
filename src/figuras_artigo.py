"""Gera as figuras das seções de Resultados e Discussão do artigo.

Uso (a partir da raiz do repositório):
    python src/figuras_artigo.py [pasta_de_saida]

Lê resultados/ e resultados_normalizado/ e grava PNG (300 dpi) e SVG.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASE = Path(__file__).resolve().parent.parent
RES = BASE / "resultados"
NORM = BASE / "resultados_normalizado"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "figuras"
OUT.mkdir(parents=True, exist_ok=True)

# Paleta (slots 1 a 3 da paleta de referência, validados para todos os pares)
AZUL, LARANJA, VERDE = "#257de0", "#f47230", "#00b894"
TINTA, TINTA2, GRADE = "#191919", "#666666", "#e6e6e6"
COR_ESQ, COR_CEN, COR_DIR = LARANJA, VERDE, AZUL

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": TINTA2,
    "axes.labelcolor": TINTA, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRADE, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

FAIXAS = [(0, 1.505, "Extrema-\nesquerda"), (1.505, 3.005, "Esquerda"),
          (3.005, 4.495, "Centro-\nesquerda"), (4.495, 5.505, "Centro"),
          (5.505, 7.005, "Centro-\ndireita"), (7.005, 8.505, "Direita"),
          (8.505, 10, "Extrema-\ndireita")]
NOMES = {"MISSAO": "Missão", "PMB": "Democrata (PMB)", "UNIAO": "União",
         "REPUBLICANOS": "Republicanos", "PODE": "Podemos", "SOLIDARIEDADE": "Solidariedade",
         "CIDADANIA": "Cidadania", "AVANTE": "Avante", "PCDOB": "PCdoB"}


def nome(s):
    return NOMES.get(s, s)


def virgula(fig):
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: (f"{v:g}" if abs(v - round(v, 2)) < 1e-9 else f"{v:.2f}").replace(".", ",").replace("-", "−"))
    for ax in fig.axes:
        if ax.images:
            continue
        from matplotlib.ticker import ScalarFormatter
        for eixo in (ax.xaxis, ax.yaxis):
            if isinstance(eixo.get_major_formatter(), ScalarFormatter):
                eixo.set_major_formatter(f)


def salvar(fig, nome_arq):
    virgula(fig)
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{nome_arq}.{ext}")
    plt.close(fig)


def faixas_fundo(ax, eixo="x"):
    for i, (a, b, _) in enumerate(FAIXAS):
        if i % 2 == 0:
            (ax.axvspan if eixo == "x" else ax.axhspan)(a, b, color="#f4f4f4", zorder=0, lw=0)


# ---------------------------------------------------------------- Figura 2
p1 = pd.read_csv(RES / "p1_previsoes_por_partido.csv")
p1["ano"] = p1.par.str[-4:]
p1["sig"] = p1.par.str[:-5]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.7), sharey=True)
for ax, col, tit in [(axes[0], "E5 + Ridge", "(a) E5 + Ridge (melhor modelo individual)"),
                     (axes[1], "Ensemble: stacking", "(b) Ensemble: stacking")]:
    faixas_fundo(ax, "x")
    ax.plot([0, 10], [0, 10], color=TINTA2, lw=1, ls="--", zorder=1)
    for ano, mk, fc in [("2018", "o", AZUL), ("2022", "^", "white")]:
        d = p1[p1.ano == ano]
        ax.scatter(d.real, d[col], marker=mk, s=30, facecolor=fc, edgecolor=AZUL,
                   linewidth=1.2, zorder=3, label=f"Rodada {ano}")
    mae = (p1[col] - p1.real).abs().mean()
    rho = spearmanr(p1[col], p1.real)[0]
    ax.text(0.3, 9.5, f"MAE = {mae:.2f}\nSpearman = {rho:.2f}".replace(".", ","),
            va="top", fontsize=8.5, color=TINTA)
    ax.set_xlim(0, 10); ax.set_ylim(-0.4, 10.4)
    ax.set_xticks(range(0, 11, 2)); ax.set_yticks(range(0, 11, 2))
    ax.set_title(tit, fontsize=9, loc="left", color=TINTA)
    ax.set_xlabel("Média dos especialistas")
    if col == "Ensemble: stacking":
        for par, dx, dy in [("PMN_2018", -2.6, -0.4), ("PCO_2022", 0.2, 0.9), ("PSB_2018", 0.4, 0.5),
                            ("CIDADANIA_2022", 0.2, -0.6), ("UNIAO_2022", -1.4, -1.0)]:
            r = p1[p1.par == par].iloc[0]
            ax.annotate(nome(r.sig) + " " + par[-4:], (r.real, r[col]),
                        (r.real + dx, r[col] + dy), fontsize=7, color=TINTA2,
                        arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.5))
        ax.annotate("PCB e PCdoB (2018 e 2022)", (1.4, 0.05), (2.3, 0.35), fontsize=7, va="center", color=TINTA2,
                    arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.5))
axes[0].set_ylabel("Estimativa do modelo (validação cruzada)")
axes[0].legend(loc="lower right", fontsize=8)
salvar(fig, "fig2-dispersao-p1")

# ---------------------------------------------------------------- Figura 3
m = pd.read_csv(RES / "p1_metricas.csv")
rot = {"TF-IDF + Ridge": "TF-IDF\n+ Ridge", "TF-IDF + SVR": "TF-IDF\n+ SVR",
       "BERTimbau + Ridge": "BERTimbau\n+ Ridge", "E5 + Ridge": "E5\n+ Ridge",
       "Ensemble: média simples": "Média\nsimples", "Ensemble: média ponderada": "Média\nponderada",
       "Ensemble: stacking": "Stacking", "Linha de base ingênua": "Linha de\nbase ingênua"}
x = np.arange(len(m)); w = 0.26
fig, ax = plt.subplots(figsize=(7.2, 3.3))
for k, (c, cor, lab) in enumerate([("MAE_esquerda", COR_ESQ, "Esquerda (n = 19)"),
                                   ("MAE_centro", COR_CEN, "Centro (n = 3)"),
                                   ("MAE_direita", COR_DIR, "Direita (n = 32)")]):
    ax.bar(x + (k - 1) * w, m[c], w - 0.03, color=cor, label=lab, zorder=2)
ax.set_xticks(x); ax.set_xticklabels([rot[s] for s in m.modelo], fontsize=7.5)
ax.set_ylabel("MAE (pontos na escala 0–10)")
ax.axvline(3.5, color=TINTA2, lw=0.6, ls=":"); ax.axvline(6.5, color=TINTA2, lw=0.6, ls=":")
ax.legend(ncol=3, loc="upper left", fontsize=8)
ax.set_ylim(0, 3.7)
ax.grid(axis="x", visible=False)
salvar(fig, "fig3-mae-por-regiao")

# ---------------------------------------------------------------- Figura 4
linhas = (RES / "p1_matrizes_confusao.txt").read_text(encoding="utf-8").splitlines()
i0 = next(i for i, l in enumerate(linhas) if l.startswith("Ensemble: stacking"))
mat = np.array([[int(v) for v in l.split()[-7:]] for l in linhas[i0 + 2:i0 + 9]])
rot_f = ["Extrema-esq.", "Esquerda", "Centro-esq.", "Centro", "Centro-dir.", "Direita", "Extrema-dir."]
fig, ax = plt.subplots(figsize=(4.8, 4.2))
ax.grid(False)
ax.imshow(mat, cmap="Blues", vmin=0, vmax=mat.max() * 1.15)
for i in range(7):
    for j in range(7):
        ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=False, ec="#c8c8c8", lw=0.6))
        ax.text(j, i, mat[i, j], ha="center", va="center", fontsize=9,
                color="white" if mat[i, j] > 5 else (TINTA if mat[i, j] else "#b0b0b0"))
for i in range(7):
    ax.add_patch(plt.Rectangle((i - .5, i - .5), 1, 1, fill=False, ec=TINTA, lw=1.4, zorder=3))
ax.set_xticks(range(7)); ax.set_xticklabels(rot_f, rotation=45, ha="right", fontsize=7.5)
ax.set_yticks(range(7)); ax.set_yticklabels(rot_f, fontsize=7.5)
ax.set_xlabel("Faixa estimada (stacking)"); ax.set_ylabel("Faixa dos especialistas")
for s in ax.spines.values():
    s.set_visible(False)
salvar(fig, "fig4-matriz-confusao-stacking")

# ---------------------------------------------------------------- Figura 5
p3 = pd.read_csv(RES / "p3_estimativas_pos_2022.csv", index_col=0)
ref = p3.media_especialistas_2022.copy()
ref_alt = {"PRD": (8.16, "PTB + Patriota 2022"), "MISSAO": (8.97, "Sainz e Bolognesi (2026)")}
p3 = p3.sort_values("Ensemble: stacking")
fig, ax = plt.subplots(figsize=(6.6, 4.4))
faixas_fundo(ax, "x")
y = np.arange(len(p3))
for yi, (s, r) in zip(y, p3.iterrows()):
    est = r["Ensemble: stacking"]
    rv = ref[s] if not np.isnan(ref[s]) else ref_alt[s][0]
    ax.plot([est, rv], [yi, yi], color=TINTA2, lw=0.8, zorder=2)
ax.scatter(p3["Ensemble: stacking"], y, s=46, color=AZUL, zorder=3, label="Estimativa (stacking)")
ax.scatter(ref[p3.index], y, s=46, facecolor="white", edgecolor=TINTA, lw=1.3, zorder=3,
           label="Média dos especialistas em 2022")
alt = [(yi, ref_alt[s][0]) for yi, s in zip(y, p3.index) if s in ref_alt]
ax.scatter([a[1] for a in alt], [a[0] for a in alt], marker="D", s=36, facecolor="white",
           edgecolor=TINTA, lw=1.3, zorder=3, label="Referência indireta (PRD, Missão)")
ax.set_yticks(y); ax.set_yticklabels([nome(s) for s in p3.index], fontsize=8)
ax.set_xlim(-0.3, 10.3); ax.set_xticks(range(0, 11))
for a, b, lab in FAIXAS:
    ax.text((a + b) / 2, len(p3) - 0.1, lab, ha="center", va="bottom", fontsize=6.5, color=TINTA2)
ax.set_ylim(-0.7, len(p3) + 0.9)
ax.set_xlabel("Posição na escala esquerda–direita (0–10)")
ax.grid(axis="y", visible=False)
ax.legend(loc="upper center", fontsize=7.5, bbox_to_anchor=(0.5, -0.13), ncol=3)
salvar(fig, "fig5-estimativas-pos-2022")

# ---------------------------------------------------------------- Figura 6
wv = pd.read_csv(RES / "wnominate_vs_survey_2022.csv")
wc = pd.read_csv(RES / "wnominate_comparacao.csv")
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.6))
ax = axes[0]
ax.scatter(wv.media_especialistas_2022, wv.coord1D, s=28, color=AZUL, zorder=3)
pos_a = {"PSOL": (1.5, -0.62), "PT": (2.6, -0.58), "REDE": (3.3, -0.90), "PV": (5.0, -0.66),
         "PSB": (2.7, -0.33), "PDT": (4.5, -0.36), "SOLIDARIEDADE": (4.6, -0.16), "AVANTE": (5.9, -0.47),
         "MDB": (5.0, -0.02), "CIDADANIA": (4.8, 0.22), "PSDB": (6.5, 0.36), "PODE": (7.5, 0.22),
         "PSD": (7.1, -0.45), "PP": (8.0, 0.40), "UNIAO": (9.4, 0.26), "PATRIOTA": (9.6, 0.06),
         "REPUBLICANOS": (9.1, -0.38), "PSC": (8.0, -0.58)}
for _, r in wv.iterrows():
    xy = (r.media_especialistas_2022, r.coord1D)
    rot_p = nome(r.partido.title() if r.partido == "PATRIOTA" else r.partido)
    if r.partido in pos_a:
        ax.annotate(rot_p, xy, pos_a[r.partido], fontsize=6.3, color=TINTA2, ha="center", va="center",
                    arrowprops=dict(arrowstyle="-", color="#b0b0b0", lw=0.5, shrinkA=1, shrinkB=3))
    else:
        ax.annotate(rot_p, xy, (4, 2), textcoords="offset points", fontsize=6.3, color=TINTA2)
rho = spearmanr(wv.media_especialistas_2022, wv.coord1D)[0]
ax.set_title(f"(a) Especialistas 2022 × W-NOMINATE\n20 partidos, Spearman = {rho:.2f}".replace(".", ","),
             fontsize=8.5, loc="left", color=TINTA)
ax.set_xlabel("Média dos especialistas (2022)"); ax.set_ylabel("W-NOMINATE, 1ª dimensão (2023–2026)")
ax.set_xlim(0, 10.3)
ax = axes[1]
ax.scatter(wc["Ensemble: stacking"], wc.coord1D, s=28, color=AZUL, zorder=3)
off = {"PSD": (4, -8), "PSDB": (-26, 0), "REPUBLICANOS": (-22, -14), "PODE": (-8, 7), "UNIAO": (3, 4), "PP": (5, -2)}
for _, r in wc.iterrows():
    ax.annotate(nome(r.partido), (r["Ensemble: stacking"], r.coord1D), off.get(r.partido, (3, 2)),
                textcoords="offset points", fontsize=6.8, color=TINTA2)
rho = spearmanr(wc["Ensemble: stacking"], wc.coord1D)[0]
ax.set_title(f"(b) Stacking (pós-2022) × W-NOMINATE\n10 partidos, Spearman = {rho:.2f}".replace(".", ","),
             fontsize=8.5, loc="left", color=TINTA)
ax.set_xlabel("Estimativa do stacking (estatutos pós-2022)")
ax.set_xlim(5.4, 9.6)
salvar(fig, "fig6-wnominate")

# ---------------------------------------------------------------- Figura 7
t = pd.read_csv(RES / "q_termos_tfidf.csv").head(15)
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.8), sharex=True)
fig.subplots_adjust(wspace=0.55)
for ax, tcol, ccol, cor, tit in [(axes[0], "esquerda (termo)", "esquerda (coef.)", COR_ESQ, "Puxam para a esquerda"),
                                 (axes[1], "direita (termo)", "direita (coef.)", COR_DIR, "Puxam para a direita")]:
    v = t[ccol].abs()[::-1]
    ax.barh(range(len(t)), v, color=cor, height=0.7, zorder=2)
    ax.set_yticks(range(len(t))); ax.set_yticklabels(t[tcol][::-1], fontsize=7.5)
    ax.set_title(tit, fontsize=9, loc="left", color=TINTA)
    ax.set_xlabel("|coeficiente| no TF-IDF + Ridge")
    ax.grid(axis="y", visible=False)
salvar(fig, "fig7-termos-tfidf")

# ---------------------------------------------------------------- Figura 8 (robustez)
pn = pd.read_csv(NORM / "p3_estimativas_pos_2022.csv", index_col=0)
po = pd.read_csv(RES / "p3_estimativas_pos_2022.csv", index_col=0)
ordem = po.sort_values("Ensemble: stacking").index
fig, ax = plt.subplots(figsize=(6.6, 4.2))
faixas_fundo(ax, "x")
y = np.arange(len(ordem))
for yi, s in zip(y, ordem):
    a, b = po.loc[s, "Ensemble: stacking"], pn.loc[s, "Ensemble: stacking"]
    if abs(b - a) > 0.15:
        ax.annotate("", (b, yi), (a, yi), arrowprops=dict(arrowstyle="->", color=TINTA2, lw=0.9))
ax.scatter(po.loc[ordem, "Ensemble: stacking"], y, s=40, color=AZUL, zorder=3, label="Redação original")
ax.scatter(pn.loc[ordem, "Ensemble: stacking"], y, s=40, color=LARANJA, marker="s", zorder=3,
           label="Redação normalizada (\"Artigo\" → \"Art.\")")
refs = po.media_especialistas_2022.copy()
refs["PRD"], refs["MISSAO"] = 8.16, 8.97
ax.scatter(refs[ordem], y, s=40, facecolor="none", edgecolor=TINTA, lw=1.1, zorder=3,
           label="Referência (2022 ou indireta)")
ax.set_yticks(y); ax.set_yticklabels([nome(s) for s in ordem], fontsize=8)
ax.set_xlim(-0.3, 10.3); ax.set_xticks(range(0, 11))
ax.set_xlabel("Estimativa do stacking (0–10)")
ax.grid(axis="y", visible=False)
ax.legend(loc="upper center", fontsize=7.5, bbox_to_anchor=(0.5, -0.13), ncol=3)
salvar(fig, "fig8-robustez-redacao")

print("Figuras salvas em", OUT)
