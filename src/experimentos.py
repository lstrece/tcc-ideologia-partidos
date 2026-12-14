"""Treino e avaliação dos modelos e ensembles do TCC (Metodologia 3.5 a 3.7).

Uso: python src/experimentos.py [--sem-embeddings]   (rodar a partir da raiz do repositório)
Entradas: trechos_treino_v2.jsonl, trechos_teste_pos_2022.jsonl, documentos_rodadas_v2.csv
          e os embeddings em out/emb_*.npy (gerados por embeddings.py).
Saídas: out/*.csv e out/p1_matrizes_confusao.txt
"""
import json, sys, warnings
import numpy as np, pandas as pd
from scipy.optimize import nnls
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.svm import LinearSVR
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
from sklearn.metrics import f1_score, accuracy_score, confusion_matrix, precision_recall_fscore_support

warnings.filterwarnings("ignore")
SEED = 42
import os
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Pastas de entrada e saída; podem ser trocadas pelas variáveis TCC_DADOS e TCC_OUT
# (usado por normalizar_redacao.py para a rodada com a redação normalizada)
DADOS = os.path.join(RAIZ, os.environ.get("TCC_DADOS", "dados")) + os.sep
OUT = os.path.join(RAIZ, os.environ.get("TCC_OUT", "out")) + os.sep
os.makedirs(OUT, exist_ok=True)
SEM_EMB = "--sem-embeddings" in sys.argv

# ---------------------------------------------------------------- dados
tr = pd.read_json(DADOS + "trechos_treino_v2.jsonl", lines=True, encoding="utf-8")
te = pd.read_json(DADOS + "trechos_teste_pos_2022.jsonl", lines=True, encoding="utf-8")
docs = pd.read_csv(DADOS + "documentos_rodadas_v2.csv", encoding="utf-8")
tr["par"] = tr.sigla + "_" + tr.onda.astype(str)
te["par"] = te.sigla + "_" + te.onda.astype(str)
tr["parte"], te["parte"] = "treino", "teste"
dados = pd.concat([tr, te], ignore_index=True)

# rótulo de todos os partidos do survey (inclusive os sem documento), para o protocolo 3
survey = (docs.dropna(subset=["ideologia_media"])
          .drop_duplicates(["sigla", "onda"])
          .set_index(["sigla", "onda"])["ideologia_media"])

EMB = {}
if not SEM_EMB:
    for nome in ["bertimbau", "e5"]:
        partes = []
        for p in ["treino", "teste"]:
            ids = json.load(open(f"{OUT}emb_{nome}_{p}_ids.json", encoding="utf-8"))
            m = np.load(f"{OUT}emb_{nome}_{p}.npy")
            partes.append(pd.DataFrame(m, index=ids))
        e = pd.concat(partes)
        EMB[nome] = e.loc[dados.id].values

# ---------------------------------------------------------------- faixas (Quadro 2)
FAIXAS = ["Extrema-esquerda", "Esquerda", "Centro-esquerda", "Centro",
          "Centro-direita", "Direita", "Extrema-direita"]
LIM = [1.50, 3.00, 4.49, 5.50, 7.00, 8.50]

def faixa(v):
    v = round(float(v), 2)
    for i, l in enumerate(LIM):
        if v <= l:
            return FAIXAS[i]
    return FAIXAS[-1]

def regiao(v):
    v = round(float(v), 2)
    return "esquerda" if v <= 4.49 else ("centro" if v <= 5.50 else "direita")

# ---------------------------------------------------------------- modelos de base
class TfidfModelo:
    def __init__(self, tipo, c):
        self.tipo, self.c = tipo, c
    def fit(self, idx, y, w):
        self.vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=3, max_df=0.9,
                                   sublinear_tf=True, max_features=50000)
        X = self.vec.fit_transform(dados.texto.values[idx])
        if self.tipo == "ridge":
            self.m = Ridge(alpha=self.c)
        else:
            self.m = LinearSVR(C=self.c, epsilon=0.0, max_iter=20000, random_state=SEED, dual="auto")
        self.m.fit(X, y, sample_weight=w)
        return self
    def predict(self, idx):
        return self.m.predict(self.vec.transform(dados.texto.values[idx]))

class EmbModelo:
    def __init__(self, nome, c):
        self.nome, self.c = nome, c
    def fit(self, idx, y, w):
        X = EMB[self.nome][idx]
        self.sc = StandardScaler().fit(X)
        self.m = Ridge(alpha=self.c).fit(self.sc.transform(X), y, sample_weight=w)
        return self
    def predict(self, idx):
        return self.m.predict(self.sc.transform(EMB[self.nome][idx]))

MODELOS = {
    "TF-IDF + Ridge": (lambda c: TfidfModelo("ridge", c), [0.3, 1, 3, 10]),
    "TF-IDF + SVR":   (lambda c: TfidfModelo("svr", c), [0.03, 0.1, 0.3, 1]),
}
if not SEM_EMB:
    MODELOS["BERTimbau + Ridge"] = (lambda c: EmbModelo("bertimbau", c), [100, 300, 1000, 3000, 10000])
    MODELOS["E5 + Ridge"] = (lambda c: EmbModelo("e5", c), [100, 300, 1000, 3000, 10000])
NOMES = list(MODELOS)

# ---------------------------------------------------------------- agregação por partido
def agrega(idx, pred_trecho):
    """Posição do par partido-rodada = média por documento (média dos trechos de cada
    documento, depois média entre documentos), para que documentos longos não dominem."""
    d = dados.iloc[idx][["par", "doc_id"]].copy()
    d["p"] = np.clip(pred_trecho, 0, 10)
    return d.groupby(["par", "doc_id"]).p.mean().groupby("par").mean()

def agrega_simples(idx, pred_trecho):
    d = dados.iloc[idx][["par"]].copy()
    d["p"] = np.clip(pred_trecho, 0, 10)
    return d.groupby("par").p.mean()

def pesos(idx):
    """Cada par partido-rodada pesa o mesmo no treino, qualquer que seja o número de trechos."""
    pares = dados.par.values[idx]
    cont = pd.Series(pares).value_counts()
    w = 1.0 / cont.loc[pares].values
    return w * len(w) / w.sum()

def rotulo_par(idx):
    return dados.iloc[idx].groupby("par").rotulo.first()

# ---------------------------------------------------------------- treino com validação interna
def ajusta(idx_tr, n_inner=5):
    """Escolhe hiperparâmetros por validação interna agrupada por partido, só com idx_tr,
    gera previsões fora-da-dobra por partido para combinar os modelos e reajusta tudo em idx_tr."""
    y, w = dados.rotulo.values[idx_tr], pesos(idx_tr)
    grupos = dados.sigla.values[idx_tr]
    gkf = GroupKFold(n_splits=n_inner)
    lab = rotulo_par(idx_tr)
    oof, escolha, final = {}, {}, {}
    for nome, (fab, grade) in MODELOS.items():
        melhor = None
        for c in grade:
            partes = []
            for a, b in gkf.split(idx_tr, groups=grupos):
                m = fab(c).fit(idx_tr[a], y[a], w[a])
                partes.append(agrega(idx_tr[b], m.predict(idx_tr[b])))
            p = pd.concat(partes)
            mae = (p - lab.loc[p.index]).abs().mean()
            if melhor is None or mae < melhor[0]:
                melhor = (mae, c, p)
        escolha[nome] = melhor[1]
        oof[nome] = melhor[2]
        final[nome] = fab(melhor[1]).fit(idx_tr, y, w)
    oof = pd.DataFrame(oof)
    Y = lab.loc[oof.index].values
    # média ponderada: pesos não negativos que somam 1, por mínimos quadrados
    wts, _ = nnls(oof.values, Y)
    wts = wts / wts.sum() if wts.sum() > 0 else np.ones(len(NOMES)) / len(NOMES)
    # stacking: regressão de 2º nível com intercepto e coeficientes não negativos
    from sklearn.linear_model import LinearRegression
    stk = LinearRegression(positive=True).fit(oof.values, Y)
    return dict(modelos=final, hp=escolha, pesos=dict(zip(NOMES, wts)), stack=stk,
                media_treino=lab.mean(), faixa_freq=pd.Series([faixa(v) for v in lab]).mode()[0])

def preve(aj, idx, agregador=agrega):
    base = pd.DataFrame({n: agregador(idx, m.predict(idx)) for n, m in aj["modelos"].items()})
    out = base.copy()
    out["Ensemble: média simples"] = base[NOMES].mean(axis=1)
    out["Ensemble: média ponderada"] = base[NOMES].values @ np.array([aj["pesos"][n] for n in NOMES])
    out["Ensemble: stacking"] = np.clip(aj["stack"].predict(base[NOMES].values), 0, 10)
    out["Linha de base ingênua"] = aj["media_treino"]
    return out

# ---------------------------------------------------------------- métricas
rng = np.random.default_rng(SEED)

def metricas(pred, real, faixa_freq=None, nb=2000):
    pred, real = pd.Series(pred), pd.Series(real).loc[pred.index]
    e = (pred - real).abs()
    f_real = [faixa(v) for v in real]
    f_pred = [faixa(v) for v in pred] if faixa_freq is None else [faixa_freq] * len(pred)
    presentes = sorted(set(f_real), key=FAIXAS.index)
    r = dict(n=len(pred), MAE=e.mean(),
             Spearman=spearmanr(pred, real).correlation if pred.nunique() > 1 else np.nan,
             Acuracia=accuracy_score(f_real, f_pred),
             F1_macro=f1_score(f_real, f_pred, labels=presentes, average="macro", zero_division=0))
    for reg in ["esquerda", "centro", "direita"]:
        m = [regiao(v) == reg for v in real]
        r[f"MAE_{reg}"] = e[m].mean() if any(m) else np.nan
        r[f"n_{reg}"] = int(sum(m))
    # IC 95% por bootstrap dos partidos
    bm, bs = [], []
    pv, rv = pred.values, real.values
    for _ in range(nb):
        s = rng.integers(0, len(pv), len(pv))
        bm.append(np.abs(pv[s] - rv[s]).mean())
        if np.unique(pv[s]).size > 1:
            bs.append(spearmanr(pv[s], rv[s]).correlation)
    r["MAE_IC95"] = f"[{np.percentile(bm, 2.5):.2f}; {np.percentile(bm, 97.5):.2f}]"
    r["Spearman_IC95"] = f"[{np.nanpercentile(bs, 2.5):.2f}; {np.nanpercentile(bs, 97.5):.2f}]" if bs else ""
    return r

def tabela(preds, real, faixa_freq):
    linhas = []
    for col in preds.columns:
        ff = faixa_freq if col == "Linha de base ingênua" else None
        m = metricas(preds[col], real, ff)
        if ff is not None:
            m["Spearman"], m["Spearman_IC95"] = np.nan, ""
        linhas.append(dict(modelo=col, **m))
    return pd.DataFrame(linhas).set_index("modelo")

idx_treino = np.where(dados.parte == "treino")[0]
idx_teste = np.where(dados.parte == "teste")[0]
lab_all = rotulo_par(idx_treino)
res = {}

# ================================================================ Protocolo 1: CV por partido
print("Protocolo 1: validação cruzada agrupada por partido (5 dobras fixas)", flush=True)
prev1, prev1s, hps = [], [], []
for k in sorted(dados.fold[idx_treino].unique()):
    tr_k = idx_treino[dados.fold.values[idx_treino] != k]
    te_k = idx_treino[dados.fold.values[idx_treino] == k]
    aj = ajusta(tr_k)
    p = preve(aj, te_k); p["fold"] = k; prev1.append(p)
    p2 = preve(aj, te_k, agrega_simples); prev1s.append(p2)
    hps.append(dict(fold=k, **{f"hp {n}": v for n, v in aj["hp"].items()},
                    **{f"peso {n}": round(v, 3) for n, v in aj["pesos"].items()},
                    **{f"stack {n}": round(c, 3) for n, c in zip(NOMES, aj["stack"].coef_)},
                    stack_intercepto=round(aj["stack"].intercept_, 3)))
    ff_k = aj["faixa_freq"]
    print(f"  dobra {k}: {len(te_k)} trechos, pesos {aj['pesos']}", flush=True)
prev1 = pd.concat(prev1); prev1s = pd.concat(prev1s)
cols = [c for c in prev1.columns if c != "fold"]
# faixa mais frequente no treino completo (as dobras dão o mesmo resultado: Direita)
ff = pd.Series([faixa(v) for v in lab_all]).mode()[0]
t1 = tabela(prev1[cols], lab_all, ff)
t1s = tabela(prev1s[cols], lab_all, ff)
for onda in [2018, 2022]:
    sel = [i for i in prev1.index if i.endswith(str(onda))]
    tabela(prev1.loc[sel, cols], lab_all, ff).to_csv(f"{OUT}p1_metricas_{onda}.csv")
t1.to_csv(OUT + "p1_metricas.csv"); t1s.to_csv(OUT + "p1_metricas_agregacao_simples.csv")
pd.DataFrame(hps).to_csv(OUT + "p1_hiperparametros_e_pesos.csv", index=False)
d1 = prev1.copy(); d1["real"] = lab_all.loc[d1.index]
d1["faixa_real"] = d1.real.map(faixa)
d1.to_csv(OUT + "p1_previsoes_por_partido.csv")
print(t1[["MAE", "MAE_IC95", "Spearman", "F1_macro"]].round(3), flush=True)

# ================================================================ Protocolo 2: temporal 2018 -> 2022
print("Protocolo 2: teste temporal 2018 -> 2022", flush=True)
idx18 = idx_treino[dados.onda.values[idx_treino] == 2018]
idx22 = idx_treino[dados.onda.values[idx_treino] == 2022]
# partidos cujos textos de 2022 são todos repetidos de 2018 (mesma estimativa nos dois anos)
txt18 = set(dados.texto.values[idx18])
igual = dados.iloc[idx22].groupby("par").texto.apply(lambda s: all(t in txt18 for t in s))
lab22 = rotulo_par(idx22)
# 2a: todos os partidos de 2018 no treino
aj = ajusta(idx18)
p2a = preve(aj, idx22)
ff18 = aj["faixa_freq"]
# 2b: dobras por partido (estima 2022 de partidos não vistos em 2018)
p2b = []
for k in sorted(dados.fold[idx_treino].unique()):
    tr_k = idx18[dados.fold.values[idx18] != k]
    te_k = idx22[dados.fold.values[idx22] == k]
    if len(te_k) == 0:
        continue
    p2b.append(preve(ajusta(tr_k, n_inner=4), te_k))
p2b = pd.concat(p2b)
for nome, p in [("2a_partidos_vistos", p2a), ("2b_partidos_nao_vistos", p2b)]:
    tabela(p, lab22, ff18).to_csv(f"{OUT}p2_{nome}_todos.csv")
    mud = [i for i in p.index if not igual.loc[i]]
    tabela(p.loc[mud], lab22, ff18).to_csv(f"{OUT}p2_{nome}_texto_mudou.csv")
    q = p.copy(); q["real_2022"] = lab22.loc[q.index]; q["texto_igual_2018"] = igual.loc[q.index]
    q.to_csv(f"{OUT}p2_{nome}_previsoes.csv")
    print(nome, "\n", tabela(p.loc[mud], lab22, ff18)[["MAE", "Spearman", "F1_macro"]].round(3), flush=True)

# ================================================================ Protocolo 3: aplicação pós-2022
print("Protocolo 3: aplicação aos estatutos pós-2022", flush=True)
aj = ajusta(idx_treino)
p3 = preve(aj, idx_teste)
p3.index = [i.split("_")[0] for i in p3.index]
p3["media_especialistas_2022"] = [survey.get((s, 2022), np.nan) for s in p3.index]
p3["faixa_2022"] = p3.media_especialistas_2022.map(lambda v: faixa(v) if pd.notna(v) else "")
for n in ["Ensemble: stacking", "Ensemble: média ponderada", "Ensemble: média simples"]:
    p3[f"faixa ({n})"] = p3[n].map(faixa)
p3.to_csv(OUT + "p3_estimativas_pos_2022.csv")
referencias = {
    "PRD (fusão PTB 2022 + Patriota 2022)": ("PRD", [survey.get(("PTB", 2022)), survey.get(("PATRIOTA", 2022))]),
    "PODE (Podemos 2022 + PSC 2022)": ("PODE", [survey.get(("PODE", 2022)), survey.get(("PSC", 2022))]),
    "MISSAO (8,97 em 2026, Sainz e Bolognesi)": ("MISSAO", [8.97]),
}
ref = []
for desc, (s, vals) in referencias.items():
    vals = [v for v in vals if v is not None and pd.notna(v)]
    ref.append(dict(caso=desc, referencia=np.mean(vals) if vals else np.nan,
                    **{n: p3.loc[s, n] for n in p3.columns if n.startswith(("Ensemble", "TF", "BERT", "E5"))
                       and not n.startswith("faixa")}))
pd.DataFrame(ref).to_csv(OUT + "p3_casos_de_referencia.csv", index=False)
com22 = p3.dropna(subset=["media_especialistas_2022"])
pers = {n: metricas(com22[n], com22.media_especialistas_2022) for n in com22.columns
        if n.startswith(("Ensemble", "TF", "BERT", "E5"))}
pd.DataFrame(pers).T.to_csv(OUT + "p3_distancia_da_persistencia_2022.csv")
pd.DataFrame([dict(**{f"hp {n}": v for n, v in aj["hp"].items()},
                   **{f"peso {n}": round(v, 3) for n, v in aj["pesos"].items()},
                   **{f"stack {n}": round(c, 3) for n, c in zip(NOMES, aj["stack"].coef_)},
                   stack_intercepto=round(aj["stack"].intercept_, 3))]).to_csv(OUT + "p3_modelo_final.csv", index=False)
print(p3.round(2).to_string(), flush=True)

# matrizes de confusão (protocolo 1, ensembles)
with open(OUT + "p1_matrizes_confusao.txt", "w", encoding="utf-8") as f:
    for n in cols:
        fr = [faixa(v) for v in lab_all.loc[prev1.index]]
        fp = [faixa(v) for v in prev1[n]] if n != "Linha de base ingênua" else [ff] * len(prev1)
        cm = confusion_matrix(fr, fp, labels=FAIXAS)
        f.write(f"\n{n} (linhas = especialistas, colunas = modelo)\n")
        f.write(pd.DataFrame(cm, index=FAIXAS, columns=FAIXAS).to_string() + "\n")
        pr, rc, f1, sup = precision_recall_fscore_support(fr, fp, labels=FAIXAS, zero_division=0)
        f.write(pd.DataFrame(dict(precisao=pr, revocacao=rc, f1=f1, n=sup), index=FAIXAS).round(2).to_string() + "\n")
print("fim")
