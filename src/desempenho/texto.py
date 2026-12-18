"""Redação da seção 2.2 a partir das tabelas e dos dados dos gráficos."""

from src.exportacao.estilo import percentual
from src.texto_rim.comum import Bloco, Periodo, fixo, juntar, molde, revisar


SEM_META = "Sem meta estabelecida"
SATISFATORIO = "Satisfatório"


def _lideres(serie, limite=1):
    pontos = serie.dropna().loc[lambda s: s.gt(0)].nlargest(limite, keep="all")
    return list(pontos.items())


def _status(status):
    return "ações sem meta estabelecida para o período" if status == SEM_META else f'ações no intervalo "{status}"'


def _tabela5(tabela, bimestre):
    ancora = "depois_T5"
    cols = [f"percentual_acoes_validas_{d}" for d in ("fisico", "orcamentario")]
    fisico, orcamento = (_lideres(tabela[c], 2) for c in cols)
    if not fisico or not orcamento:
        return revisar("T5.ANALISE", ancora, "R02")
    (f1, p1), (o1, q1) = fisico[0], orcamento[0]
    liga = "De mesmo modo, para" if f1 == o1 and bimestre != 3 else "Para"
    texto = (
        f"Da análise dos dados da Tabela 5, verifica-se a maior representatividade das {_status(f1)}, "
        f"para o desempenho físico, representando {percentual(p1)} do total de ações consideradas válidas. "
        f"{liga} o desempenho orçamentário, verifica-se a maior representatividade das {_status(o1)}, "
        f"representando {percentual(q1)} do total de ações válidas."
    )
    ramo = "T5.LIGA.MESMO" if liga.startswith("De mesmo") else "T5.LIGA.CURTA"
    if len(fisico) > 1 and len(orcamento) > 1:
        (f2, p2), (o2, q2) = fisico[1], orcamento[1]
        if f2 == o2:
            texto += f" Em seguida, tem-se as {_status(f2)}, com {percentual(p2)} no desempenho físico e {percentual(q2)} no orçamentário."
            ramo = "T5.S1" if f2 == SEM_META else "T5.S3"
        else:
            texto += (f" Em seguida, no desempenho físico, aparecem as {_status(f2)} ({percentual(p2)}). "
                      f"No orçamentário, seguem as {_status(o2)} ({percentual(q2)}).")
            ramo = "T5.S2"
    return Bloco("T5.ANALISE", ancora, texto, "D+C", ramo)


def _tabela6(tabela):
    ancora = "depois_T6"
    colunas = [f"percentual_acoes_validas_{d}_{g}" for g in ("demais", "estrategicos") for d in ("fisico", "orcamentario")]
    lideres = [_lideres(tabela[c]) for c in colunas]
    if not all(lideres):
        return revisar("T6.ANALISE", ancora, "R02")
    (df, pdf), (do, pdo), (ef, pf), (eo, po) = (itens[0] for itens in lideres)
    pf, po = percentual(pf), percentual(po)
    if ef == eo == SEM_META:
        ramo = "T6.F1"
        frase = f"tiveram maior frequência de ações sem programação no físico ({pf}) e no orçamentário ({po})"
    elif ef == SATISFATORIO and eo == SEM_META:
        ramo = "T6.F2"
        frase = f"tiveram predominância de ações no intervalo \"Satisfatório\" no físico ({pf}) e de ações sem meta no orçamentário ({po})"
    elif ef == SATISFATORIO and eo == "Crítico":
        ramo = "T6.F3"
        frase = f"apresentaram predominância do intervalo \"Satisfatório\" no físico ({pf}) e do \"Crítico\" no orçamentário ({po})"
    elif ef == "Sem execução" and eo == SATISFATORIO:
        ramo = "T6.F4"
        frase = f"concentraram ações no intervalo \"Sem execução\" no físico ({pf}) e no \"Satisfatório\" no orçamentário ({po})"
    else:
        ramo = "T6.F5"
        frase = f"concentraram {_status(ef)} no físico ({pf}) e {_status(eo)} no orçamentário ({po})"
    texto = (f"Entre os Demais Projetos e Atividades, predominaram as {_status(df)} no desempenho físico "
             f"({percentual(pdf)}) e as {_status(do)} no orçamentário ({percentual(pdo)}). "
             f"Por sua vez, os Projetos Estratégicos {frase}.")
    return Bloco("T6.ANALISE", ancora, texto, "D+C", ramo)


def _grafico1(dados):
    lideres = [_lideres(dados[d]) for d in ("Físico", "Orçamentário")]
    if not all(lideres):
        return revisar("G1.TEXTO", "depois_G1", "R02")
    (f, p), (o, q) = (s[0] for s in lideres)
    texto = molde("G1.TEXTO", status_fis=f, pct_fis=percentual(p), status_orc=o, pct_orc=percentual(q),
                  de_mesmo_modo="de mesmo modo," if f == o else "").replace("e,  a", "e a")
    return Bloco("G1.TEXTO", "depois_G1", texto, "D+C", "G1.IGUAL" if f == o else "G1.DIF")


def _grafico2(dados, periodo, modo_fiel):
    ancora = "depois_G2"
    lideres = [_lideres(linha) for _, linha in dados.iterrows()]
    if len(lideres) != 4 or not all(lideres):
        return [revisar("G2.TEXTO", ancora, "R02"), revisar("CONCLUSAO", ancora, "R02")]
    slots = {}
    for n, lista in enumerate(lideres, 1):
        status, porcentagem = lista[0]
        slots.update({f"s{n}": status, f"p{n}": percentual(porcentagem)})
    texto = molde("G2.TEXTO", **slots)
    if not modo_fiel:
        texto = texto.replace("Situação que se repete nos Projetos Estratégicos com", "Nos Projetos Estratégicos, observa-se")
    blocos = [Bloco("G2.TEXTO", ancora, texto, "D", "G2")]
    nomes = (
        "físico dos Demais Projetos e Atividades", "orçamentário dos Demais Projetos e Atividades",
        "físico dos Projetos Estratégicos", "orçamentário dos Projetos Estratégicos",
    )
    excecoes = [(nome, slots[f"s{i}"]) for i, nome in enumerate(nomes, 1) if slots[f"s{i}"] != SATISFATORIO]
    periodo_txt = f"em {periodo.ano}" if periodo.anual else f"no {periodo.bimestre}º bimestre de {periodo.ano}"
    if len(excecoes) == 4:
        conclusao = f"O Gráfico 2 apresenta os seguintes intervalos predominantes {periodo_txt}: " + juntar(
            f'"{status.title()}" no desempenho {nome}' for nome, status in excecoes
        ) + "."
    elif excecoes:
        conclusao = f"O desempenho satisfatório predominou {periodo_txt}, com exceção de " + juntar(
            f'desempenho {nome}, em que predominou "{status.title()}"' for nome, status in excecoes
        ) + "."
    else:
        conclusao = f"Sendo assim, afirma-se que o desempenho satisfatório foi predominante {periodo_txt}."
    demais_diferem = any(slots[f"s{i}"] != SATISFATORIO for i in (1, 2))
    if demais_diferem:
        ramo = "CONC.C5"
    elif len(excecoes) < 2:
        ramo = "CONC.C2" if excecoes else "CONC.C1"
    else:
        ramo = "CONC.C3" if slots["s3"] == slots["s4"] else "CONC.C4"
    blocos.append(Bloco("CONCLUSAO", ancora, conclusao, "C", ramo, ("R03",) if demais_diferem else ()))
    return blocos


def analisar(tabelas, graficos, acoes, ano, bimestre, *, modo_fiel=True):
    periodo = Periodo(ano, bimestre)
    t5 = tabelas["Tabela 5"].set_index("intervalo_desempenho")
    t6 = tabelas["Tabela 6"].set_index("intervalo_desempenho")
    blocos = [fixo("A-22", "inicio", ano=ano)]
    for ancora, tabela, total, grupos in (("depois_T5", t5, "Total", ("",)),
                                          ("depois_T6", t6, "Total Geral", ("_demais", "_estrategicos"))):
        for numero, dimensao, rotulo in ((1, "fisico", "físico"), (2, "orcamentario", "orçamentário")):
            validas = sum(int(tabela.at[total, f"qtd_acoes_validas_{dimensao}{grupo}"]) for grupo in grupos)
            marca = "¹" if numero == 1 else "²"
            frase = "foi considerada válida" if validas == 1 else "foram consideradas válidas"
            blocos.append(Bloco(f"NOTA.{total}.{dimensao}", ancora,
                f"{marca} Para o desempenho {rotulo}, do total de {len(acoes)} ações, {validas} {frase}."))
        if ancora == "depois_T5":
            nao_orc = acoes["codigo_tipo_acao"].eq("5")
            n_nao_orc = int(nao_orc.sum())
            n_transpostas = int((~nao_orc & ~acoes["valida_orcamentaria"]).sum())
            primeira = {0: "nenhuma ação não orçamentária", 1: "uma ação não orçamentária"}.get(n_nao_orc, f"{n_nao_orc} ações não orçamentárias")
            segunda = {0: "nenhuma ação transposta ou institucionalizada", 1: "uma ação transposta ou institucionalizada"}.get(
                n_transpostas, f"{n_transpostas} ações transpostas ou institucionalizadas")
            blocos.append(Bloco("INVALIDAS", ancora, molde("A-22-INVALIDAS") +
                         f" O cadastro registra {primeira} e {segunda} por crédito especial ou crédito extraordinário."))
            blocos.extend((_tabela5(t5, bimestre), _grafico1(graficos[1]), fixo("T6.APRESENTA", "antes_T6")))
    blocos.extend((_tabela6(t6), fixo("G2.APRESENTA", "antes_G2"), *_grafico2(graficos[2], periodo, modo_fiel)))
    return blocos
