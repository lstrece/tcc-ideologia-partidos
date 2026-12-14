# Gera catalogo_documentos.csv: a lista de documentos partidarios (2018-2022)
# que o script coletar_e_tratar.py baixa e processa.
#
# Regra de associacao documento -> onda do survey:
#  * Estatutos: versao mais recente aprovada PELO PARTIDO ate 31/07 do ano da onda
#    (o survey foi aplicado em julho de 2018 e julho de 2022). Quando o TSE so
#    informa a data de anotacao, ela e usada como aproximacao.
#  * Outros documentos (programa, manifesto, resolucao): ano <= 2019 -> onda 2018;
#    ano >= 2021 -> onda 2022; documento vigente e mais antigo -> marcado em "observacao".
import csv

TSE = "TSE - pagina do partido (Partidos registrados)"
J = "https://www.justicaeleitoral.jus.br/arquivos/"
T = "https://www.tse.jus.br/partidos/"

# (sigla, onda, tipo, titulo, data_documento, url, fonte, observacao)
docs = [
# ---------------- ESTATUTOS (TSE) ----------------
("MDB",2018,"estatuto","Estatuto do PMDB","2017-12-18",J+"tse-estatuto-do-partido-pmdb-aprovado-em-18-12-2017",TSE,"data = anotacao no TSE"),
("MDB",2022,"estatuto","Estatuto do MDB","2022-02-17",T+"partidos-registrados-no-tse/arquivos/estatuto-do-partido-mdb-aprovado-em-17-2.2022",TSE,"data = anotacao no TSE"),
("PDT",2018,"estatuto","Estatuto do PDT de 12.3.2015","2015-03-12",J+"tse-estatuto-do-partido-pdt-aprovado-em-26-5-2015",TSE,"estatuto incorpora o Programa e as Cartas de Lisboa e Mendes"),
("PDT",2022,"estatuto","Estatuto do PDT de 21.1.2022","2022-01-21",T+"partidos-registrados-no-tse/arquivos/estatuto-do-partido-de-21-1-2022-aprovado-em-30-6.2022",TSE,"estatuto incorpora o Programa e as Cartas de Lisboa e Mendes"),
("PT",2018,"estatuto","Estatuto do PT de 3.6.2017","2017-06-03",J+"tse-estatuto-do-partido-pt-de-3-6-2017-aprovado-em-17-10-2017",TSE,""),
("PT",2022,"estatuto","Estatuto do PT de 20.7.2022","2022-07-20",T+"partidos-registrados-no-tse/arquivos-1/tse-estatuto-do-partido-de-20-7-2022-aprovado-em-1-6.2023",TSE,"anotado pelo TSE so em 1.6.2023"),
("PCdoB",2018,"estatuto","Estatuto do PCdoB de 17 a 19.11.2017","2017-11-19",J+"tse-estatuto-do-partido-de-17-19-11-2017-aprovado-em-12-2-2019",TSE,""),
("PCdoB",2022,"estatuto","Estatuto do PCdoB de 17.10.2021","2021-10-17",T+"partidos-registrados-no-tse/arquivos/estatuto-pc-do-b-fev-2022",TSE,""),
("PSB",2018,"estatuto","Estatuto do PSB de 2.12.2011","2011-12-02","http://www.justicaeleitoral.jus.br/arquivos/tse-estatuto-psb-de-02-12-2011-deferido-em-28-5-2013",TSE,"ultima versao no TSE; mesmo texto nas duas ondas"),
("PSB",2022,"estatuto","Estatuto do PSB de 2.12.2011","2011-12-02","http://www.justicaeleitoral.jus.br/arquivos/tse-estatuto-psb-de-02-12-2011-deferido-em-28-5-2013",TSE,"ultima versao no TSE; mesmo texto nas duas ondas"),
("PSDB",2018,"estatuto","Estatuto do PSDB de 9.12.2017","2017-12-09",T+"partidos-politicos/arquivos/tse-estatuto-psdb-de-09-12-2017-deferido-em-21-8-2018-substiuicao-em-10-2-2020",TSE,""),
("PSDB",2022,"estatuto","Estatuto do PSDB de 9.12.2017","2017-12-09",T+"partidos-politicos/arquivos/tse-estatuto-psdb-de-09-12-2017-deferido-em-21-8-2018-substiuicao-em-10-2-2020",TSE,"mesmo texto nas duas ondas"),
("PTC",2018,"estatuto","Estatuto do PTC de 22.2.2017","2017-02-22",J+"tse-estatuto-do-partido-ptc-de-20-2-2017-aprovado-tse-em-16-5-2017-formato-pdf",TSE,"PTC passou a se chamar AGIR"),
("AGIR",2022,"estatuto","Estatuto do AGIR de 12.7.2021","2021-07-12",T+"partidos-registrados-no-tse/arquivos-1/tse-estatuto-do-partido-de-12-7-2021-1649163247821",TSE,"ex-PTC"),
("PMN",2018,"estatuto","Estatuto do PMN de 1.10.2017","2017-10-01",J+"tse-estatuto-do-partido-pmn-de-1-10-2017-aprovado-em-5-6-2018-pdf",TSE,"PMN hoje se chama MOBILIZA"),
("PMN",2022,"estatuto","Estatuto do PMN de 25.7.2021","2021-07-25",T+"partidos-registrados-no-tse/arquivos-1/estatuto-do-partido-de-25-7-2021-formato-pdf-aprovado-parcialmente-em-5-12.2023",TSE,"PMN hoje se chama MOBILIZA"),
("PPS",2018,"estatuto","Estatuto do PPS de 6.12.2013","2013-12-06","http://www.justicaeleitoral.jus.br/arquivos/tse-estatuto-do-partido-pps-de-16-12-2013-aprovado-em-11-6-2014",TSE,"PPS virou CIDADANIA em 2019"),
("CIDADANIA",2022,"estatuto","Estatuto do Cidadania de 12.3.2022","2022-03-12",T+"partidos-registrados-no-tse/arquivos-1/estatuto-cidadania-12-3-2022-aprovado-em-15-6.2023",TSE,"ex-PPS"),
("PV",2018,"estatuto","Estatuto do PV de 26.11.2011","2011-11-26","http://www.justicaeleitoral.jus.br/arquivos/tse-estatuto-do-partido-verde-pv-de-26-11-2011",TSE,""),
("PV",2022,"estatuto","Estatuto do PV de 21.7.2022","2022-07-21",T+"partidos-registrados-no-tse/arquivos/tse-estatuto-do-partido-de-21-7-2022-aprovado-em-11-9.2023",TSE,""),
("AVANTE",2018,"estatuto","Estatuto do Avante de 21.7.2018","2018-07-21",J+"tse-estatuto-do-avante-de-21-7-2018-anotado-em-10-8-2018",TSE,""),
("AVANTE",2022,"estatuto","Estatuto do Avante de 23.7.2022","2022-07-23",T+"partidos-registrados-no-tse/arquivos/estatuto-do-partido-avante-de-23-7.2022",TSE,""),
("PP",2018,"estatuto","Estatuto do PP de 5.12.2017","2017-12-05",J+"tse-estatuto-partido-de-5-12-2017-aprovado-em-11-9-2018-1554142958401",TSE,""),
("PP",2022,"estatuto","Estatuto do PP de 22.4.2021","2021-04-22",T+"partidos-politicos/arquivos/estatuto-do-partido-progressista-aprovado-em-agosto-2021",TSE,""),
("PSTU",2018,"estatuto","Estatuto do PSTU de 17.3.2013","2013-03-17",J+"tse-estatuto-do-pstu-aprovado-em-11-9-2014",TSE,"mesmo texto nas duas ondas"),
("PSTU",2022,"estatuto","Estatuto do PSTU de 17.3.2013","2013-03-17",J+"tse-estatuto-do-pstu-aprovado-em-11-9-2014",TSE,"mesmo texto nas duas ondas"),
("PCB",2018,"estatuto","Estatuto do PCB de 25.6.2017","2017-06-25",J+"tse-estatuto-do-partido-de-25-6-2017-aprovado-em-21-8-2018",TSE,""),
("PCB",2022,"estatuto","Estatuto do PCB de 3.3.2022","2022-03-03",T+"partidos-registrados-no-tse/arquivos/estatuto-pcb",TSE,""),
("PRTB",2018,"estatuto","Estatuto do PRTB de 25.11.2017","2017-11-25",J+"tse-estatuto-prtb-aprovado-em-25-11-2017-deferido-tse-em-28-06-2018-1534199020704",TSE,"mesmo texto nas duas ondas"),
("PRTB",2022,"estatuto","Estatuto do PRTB de 25.11.2017","2017-11-25",J+"tse-estatuto-prtb-aprovado-em-25-11-2017-deferido-tse-em-28-06-2018-1534199020704",TSE,"mesmo texto nas duas ondas"),
("DC",2018,"estatuto","Estatuto do PSDC/DC de 27.6.2017","2017-06-27",J+"tse-estatuto-psdc-de-27-6-2017-deferido-em-17-5-2018-1554227207213",TSE,""),
("DC",2022,"estatuto","Estatuto do DC de 24.3.2022","2022-03-24",T+"arquivos/dc-estatuto-do-partido-de-24-3-2022-aprovado-em-20-11.2023",TSE,""),
("PCO",2018,"estatuto","Estatuto do PCO de 9.12.1995","1995-12-09",J+"estatuto-do-partido-da-causa-operaria-de-9-12.1995",TSE,"unica versao no TSE; mesmo texto nas duas ondas"),
("PCO",2022,"estatuto","Estatuto do PCO de 9.12.1995","1995-12-09",J+"estatuto-do-partido-da-causa-operaria-de-9-12.1995",TSE,"unica versao no TSE; mesmo texto nas duas ondas"),
("PODE",2018,"estatuto","Estatuto do Podemos de 23.2.2017","2017-02-23",J+"estatuto-podemos-de-19-2-2016-aprovado-em-16-5-2017",TSE,"mesmo texto nas duas ondas"),
("PODE",2022,"estatuto","Estatuto do Podemos de 23.2.2017","2017-02-23",J+"estatuto-podemos-de-19-2-2016-aprovado-em-16-5-2017",TSE,"mesmo texto nas duas ondas"),
("PRB",2018,"estatuto","Estatuto do PRB de 24.2.2014","2014-02-24",J+"tse-estatuto-do-partido-prb-de-24-2-2014-aprovado-em-5-8-2014",TSE,"PRB virou REPUBLICANOS em 2019"),
("REPUBLICANOS",2022,"estatuto","Estatuto do Republicanos de 13.12.2021","2021-12-13",T+"partidos-registrados-no-tse/arquivos/tse-estatuto-do-partido-republicanos-28-04-2022",TSE,"ex-PRB"),
("PSOL",2018,"estatuto","Estatuto do PSOL de 2.12.2017","2017-12-02",J+"tse-estatuto-psol-de-2-12-2017-deferido-em-11-12-2018",TSE,"mesmo texto nas duas ondas"),
("PSOL",2022,"estatuto","Estatuto do PSOL de 2.12.2017","2017-12-02",J+"tse-estatuto-psol-de-2-12-2017-deferido-em-11-12-2018",TSE,"mesmo texto nas duas ondas"),
("PR",2018,"estatuto","Estatuto do PR de 2.5.2015","2015-05-02",J+"tse-estatuto-do-partido-pr-de-2-5-2015-aprovado-em-13-8-2015",TSE,"PR virou PL em 2019"),
("PL",2022,"estatuto","Estatuto do PL (anotado em 31.3.2022)","2022-03-31",T+"arquivos/tse-estatuto-do-partido-pl-31-03.22",TSE,"ex-PR; data = anotacao no TSE"),
("PSD",2018,"estatuto","Estatuto do PSD (anotado em 20.2.2018)","2018-02-20",J+"tse-estatuto-do-psd-deferido-em-20-fevereiro-2018",TSE,"data = anotacao no TSE"),
("PSD",2022,"estatuto","Estatuto do PSD de 27.4.2022","2022-04-27",T+"arquivos/psd-estatuto-do-partido-de-27-4-2022-aprovado-em-20-11.2023",TSE,""),
("SOLIDARIEDADE",2018,"estatuto","Estatuto do Solidariedade de 17.2.2016","2016-02-17",J+"tse-estatuto-solidariedade-de-17-2-2016-aprovado-em-28-6-2018",TSE,""),
("SOLIDARIEDADE",2022,"estatuto","Estatuto do Solidariedade de 28.4.2022","2022-04-28",T+"partidos-registrados-no-tse/arquivos/estatuto-do-partido-solenidade-2022",TSE,""),
("NOVO",2018,"estatuto","Estatuto do NOVO (anotado em 26.4.2018)","2018-04-26",J+"tse-estatuto-do-partido-novo-aprovado-em-26-04-2018",TSE,"mesmo texto nas duas ondas"),
("NOVO",2022,"estatuto","Estatuto do NOVO (anotado em 26.4.2018)","2018-04-26",J+"tse-estatuto-do-partido-novo-aprovado-em-26-04-2018",TSE,"mesmo texto nas duas ondas"),
("REDE",2018,"estatuto","Estatuto da Rede (anotado em 1.2.2017)","2017-02-01",J+"tse-resolucao-do-partido-rede-sustentabilidade-aprovado-em-1-2-2017",TSE,""),
("REDE",2022,"estatuto","Estatuto da Rede (anotado em 19.6.2020)","2020-06-19",T+"partidos-registrados-no-tse/arquivos/tse-estatuto-rede-19062020",TSE,""),
("PMB",2018,"estatuto","Estatuto do PMB (anotado em 19.4.2016)","2016-04-19",J+"tse-estatuto-pmb-de-9-10-2015-deferido-em-19-4-2016",TSE,"PMB hoje se chama DEMOCRATA"),
("PMB",2022,"estatuto","Estatuto do PMB de 24.4.2021","2021-04-24",T+"partidos-registrados-no-tse/arquivos-1/estatuto-pmb-de-24-4-2021-aprovado-em-10-2.2022",TSE,"PMB hoje se chama DEMOCRATA"),
("UP",2022,"estatuto","Estatuto da Unidade Popular","2019-12-10",T+"partidos-registrados-no-tse/arquivos/tse-estatuto-unidade-popular",TSE,"data aproximada (registro do partido)"),
("UNIAO",2022,"estatuto","Estatuto do Uniao Brasil (8.2.2022)","2022-02-08",T+"partidos-registrados-no-tse/arquivos/tse-estatuto-uniao-brasil-8-2-2022",TSE,"fusao DEM + PSL"),
# Partidos extintos: paginas removidas do site do TSE
("DEM",2018,"estatuto","Estatuto do DEM","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no Uniao Brasil (2022)"),
("PSL",2018,"estatuto","Estatuto do PSL","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no Uniao Brasil (2022)"),
("PTB",2018,"estatuto","Estatuto do PTB","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no PRD (2023)"),
("PTB",2022,"estatuto","Estatuto do PTB","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no PRD (2023)"),
("PATRIOTA",2018,"estatuto","Estatuto do Patriota","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no PRD (2023)"),
("PATRIOTA",2022,"estatuto","Estatuto do Patriota","", "", "", "NAO LOCALIZADO: pagina removida do TSE apos a fusao no PRD (2023)"),
("PROS",2018,"estatuto","Estatuto do PROS","", "", "", "NAO LOCALIZADO: incorporado ao Solidariedade (2023)"),
("PROS",2022,"estatuto","Estatuto do PROS","", "", "", "NAO LOCALIZADO: incorporado ao Solidariedade (2023)"),
("PSC",2018,"estatuto","Estatuto do PSC","", "", "", "NAO LOCALIZADO: incorporado ao Podemos (2023)"),
("PSC",2022,"estatuto","Estatuto do PSC","", "", "", "NAO LOCALIZADO: incorporado ao Podemos (2023)"),
("PHS",2018,"estatuto","Estatuto do PHS","", "", "", "NAO LOCALIZADO: incorporado ao Podemos (2019)"),
("PRP",2018,"estatuto","Estatuto do PRP","", "", "", "NAO LOCALIZADO: incorporado ao Patriota (2019)"),
("PPL",2018,"estatuto","Estatuto do PPL","", "", "", "NAO LOCALIZADO: incorporado ao PCdoB (2019)"),
# ---------------- PROGRAMAS, MANIFESTOS E RESOLUCOES ----------------
("PCdoB",2018,"programa","Programa Socialista e Estatuto (edicao 2019)","2019-10-01","https://pcdob.org.br/wp-content/uploads/2019/10/Estatuto-e-Programa-revisado.pdf","Site oficial do PCdoB",""),
("PCdoB",2022,"resolucao","Resolucao Politica do 15o Congresso","2021-10-17","https://pcdob.org.br/wp-content/uploads/2022/09/15o-Congresso_-Resolucao-Politica-PCdoB.pdf","Site oficial do PCdoB","copia impressa da pagina web (cabecalhos com data/hora)"),
("PSB",2018,"manifesto","Manifesto do PSB","1985-01-01","https://psb40.org.br/wp-content/uploads/2016/09/MANIFESTO_PSB.pdf","Site oficial do PSB","documento antigo, vigente ate o novo manifesto de 2022"),
("PSB",2022,"resolucao","Documento do Diretorio Nacional (21.8.2021)","2021-08-21","https://psb40.org.br/wp-content/uploads/2021/08/Documento-Diret%C3%B3rio-Nacional-21-08-2021_FINAL.pdf","Site oficial do PSB",""),
("PSDB",2018,"programa","Programa Partidario do PSDB (23.11.2007)","2007-11-23","http://www.justicaeleitoral.jus.br/arquivos/programa-partidario-psdb-resolucao-tse-no-23-100.2009",TSE,"programa vigente; anterior ao periodo"),
("PSDB",2022,"programa","Programa Partidario do PSDB (23.11.2007)","2007-11-23","http://www.justicaeleitoral.jus.br/arquivos/programa-partidario-psdb-resolucao-tse-no-23-100.2009",TSE,"programa vigente; anterior ao periodo"),
("PSOL",2018,"resolucao","Resolucao do DN do PSOL sobre eleicoes 2020 e programa (26.5.2019)","2019-05-26","https://psol50.org.br/wp-content/uploads/2019/05/RESOLUCAO.ELEICOES2020.DNPSOL.26052019.pdf","Site oficial do PSOL",""),
("PSOL",2022,"programa","Diretrizes programaticas da Federacao PSOL-REDE","2022-06-01","https://psol50.org.br/wp-content/uploads/2022/06/DIRETRIZES-PROGRAMATICAS-FEDERACAO-PSOL-E-REDE.pdf","Site oficial do PSOL","DOCUMENTO CONJUNTO PSOL+REDE: decidir se entra no treino"),
("NOVO",2018,"programa","Principios do Partido Novo","","","","REMOVIDO: o link apontava para um plano de governo municipal (Ipatinga, 2024), documento de candidatura"),
("MDB",2018,"programa","Uma Ponte para o Futuro (Fundacao Ulysses Guimaraes)","2015-10-29","https://www.epsjv.fiocruz.br/sites/default/files/files/ponteparaofuturo.pdf","Copia hospedada pela Fiocruz/EPSJV","documento de 2015; copia em site de terceiros"),
("UNIAO",2022,"manifesto","Manifesto de fundacao do Uniao Brasil","2021-10-06","https://storage.jornaldacidadeonline.com.br/arquivos/615dc0f4957c9.pdf","Copia em site de noticias","original no site do DEM (fora do ar); conferir integridade"),
]

campos = ["doc_id","sigla","onda","tipo","titulo","data_documento","url","fonte","status","arquivo","observacao"]
with open("catalogo_documentos.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=campos); w.writeheader()
    arquivos = {}
    for i,(s,o,t,tit,d,u,fo,ob) in enumerate(docs,1):
        if u:
            arquivos.setdefault(u, f"{s}_{t}_{(d or 'sd')[:10]}".replace("-",""))
            arq = arquivos[u] + ".pdf"
            st = ("link_verificado" if any(d in u for d in ("://www.tse.jus.br", "justicaeleitoral.jus.br", "psol50.org.br/wp-content"))
                  else "link_nao_testado")
        else:
            arq, st = "", ("removido" if ob.startswith("REMOVIDO") else "nao_localizado")
        w.writerow(dict(doc_id=f"D{i:03d}",sigla=s,onda=o,tipo=t,titulo=tit,data_documento=d,url=u,fonte=fo,status=st,arquivo=arq,observacao=ob))
print(len(docs), "linhas")
