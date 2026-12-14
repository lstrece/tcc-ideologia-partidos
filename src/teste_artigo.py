"""Teste de robustez: troca "Artigo N" por "Art. N" nos trechos de PRD, PSTU e UP e recalcula
a estimativa do stacking. Mostra quanto da estimativa vem dessa marca de estilo (no treino,
"Artigo" por extenso aparece quase só nos estatutos de PCB, PCdoB, PSTU e UP).
Uso (raiz do repositório, depois de embeddings.py): python src/teste_artigo.py
"""
import os, re, numpy as np, pandas as pd, torch
from transformers import AutoTokenizer, AutoModel
AQUI = os.path.dirname(os.path.abspath(__file__))
fonte = open(os.path.join(AQUI, "experimentos.py"), encoding="utf-8").read()
exec(fonte.split("# ================================================================ Protocolo 1")[0])

EMB = {k: v.copy() for k, v in EMB.items()}
aj = ajusta(idx_treino)
stk = aj["stack"]
PART = ["PRD", "PSTU", "UP"]
idx = np.array([i for i in idx_teste if dados.sigla.values[i] in PART])
orig = dados.texto.values[idx].copy()
novo = np.array([re.sub(r"\bArtigo(\s+\d)", r"Art.\1", t) for t in orig])

tok = AutoTokenizer.from_pretrained("intfloat/multilingual-e5-base")
mod = AutoModel.from_pretrained("intfloat/multilingual-e5-base").eval()
pre = tok("passage: ", add_special_tokens=False)["input_ids"]
W = 510 - len(pre)
def emb(t):
    ids = tok(t, add_special_tokens=False)["input_ids"]; vs = []
    for s in range(0, max(len(ids), 1), W):
        x = torch.tensor([[tok.cls_token_id] + pre + ids[s:s + W] + [tok.sep_token_id]])
        with torch.no_grad():
            vs.append((mod(input_ids=x).last_hidden_state[0].mean(0).numpy(), x.shape[1]))
    return sum(a * n for a, n in vs) / sum(n for _, n in vs)

def notas(textos, E5):
    dados.loc[idx, "texto"] = textos
    EMB["e5"][idx] = E5
    p = {n: np.clip(m.predict(idx), 0, 10) for n, m in aj["modelos"].items()}
    return stk.intercept_ + sum(c * p[n] for n, c in zip(NOMES, stk.coef_))

E5_orig = EMB["e5"][idx].copy()
E5_novo = np.vstack([emb(t) for t in novo])
a = notas(orig, E5_orig); b = notas(novo, E5_novo)
r = pd.DataFrame({"sigla": dados.sigla.values[idx], "original": a, "sem 'Artigo'": b})
res = r.groupby("sigla").mean().clip(0, 10).round(2)
res.to_csv(OUT + "q_teste_artigo.csv")
print(res)
