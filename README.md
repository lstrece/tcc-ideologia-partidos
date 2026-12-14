# Classificação automática do posicionamento ideológico de partidos políticos brasileiros

Código, dados tratados e resultados do artigo:

> MONTEIRO, Miller Machado; TRECE, Larissa Sales; LIMA, José Aureliano Arruda Ximenes de. **Classificação automática do posicionamento ideológico de partidos políticos brasileiros com inteligência artificial**. 2026. Trabalho de Conclusão de Curso (Bacharelado em Engenharia da Computação) – Instituto Federal de Educação, Ciência e Tecnologia do Ceará, *campus* Fortaleza, 2026.

O trabalho treina quatro modelos (TF-IDF + Ridge, TF-IDF + SVR, embeddings do BERTimbau + Ridge e embeddings do multilingual-E5 + Ridge) e três *ensembles* (média simples, média ponderada e *stacking*) para estimar, a partir de estatutos, programas, manifestos e resoluções com nomes e siglas mascarados, a posição dos partidos na escala esquerda-direita de 0 a 10 do *survey* de especialistas de Bolognesi, Ribeiro e Codato (rodadas de 2018 e 2022).

Este repositório contém só a versão usada no artigo:

- **Rodada principal (original):** 66 documentos por rodada (56 textos distintos, 54 pares partido-rodada), 2.034 trechos de treino, aplicação a 13 estatutos posteriores a julho de 2022 (439 trechos).
- **Rodada normalizada** ("Artigo N" → "Art. N"), apresentada na Discussão como teste de robustez.
- **W-NOMINATE** das votações nominais da Câmara (57ª legislatura), usado como validação convergente.

## Estrutura

```
.
├── README.md
├── requirements.txt           bibliotecas Python (versões usadas no artigo)
├── dados/                     entradas dos experimentos
│   ├── trechos_treino_v2.jsonl        2.034 trechos mascarados, com rótulo e dobra
│   ├── trechos_teste_pos_2022.jsonl   439 trechos dos 13 estatutos pós-2022 (sem rótulo)
│   └── documentos_rodadas_v2.csv      documento × rodada: fonte, URL, data, qualidade do texto, rótulo, dobra
├── src/                       experimentos (rodar a partir da raiz)
│   ├── embeddings.py                  embeddings do BERTimbau e do E5
│   ├── experimentos.py                protocolos 1, 2 e 3 (modelos e ensembles)
│   ├── normalizar_redacao.py          rodada normalizada (robustez)
│   ├── analise_trechos.py             análise qualitativa (termos TF-IDF, trechos de destaque)
│   ├── teste_artigo.py                teste "Artigo" → "Art." em textos isolados
│   ├── wnominate_camara.R             W-NOMINATE das votações da Câmara
│   └── figuras_artigo.py              Figuras 2 a 8 do artigo
├── resultados/                saídas da rodada principal, como usadas no artigo
├── resultados_normalizado/    saídas da rodada normalizada
└── corpus/                    como o corpus foi montado
    ├── catalogo_documentos.csv        documentos 2018–2022: partido, rodada, tipo, data, URL
    ├── montar_catalogo.py             gera o catálogo (regras de atribuição às rodadas)
    ├── gerar_rotulos.py               calcula os rótulos a partir dos microdados do survey
    ├── rotulos_especialistas.csv      média, mediana, DP e n por partido e rodada (agregados)
    ├── mascaramento_v2/               coleta, OCR, limpeza, mascaramento e divisão em trechos
    ├── pos_2022/                      coleta e tratamento dos 13 estatutos pós-2022
    └── textos_mascarados/             textos completos mascarados, por rodada
        ├── rodada_2018/   (29)
        ├── rodada_2022/   (37)
        └── pos_2022/      (13)
```

## Dados que não estão aqui

**Microdados do *survey* de especialistas.** O arquivo `df_experts.csv` (respostas individuais) não é redistribuído. Baixe-o no Harvard Dataverse, em [doi:10.7910/DVN/MFIXKW](https://doi.org/10.7910/DVN/MFIXKW), e coloque-o em `corpus/df_experts.csv` (o `.gitignore` já impede que ele seja enviado por engano). Ele só é necessário para refazer os rótulos (passo B1 abaixo). Os experimentos usam apenas as médias por partido e rodada, que já estão nos arquivos de `dados/` e em `corpus/rotulos_especialistas.csv`.

**PDFs originais e textos sem máscara.** Não são publicados. Os PDFs são baixados pelos scripts de `corpus/` a partir das URLs do catálogo (páginas dos partidos no TSE e sites oficiais). Os textos usados no treino e na aplicação estão em `corpus/textos_mascarados/` e nos `.jsonl` de `dados/`.

**Embeddings (`.npy`, cerca de 15 MB).** Não são versionados. São regenerados no passo A3 (cerca de 1 h sem GPU).

## A. Reproduzir os resultados do artigo

### A1. Ambiente

Python 3.12 ou 3.13. Na raiz do repositório:

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install -r requirements.txt
```

Com GPU NVIDIA, instale o PyTorch com CUDA pelo comando indicado em pytorch.org. Os resultados não mudam.

### A2. Rodada rápida, sem embeddings (opcional)

```bash
python src/experimentos.py --sem-embeddings
```

Roda só os dois modelos TF-IDF, em poucos minutos. Serve para testar a instalação.

### A3. Embeddings

```bash
python src/embeddings.py bertimbau neuralmind/bert-base-portuguese-cased
python src/embeddings.py e5 intfloat/multilingual-e5-base "passage: "
```

Na primeira vez, cada comando baixa o modelo do Hugging Face (cerca de 0,5 GB e 1,1 GB). Os arquivos `emb_*.npy` e `emb_*_ids.json` ficam em `out/`. Leva de 1 h a 1h20 num notebook sem GPU.

### A4. Modelos e ensembles (protocolos 1, 2 e 3)

```bash
python src/experimentos.py
```

Leva cerca de 25 minutos e grava as tabelas em `out/`, com os mesmos nomes de `resultados/`:

- `p1_*`: protocolo 1, validação cruzada agrupada por partido (5 dobras fixas, coluna `fold`).
- `p2_2a_*` e `p2_2b_*`: protocolo 2, teste temporal 2018 → 2022 (partidos vistos e não vistos; `_texto_mudou` exclui os partidos com o mesmo texto nas duas rodadas).
- `p3_*`: protocolo 3, aplicação aos 13 estatutos pós-2022.

**Conferência:** em `out/p1_metricas.csv`, a linha `Ensemble: stacking` deve ter MAE 1,14 e Spearman 0,83 (linha de base ingênua: 2,40). Com os embeddings regenerados em outro computador, podem aparecer diferenças na segunda ou terceira casa decimal, por diferenças de processador e de versão das bibliotecas.

### A5. Rodada normalizada, análise qualitativa e W-NOMINATE

```bash
python src/normalizar_redacao.py   # cerca de 40 min sem GPU; grava em dados_normalizado/ e out_normalizado/
python src/analise_trechos.py      # q_resumo_partidos, q_termos_tfidf, q_trechos_destaque...
python src/teste_artigo.py         # q_teste_artigo.csv
```

O W-NOMINATE precisa do R e de `out/p3_estimativas_pos_2022.csv` (passo A4; ou copie o de `resultados/` para `out/`):

```r
install.packages(c("wnominate", "pscl", "data.table"), repos = "https://cloud.r-project.org")
```

```bash
Rscript src/wnominate_camara.R
```

O script baixa as votações do Plenário de 2023 a 2026 do portal de dados abertos da Câmara (cerca de 200 MB, guardados em `camara/`) e grava `wnominate_*.csv` em `out/`. Decisões: só Plenário da 57ª legislatura; "Sim" = favorável, "Não" e "Obstrução" = contrário, abstenção e ausência = faltante; deputado que trocou de partido entra uma vez por partido; padrões do pacote `wnominate` (mínimo de 20 votos, minoria ≥ 2,5%); 1ª dimensão, com a polaridade fixada por um deputado do PL. Como a Câmara continua publicando votações de 2026, os números podem variar um pouco em relação ao artigo.

### A6. Figuras

```bash
python src/figuras_artigo.py            # lê resultados/ e resultados_normalizado/ e grava em figuras/
python src/figuras_artigo.py saida/     # ou em outra pasta
```

As figuras não são versionadas: o script as recria em `figuras/` (PNG 300 dpi e SVG). A Figura 1 (fluxograma da metodologia) foi desenhada à parte e está só no artigo.

## B. Refazer o corpus (opcional)

Os arquivos de `dados/` já são o corpus usado no artigo. Esta parte mostra como ele foi construído. Todos os comandos são rodados dentro de `corpus/`, e as saídas vão para `corpus/dados_tcc/` (que não é versionada).

```bash
cd corpus
pip install requests pypdf pandas truststore
```

**B1. Rótulos.** Com `df_experts.csv` em `corpus/`:

```bash
python gerar_rotulos.py df_experts.csv
```

Reproduz exatamente `rotulos_especialistas.csv` (67 linhas: 35 partidos em 2018 e 32 em 2022).

**B2. Coleta, OCR, limpeza e mascaramento (2018–2022).**

```bash
python mascaramento_v2/coletar_e_tratar.py --ocr \
    --nomes mascaramento_v2/nomes_lideres.txt \
    --fundacoes mascaramento_v2/fundacoes_partidarias.txt \
    --documentos mascaramento_v2/documentos_partidarios.txt
python mascaramento_v2/adicionar_programa_psb_2022.py
```

O primeiro baixa os PDFs do catálogo, faz OCR das páginas escaneadas (precisa do Tesseract com o idioma `por` e do `pdftoppm`, do Poppler), limpa e mascara. O segundo acrescenta o programa do PSB de 2022 sem a ficha técnica e a nominata e chama `remascarar.py`, que aplica a versão final do mascaramento, atribui cada documento às rodadas e grava `dados_tcc/trechos_treino_v2.jsonl` e `dados_tcc/documentos_rodadas_v2.csv`. Se o site do TSE recusar algum download, salve o PDF manualmente em `dados_tcc/pdfs/` com o nome da coluna `arquivo` e rode de novo com `--pular-download`.

**B3. Estatutos pós-2022.**

```bash
python pos_2022/baixar_pos_2022.py
python pos_2022/processar_pos_2022.py --ocr
```

Gera `dados_tcc/trechos_teste_pos_2022.jsonl`. As correções pontuais de OCR estão em `pos_2022/correcoes_ocr.tsv`.

Para rodar os experimentos com o corpus refeito, copie os três arquivos de `dados_tcc/` para `dados/`. Como o OCR depende da versão do Tesseract, o texto pode diferir em detalhes do usado no artigo.

### Regras do corpus

- **Atribuição às rodadas.** Estatutos: vale a versão mais recente aprovada pelo partido até 31 de julho do ano da rodada (mês do *survey*); quando só se conhece a data de anotação no TSE, ela é usada como aproximação. Programas e manifestos entram na primeira rodada posterior à sua data e continuam valendo enquanto o partido não tiver um mais recente do mesmo tipo; resoluções não se repetem. Textos que não mudaram aparecem nas duas rodadas, com o rótulo de cada uma.
- **Pós-2022.** Estatuto mais recente aprovado pelo partido depois de 31/07/2022 e até 31/07/2026; partidos sem estatuto novo ficam fora da aplicação.
- **Mascaramento.** Nomes, siglas (atuais e antigas), números de legenda, gentílicos, URLs, lideranças (`[PESSOA]`), fundações partidárias (`[FUNDACAO]`) e documentos fundadores (`[DOCUMENTO]`) são substituídos por marcadores. Palavras ideológicas ("socialista", "liberal") e referências como Marx, Engels e Lênin são mantidas (`nomes_manter.txt`). A busca tolera erros de OCR. Sobram resíduos pontuais de OCR (por exemplo, um "CEN-PSDB" num carimbo do estatuto do PSDB de 2017).
- **Validação sem vazamento.** A coluna `fold` (0 a 4) é fixa por partido; todos os trechos de um partido ficam na mesma dobra.

## Citação

Se usar este código ou estes dados, cite o artigo:

```
MONTEIRO, M. M.; TRECE, L. S.; LIMA, J. A. A. X. de. Classificação automática do
posicionamento ideológico de partidos políticos brasileiros com inteligência artificial.
2026. Trabalho de Conclusão de Curso (Engenharia da Computação) – Instituto Federal do
Ceará, Fortaleza, 2026.
```

e a fonte dos rótulos (microdados em https://doi.org/10.7910/DVN/MFIXKW):

```
BOLOGNESI, B.; RIBEIRO, E.; CODATO, A. Uma nova classificação ideológica dos partidos
políticos brasileiros. Dados – Revista de Ciências Sociais, v. 66, n. 2, e20210164, 2023.
DOI: https://doi.org/10.1590/dados.2023.66.2.303.

BOLOGNESI, B.; RIBEIRO, E.; CODATO, A.; SILVA, B. F. da. O desaparecimento do centro
ideológico no sistema partidário brasileiro: a classificação mais atualizada dos experts.
Opinião Pública, v. 31, e31120, 2025. DOI: https://doi.org/10.1590/1807-0191202531120.
```

## Licença

- **Código** (`src/` e scripts de `corpus/`): MIT, no arquivo [`LICENSE`](LICENSE).
- **Dados tratados e resultados**: CC BY 4.0, no arquivo [`LICENSE-DADOS.md`](LICENSE-DADOS.md). Os rótulos derivam do *survey* de Bolognesi, Ribeiro e Codato; cite também a fonte original.

Os documentos partidários são documentos públicos dos partidos, registrados no TSE ou publicados em seus sites, e aparecem aqui só na versão mascarada.
