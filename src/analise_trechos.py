"""Análise qualitativa dos trechos do conjunto de aplicação (protocolo 3, 4ª verificação).

Uso (a partir da raiz do repositório, depois de experimentos.py):  python src/analise_trechos.py
Treina o modelo final com todos os dados de 2018 e 2022 (mesmo procedimento de experimentos.py)
e calcula a nota de cada trecho dos estatutos pós-2022. Como o stacking é linear, a estimativa
do partido é exatamente a média das notas dos seus trechos, e cada trecho "puxa" a estimativa
na medida em que sua nota se afasta dessa média.
Saídas (em out/): q_trechos_pos_2022.csv, q_resumo_partidos.csv, q_termos_tfidf.csv,
                  q_trechos_destaque.md, q_correlacoes.csv
"""
import os, re, sys
from collections import Counter
import numpy as np, pandas as pd

# Reaproveita dados, modelos e funções de experimentos.py, sem rodar os protocolos
AQUI = os.path.dirname(os.path.abspath(__file__))
fonte = open(os.path.join(AQUI, "experimentos.py"), encoding="utf-8").read()
exec(fonte.split("# ================================================================ Protocolo 1")[0])

print("Treinando o modelo final (todos os dados de 2018 e 2022)...", flush=True)
aj = ajusta(idx_treino)
stk = aj["stack"]
pred = {n: np.clip(m.predict(idx_teste), 0, 10) for n, m in aj["modelos"].items()}
nota = stk.intercept_ + sum(c * pred[n] for n, c in zip(NOMES, stk.coef_))

T = dados.iloc[idx_teste][["id", "sigla", "doc_id", "texto"]].copy().reset_index(drop=True)
for n in NOMES:
    T[n] = pred[n]
T["nota_stacking"] = nota

# ------------------------------------------------------------ tipo de trecho (heurística)
VOC = Counter(w for t in dados.texto.values[idx_treino] for w in re.findall(r"[a-záàâãéêíóôõúç]+", t.lower()))
ORG = r"\b(art\.?|artigo|§|parágrafo|inciso|diretório|diretórios|comissão executiva|comissões executivas|convenção|convenções|filiad[oa]s?|filiação|mandato|quórum|reuni[aã]o|reuniões|membros|órgãos?|eleit[oa]s?|suplentes?|delegad[oa]s?|tesoureir[oa]|secretári[oa]|presidente|prazo|votos?|estatuto|registro|contas?|prestação|fundo partidário|disciplina|infração|penalidade|expulsão|recurso)\b"
PROG = r"\b(sociedade|econ[oô]mi[ac]o?s?|economia|estado|direitos?|trabalhador(?:es|as)?|mercado|liberdade|livre iniciativa|fam[ií]lias?|socialismo|socialista|capital|capitalismo|capitalista|desenvolvimento|justiça social|propriedade|soberania|democracia|valores|deus|crist[aã]o?s?|cristãos|igualdade|desigualdade|explora[cç][aã]o|classe|classes|imperialismo|revolu[cç][aã]o|meio ambiente|sustent[aá]vel|educação|saúde|emprego|renda|impostos?|tributos?|privatiza[cç][aã]o|empreendedor(?:ismo)?|patri[aó]tic[oa]|pátria|nação|nacional|vida|segurança|corrupção|ética|cidadania|povo|popular|soberano|liberal|liberalismo|conservador(?:es)?|progressista|reforma agrária|lucro|burguesia|proletariado)\b"

def perfil(t):
    pal = re.findall(r"[a-záàâãéêíóôõúç]+", t.lower())
    n = max(len(pal), 1)
    raras = sum(1 for w in pal if VOC[w] <= 2 and len(w) > 2)
    org = len(re.findall(ORG, t.lower()))
    prog = len(re.findall(PROG, t.lower()))
    return pd.Series(dict(palavras=n, ruido_ocr=raras / n, dens_org=1000 * org / n, dens_prog=1000 * prog / n))

T = pd.concat([T, T.texto.apply(perfil)], axis=1)
# Regra: mais de 6% de palavras raras (que aparecem no máximo 2 vezes no corpus de treino) = ruído
# de OCR; pelo menos 30 termos programáticos por mil palavras (cerca do quartil superior) =
# programático; o resto = regras internas (organização, filiação, órgãos, eleições internas).
T["tipo"] = np.where(T.ruido_ocr > 0.06, "ruído de OCR",
             np.where(T.dens_prog >= 30, "programático", "regras internas"))

# ------------------------------------------------------------ resumo por partido
est = T.groupby("sigla").nota_stacking.mean().clip(0, 10)
ref = {s: survey.get((s, 2022), np.nan) for s in est.index}
ref["PRD"] = np.nanmean([survey.get(("PTB", 2022)), survey.get(("PATRIOTA", 2022))])
ref["MISSAO"] = 8.97
linhas = []
for s, g in T.groupby("sigla"):
    d = dict(partido=s, trechos=len(g), estimativa=est[s], referencia=ref[s],
             diferenca=est[s] - ref[s])
    for tp in ["programático", "regras internas", "ruído de OCR"]:
        gg = g[g.tipo == tp]
        d[f"n {tp}"] = len(gg)
        d[f"estimativa só {tp}"] = np.clip(gg.nota_stacking.mean(), 0, 10) if len(gg) else np.nan
    d["desvio entre trechos"] = g.nota_stacking.std()
    linhas.append(d)
R = pd.DataFrame(linhas).sort_values("estimativa")
R.to_csv(OUT + "q_resumo_partidos.csv", index=False)
T.drop(columns="texto").to_csv(OUT + "q_trechos_pos_2022.csv", index=False)

# ------------------------------------------------------------ termos do TF-IDF + Ridge
m = aj["modelos"]["TF-IDF + Ridge"]
coef = pd.Series(m.m.coef_, index=m.vec.get_feature_names_out()).sort_values()
termos = pd.DataFrame({"esquerda (termo)": coef.index[:40], "esquerda (coef.)": coef.values[:40].round(2),
                       "direita (termo)": coef.index[::-1][:40], "direita (coef.)": coef.values[::-1][:40].round(2)})
termos.to_csv(OUT + "q_termos_tfidf.csv", index=False)

# ------------------------------------------------------------ trechos em destaque
with open(OUT + "q_trechos_destaque.md", "w", encoding="utf-8") as f:
    f.write("# Trechos que mais puxam cada estimativa\n\n")
    for _, r in R.iterrows():
        s = r.partido
        g = T[T.sigla == s].sort_values("nota_stacking")
        f.write(f"## {s}: estimativa {r.estimativa:.2f}, referência {r.referencia:.2f}\n\n")
        sentido = "direita" if not np.isnan(r.diferenca) and r.diferenca > 0 else "esquerda"
        for rot, sub in [("mais à esquerda", g.head(3)), ("mais à direita", g.tail(3)[::-1])]:
            f.write(f"### Trechos {rot}\n\n")
            for _, t in sub.iterrows():
                f.write(f"- **{t.id}** (nota {t.nota_stacking:.2f}; {t.tipo}; ruído {t.ruido_ocr:.0%}): "
                        f"{t.texto[:700]}...\n\n")
from scipy.stats import spearmanr
Ttr = dados.iloc[idx_treino][["sigla", "rotulo", "texto"]].copy()
Ttr = pd.concat([Ttr, Ttr.texto.apply(perfil)], axis=1)
corr = pd.DataFrame([
    dict(medida="treino: rótulo x densidade de regras internas", spearman=spearmanr(Ttr.rotulo, Ttr.dens_org).correlation),
    dict(medida="treino: rótulo x densidade programática", spearman=spearmanr(Ttr.rotulo, Ttr.dens_prog).correlation),
    dict(medida="aplicação: nota do trecho x densidade de regras internas", spearman=spearmanr(T.nota_stacking, T.dens_org).correlation),
    dict(medida="aplicação: nota do trecho x densidade programática", spearman=spearmanr(T.nota_stacking, T.dens_prog).correlation),
    dict(medida="aplicação: nota do trecho x ruído de OCR", spearman=spearmanr(T.nota_stacking, T.ruido_ocr).correlation)])
corr.to_csv(OUT + "q_correlacoes.csv", index=False)
print(corr.round(3).to_string(index=False))
print(R.round(2).to_string(index=False))
print("\nTipos de trecho:", T.tipo.value_counts().to_dict())
print("Nota média por tipo:", T.groupby("tipo").nota_stacking.mean().round(2).to_dict())
print("fim")
