"""Calcula os embeddings dos trechos. Uso (a partir da raiz do repositório):
python src/embeddings.py bertimbau neuralmind/bert-base-portuguese-cased
python src/embeddings.py e5 intfloat/multilingual-e5-base "passage: "
"""
import json, os, sys, numpy as np, torch
from transformers import AutoTokenizer, AutoModel
torch.set_num_threads(max(1, (os.cpu_count() or 4)))
DISP = "cuda" if torch.cuda.is_available() else "cpu"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, "dados") + os.sep
OUT = os.path.join(RAIZ, "out") + os.sep
os.makedirs(OUT, exist_ok=True)
nome, modelo, prefixo = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv)>3 else ""
arqs = {"treino": DADOS+"trechos_treino_v2.jsonl", "teste": DADOS+"trechos_teste_pos_2022.jsonl"}
tok = AutoTokenizer.from_pretrained(modelo); m = AutoModel.from_pretrained(modelo).eval().to(DISP)
pre = tok(prefixo, add_special_tokens=False)["input_ids"] if prefixo else []
W = 510 - len(pre)
for parte, arq in arqs.items():
    regs = [json.loads(l) for l in open(arq, encoding="utf-8")]
    # textos repetidos (mesmo trecho em duas rodadas) são calculados uma vez
    cache, out = {}, []
    for i, r in enumerate(regs):
        t = r["texto"]
        if t not in cache:
            ids = tok(t, add_special_tokens=False)["input_ids"]
            vs = []
            for s in range(0, max(len(ids),1), W):
                jan = [tok.cls_token_id] + pre + ids[s:s+W] + [tok.sep_token_id]
                x = torch.tensor([jan], device=DISP)
                with torch.no_grad():
                    h = m(input_ids=x, attention_mask=torch.ones_like(x)).last_hidden_state[0]
                vs.append((h.mean(0).float().cpu().numpy(), len(jan)))
            v = sum(a*n for a,n in vs)/sum(n for _,n in vs)
            cache[t] = v
        out.append(cache[t])
        if i % 200 == 0: print(nome, parte, i, len(regs), flush=True)
    np.save(f"{OUT}emb_{nome}_{parte}.npy", np.vstack(out))
    json.dump([r["id"] for r in regs], open(f"{OUT}emb_{nome}_{parte}_ids.json","w",encoding="utf-8"))
print("fim", nome, "em", DISP)
