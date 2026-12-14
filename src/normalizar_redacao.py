"""Rodada com a redação normalizada: troca "Artigo N" por "Art. N" em todos os trechos
(treino e aplicação), recalcula os embeddings só dos trechos alterados e roda de novo
os três protocolos. Uso (raiz do repositório, depois de embeddings.py):
    python src/normalizar_redacao.py
Saídas: dados_normalizado/ (trechos com a redação normalizada) e out_normalizado/ (mesmas
tabelas de out/).
"""
import json, os, re, shutil, subprocess, sys
import numpy as np, torch
from transformers import AutoTokenizer, AutoModel

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D0, D1 = os.path.join(RAIZ, "dados"), os.path.join(RAIZ, "dados_normalizado")
O0, O1 = os.path.join(RAIZ, "out"), os.path.join(RAIZ, "out_normalizado")
os.makedirs(D1, exist_ok=True); os.makedirs(O1, exist_ok=True)
torch.set_num_threads(max(1, os.cpu_count() or 4))

def normaliza(t):
    return re.sub(r"\bArtigo(\s+\d)", r"Art.\1", t)

shutil.copy(os.path.join(D0, "documentos_rodadas_v2.csv"), D1)
mudados = {}
for parte, arq in [("treino", "trechos_treino_v2.jsonl"), ("teste", "trechos_teste_pos_2022.jsonl")]:
    regs = [json.loads(l) for l in open(os.path.join(D0, arq), encoding="utf-8")]
    mud = []
    with open(os.path.join(D1, arq), "w", encoding="utf-8") as f:
        for i, r in enumerate(regs):
            novo = normaliza(r["texto"])
            if novo != r["texto"]:
                mud.append((i, novo))
            r["texto"] = novo
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    mudados[parte] = mud
    print(f"{parte}: {len(mud)} de {len(regs)} trechos alterados", flush=True)

MODELOS = {"bertimbau": ("neuralmind/bert-base-portuguese-cased", ""),
           "e5": ("intfloat/multilingual-e5-base", "passage: ")}
for nome, (modelo, prefixo) in MODELOS.items():
    tok = AutoTokenizer.from_pretrained(modelo); m = AutoModel.from_pretrained(modelo).eval()
    pre = tok(prefixo, add_special_tokens=False)["input_ids"] if prefixo else []
    W = 510 - len(pre)
    def emb(t):
        ids = tok(t, add_special_tokens=False)["input_ids"]; vs = []
        for s in range(0, max(len(ids), 1), W):
            x = torch.tensor([[tok.cls_token_id] + pre + ids[s:s + W] + [tok.sep_token_id]])
            with torch.no_grad():
                vs.append((m(input_ids=x).last_hidden_state[0].mean(0).numpy(), x.shape[1]))
        return sum(a * n for a, n in vs) / sum(n for _, n in vs)
    for parte, mud in mudados.items():
        E = np.load(os.path.join(O0, f"emb_{nome}_{parte}.npy")).copy()
        cache = {}
        for i, t in mud:
            if t not in cache:
                cache[t] = emb(t)
            E[i] = cache[t]
        np.save(os.path.join(O1, f"emb_{nome}_{parte}.npy"), E)
        shutil.copy(os.path.join(O0, f"emb_{nome}_{parte}_ids.json"), O1)
        print(f"embeddings {nome} {parte}: {len(mud)} recalculados", flush=True)

env = dict(os.environ, TCC_DADOS="dados_normalizado", TCC_OUT="out_normalizado")
subprocess.run([sys.executable, os.path.join(RAIZ, "src", "experimentos.py")], env=env, check=True)
