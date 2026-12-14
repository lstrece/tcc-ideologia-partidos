"""Baixa os PDFs pos-2022 listados em pos_2022/catalogo_pos_2022.csv para dados_tcc/pdfs/.

Uso (na pasta coleta_documentos_partidarios, a que tem dados_tcc):
    python pos_2022/baixar_pos_2022.py
So baixa; nao mexe em textos, documentos.csv nem trechos. Arquivos ja baixados sao pulados.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mascaramento_v2"))
import coletar_e_tratar as ct  # noqa: E402

cat = pd.read_csv(Path(__file__).with_name("catalogo_pos_2022.csv"), dtype=str).fillna("")
pdfs = Path("dados_tcc/pdfs"); pdfs.mkdir(parents=True, exist_ok=True)
saida = Path("pos_2022"); saida.mkdir(exist_ok=True)
ct.etapa_download(cat, pdfs, saida)  # falhas vao para pos_2022/falhas_download.csv
