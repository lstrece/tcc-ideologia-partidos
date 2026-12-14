# W-NOMINATE das votações nominais do Plenário da Câmara (57ª legislatura, 2023 em diante)
# e comparação com as estimativas pós-2022 dos modelos (Metodologia 3.6, protocolo 3).
#
# Uso, a partir da raiz do repositório:   Rscript src/wnominate_camara.R
# Entradas: arquivos anuais de Dados Abertos da Câmara (baixados para camara/ na 1ª vez)
#           e out/p3_estimativas_pos_2022.csv (gerado por experimentos.py).
# Saídas (em out/): wnominate_deputados.csv, wnominate_partidos.csv, wnominate_comparacao.csv,
#                   wnominate_spearman.csv, wnominate_vs_survey_2022.csv

suppressPackageStartupMessages({ library(pscl); library(wnominate); library(data.table) })
set.seed(42)

ANOS      <- 2023:2026
LEGISLAT  <- "57"
MIN_VOTOS <- 20        # deputado precisa ter votado em pelo menos 20 votações
LOP       <- 0.025     # descarta votações em que a minoria tem menos de 2,5% (padrão do wnominate)
dir.create("camara", showWarnings = FALSE)
dir.create("out", showWarnings = FALSE)

baixa <- function(tipo, ano) {
  arq <- file.path("camara", sprintf("%s-%d.csv", tipo, ano))
  if (!file.exists(arq)) {
    url <- sprintf("https://dadosabertos.camara.leg.br/arquivos/%s/csv/%s-%d.csv", tipo, tipo, ano)
    message("Baixando ", url)
    download.file(url, arq, mode = "wb", quiet = TRUE)
  }
  as.data.frame(fread(arq, sep = ";", encoding = "UTF-8", colClasses = "character", showProgress = FALSE))
}

# ------------------------------------------------------------------ votações do Plenário
votacoes <- do.call(rbind, lapply(ANOS, function(a) baixa("votacoes", a)[, c("id", "siglaOrgao")]))
plen <- unique(votacoes$id[votacoes$siglaOrgao == "PLEN"])
votos <- do.call(rbind, lapply(ANOS, function(a)
  baixa("votacoesVotos", a)[, c("idVotacao", "voto", "deputado_id", "deputado_nome",
                                 "deputado_siglaPartido", "deputado_idLegislatura")]))
votos <- votos[votos$idVotacao %in% plen & votos$deputado_idLegislatura == LEGISLAT, ]
votos <- votos[!duplicated(votos[, c("idVotacao", "deputado_id")]), ]

# Texto sem acento e em maiúsculas (siglas iguais às dos experimentos, ex.: UNIAO, MISSAO)
pad <- function(s) toupper(chartr(
  "\u00c1\u00c0\u00c2\u00c3\u00c9\u00ca\u00cd\u00d3\u00d4\u00d5\u00da\u00c7\u00e1\u00e0\u00e2\u00e3\u00e9\u00ea\u00ed\u00f3\u00f4\u00f5\u00fa\u00e7",
  "AAAAEEIOOOUCaaaaeeiooouc", enc2utf8(s)))

# Sim = 1; Não e Obstrução = 6 (a obstrução é uma forma de votar contra);
# Abstenção, Artigo 17 e ausência = 9 (faltante)
v <- pad(votos$voto)
votos$cod <- ifelse(v == "SIM", 1, ifelse(v %in% c("NAO", "OBSTRUCAO"), 6, 9))
votos$partido <- pad(votos$deputado_siglaPartido)
votos <- votos[!(votos$partido %in% c("S.PART.", "S.PART", "")), ]

# Unidade = deputado-partido: quem trocou de partido vira um "legislador" para cada partido,
# para que a média de cada partido use só os votos dados enquanto o deputado estava nele.
votos$leg <- paste(votos$deputado_id, votos$partido, sep = "_")
legs <- unique(votos[, c("leg", "deputado_nome", "partido")])
ids_v <- unique(votos$idVotacao)

M <- matrix(9, nrow = nrow(legs), ncol = length(ids_v), dimnames = list(legs$leg, ids_v))
M[cbind(match(votos$leg, legs$leg), match(votos$idVotacao, ids_v))] <- votos$cod
# deputado-partido sem nenhum voto naquela votação continua 9 (faltante)
message(sprintf("Matriz: %d deputados-partido x %d votações do Plenário", nrow(M), ncol(M)))

rc <- rollcall(M, yea = 1, nay = 6, missing = 9, notInLegis = 0,
               legis.names = legs$leg, legis.data = legs,
               desc = "Câmara dos Deputados, 57ª legislatura, Plenário")

# Polaridade: o deputado do PL com mais votos fica no lado positivo (direita)
n_votos <- rowSums(M != 9)
cand <- which(legs$partido == "PL")
pol <- cand[which.max(n_votos[cand])]
res <- wnominate(rc, dims = 2, minvotes = MIN_VOTOS, lop = LOP, polarity = c(pol, pol), verbose = FALSE)

dep <- data.frame(legs, n_votos = n_votos, coord1D = res$legislators$coord1D,
                  coord2D = res$legislators$coord2D, row.names = NULL)
dep <- dep[!is.na(dep$coord1D), ]
fwrite(dep, "out/wnominate_deputados.csv")
message(sprintf("Ajuste: %d deputados-partido e %d votações usadas; APRE 1D = %.3f; GMP 1D = %.3f",
                nrow(dep), sum(!is.na(res$rollcalls$midpoint1D)),
                res$fits["apre1D"], res$fits["gmp1D"]))

# ------------------------------------------------------------------ média por partido
part <- aggregate(coord1D ~ partido, data = dep, FUN = mean)
part$n_deputados <- aggregate(coord1D ~ partido, data = dep, FUN = length)$coord1D
part <- part[order(part$coord1D), ]
fwrite(part, "out/wnominate_partidos.csv")
print(part, row.names = FALSE)

# ------------------------------------------------------------------ comparação com os modelos
est <- as.data.frame(fread("out/p3_estimativas_pos_2022.csv", encoding = "UTF-8"))
names(est)[1] <- "partido"
comp <- merge(est, part, by = "partido")
fwrite(comp, "out/wnominate_comparacao.csv")

# todas as colunas numéricas de estimativa, menos as constantes (linha de base ingênua)
colunas <- names(comp)[sapply(comp, is.numeric)]
colunas <- setdiff(colunas, c("coord1D", "n_deputados"))
colunas <- colunas[sapply(colunas, function(cl) isTRUE(sd(comp[[cl]], na.rm = TRUE) > 0))]
sp <- do.call(rbind, lapply(colunas, function(cl) {
  ok <- !is.na(comp[[cl]])
  t <- suppressWarnings(cor.test(comp[[cl]][ok], comp$coord1D[ok], method = "spearman", exact = FALSE))
  data.frame(estimativa = cl, n_partidos = sum(ok), spearman = round(unname(t$estimate), 3),
             p_valor = signif(t$p.value, 3))
}))
fwrite(sp, "out/wnominate_spearman.csv")
cat("\nPartidos do conjunto de aplicação com deputados na Câmara:", paste(comp$partido, collapse = ", "), "\n")
cat("Sem deputados (ficam fora da comparação):", paste(setdiff(est$partido, comp$partido), collapse = ", "), "\n\n")
print(sp, row.names = FALSE)

# ------------------------------------------------------------------ referência: todos os partidos x survey 2022
# (mostra até que ponto a 1ª dimensão das votações acompanha a escala dos especialistas)
docs <- as.data.frame(fread("dados/documentos_rodadas_v2.csv", encoding = "UTF-8"))
s22 <- unique(docs[docs$onda == 2022 & !is.na(docs$ideologia_media), c("sigla", "ideologia_media")])
names(s22) <- c("partido", "media_especialistas_2022")
ref <- merge(part, s22, by = "partido")
t <- suppressWarnings(cor.test(ref$media_especialistas_2022, ref$coord1D, method = "spearman", exact = FALSE))
cat(sprintf("\nReferência: W-NOMINATE x especialistas 2022, %d partidos: Spearman = %.3f (p = %.3g)\n",
            nrow(ref), t$estimate, t$p.value))
fwrite(ref, "out/wnominate_vs_survey_2022.csv")
cat("\nfim\n")
