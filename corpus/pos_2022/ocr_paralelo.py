"""Preenche dados_tcc/ocr_cache com OCR das paginas ruins dos PDFs pos-2022, em paralelo e com prazo.
Uso: python pos_2022/ocr_paralelo.py SEGUNDOS   (pode rodar varias vezes; continua de onde parou)"""
import sys, time, tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mascaramento_v2"))
import coletar_e_tratar as ct
from pypdf import PdfReader

def tarefa(pdf, i, cache):
    with tempfile.TemporaryDirectory() as tmp:
        txt = ct.ocr_pagina(Path(pdf), i, Path(tmp))
    Path(cache).write_text(txt, encoding="utf-8")
    return cache

if __name__ == "__main__":
    prazo = time.time() + int(sys.argv[1])
    cat = pd.read_csv(Path(__file__).with_name("catalogo_pos_2022.csv"), dtype=str)
    pend = []
    for arq in cat.arquivo:
        pdf = Path("dados_tcc/pdfs") / arq
        for i, p in enumerate(PdfReader(str(pdf)).pages, 1):
            c = Path("dados_tcc/ocr_cache") / f"{pdf.stem}_p{i:03d}.txt"
            if c.exists():
                continue
            try: t = p.extract_text() or ""
            except Exception: t = ""
            if ct.pagina_ruim(t):
                pend.append((str(pdf), i, str(c)))
    print("pendentes:", len(pend), flush=True)
    feitos = 0
    with ProcessPoolExecutor(4) as ex:
        futs = []
        it = iter(pend)
        for x in it:
            futs.append(ex.submit(tarefa, *x))
            if len(futs) >= 4:
                break
        while futs:
            f = next(as_completed(futs)); futs.remove(f); f.result(); feitos += 1
            if time.time() < prazo:
                x = next(it, None)
                if x: futs.append(ex.submit(tarefa, *x))
    print("feitos:", feitos, "restam:", len(pend) - feitos)
