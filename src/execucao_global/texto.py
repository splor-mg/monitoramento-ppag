"""Redação da seção 2.1 do RIM a partir das Tabelas 1 a 4."""

import pandas as pd

from src.config import GRUPOS
from src.exportacao.estilo import percentual, reais
from src.texto_rim.comum import Bloco, Periodo, fixo, juntar, lista_valores, molde, ranking, revisar


FISCAL = "Orçamento Fiscal"
INVESTIMENTO = "Orçamento de Investimento das Empresas Controladas pelo Estado"
DEMAIS = "Demais Projetos e Atividades"
ESTRATEGICOS = "Projetos Estratégicos"


def _tabela1(tabela, periodo, coluna_taxa):
    ancora = "depois_T1"
    linhas = tabela.set_index("tipo_orcamento")
    nomes = [FISCAL, INVESTIMENTO, "Total Geral"]
    if not set(nomes).issubset(linhas.index) or linhas.loc[nomes, ["analise_vertical", coluna_taxa]].isna().any().any():
        return revisar("T1.ANALISE", ancora, "R02")
    fiscal, investimento = linhas.loc[FISCAL], linhas.loc[INVESTIMENTO]
    parte_f, parte_i = fiscal["analise_vertical"], investimento["analise_vertical"]
    fx, ix = fiscal[coluna_taxa], investimento[coluna_taxa]
    maior, menor = ("fiscal", "de investimento") if fx >= ix else ("de investimento", "fiscal")
    alertas = ("R01",) if parte_i > parte_f else ()
    if not periodo.anual and not alertas and fx != ix:
        texto = molde(
            "T1.ANALISE", no_periodo=periodo.no_periodo.capitalize(), pct_fiscal_realizado=percentual(parte_f),
            pct_invest_realizado=percentual(parte_i), tipo_maior=maior, tipo_menor=menor,
            pct_exec_maior=percentual(max(fx, ix)), pct_exec_menor=percentual(min(fx, ix)),
            pct_exec_total=percentual(linhas.at["Total Geral", coluna_taxa]),
        )
    else:
        base = "no exercício" if periodo.anual else "para o período"
        texto = (f"{periodo.no_periodo.capitalize()}, a participação na despesa realizada foi de "
                 f"{percentual(parte_f)} no orçamento fiscal e {percentual(parte_i)} no orçamento de investimento. "
                 f"Em relação ao valor programado {base}, as taxas foram de {percentual(fx)} no orçamento fiscal "
                 f"e {percentual(ix)} no de investimento. A taxa global foi de {percentual(linhas.at['Total Geral', coluna_taxa])}.")
    return Bloco("T1.ANALISE", ancora, texto, "D+C", "T1.R1" if fx >= ix else "T1.R2", alertas)


def _tabela2(tabela, acoes, coluna_taxa):
    ancora = "depois_T2"
    linhas = tabela.set_index("tipo_acompanhamento")
    if not {DEMAIS, ESTRATEGICOS}.issubset(linhas.index):
        return revisar("T2.ANALISE", ancora, "R02")
    d, e = linhas.loc[DEMAIS], linhas.loc[ESTRATEGICOS]
    if pd.isna([d["analise_vertical"], e["analise_vertical"], d[coluna_taxa], e[coluna_taxa]]).any():
        return revisar("T2.ANALISE", ancora, "R02")
    contagens = acoes["tipo_acompanhamento"].value_counts()
    if d["analise_vertical"] > e["analise_vertical"]:
        texto = molde("T2.ANALISE", pct_demais=percentual(d["analise_vertical"]),
                      pct_estrat=percentual(e["analise_vertical"]), n_acoes=len(acoes),
                      n_estrat=contagens.get(ESTRATEGICOS, 0), n_demais=contagens.get(DEMAIS, 0),
                      pct_exec_demais=percentual(d[coluna_taxa]), pct_exec_estrat=percentual(e[coluna_taxa]))
    else:
        texto = (
            f"Os Demais Projetos e Atividades responderam por {percentual(d['analise_vertical'])} do realizado "
            f"e os Projetos Estratégicos, por {percentual(e['analise_vertical'])}. Das {len(acoes)} ações, "
            f"{contagens.get(DEMAIS, 0)} eram Demais Projetos e Atividades e "
            f"{contagens.get(ESTRATEGICOS, 0)} eram Projetos Estratégicos. "
            f"As taxas de execução foram de {percentual(d[coluna_taxa])} e {percentual(e[coluna_taxa])}, respectivamente."
        )
    return Bloco("T2.ANALISE", ancora, texto, ramo="T2")


def _areas(tabela, periodo, taxa):
    ancora = "depois_T3"
    detalhes = tabela.loc[tabela["codigo_area_tematica"].notna()]
    nomes = GRUPOS[:2]
    listas = [
        detalhes.loc[detalhes["grupo_area_tematica"].eq(grupo), "area_tematica"].drop_duplicates().sort_values().tolist()
        for grupo in nomes
    ]
    fixo_areas = (
        f"Existem {sum(map(len, listas))} áreas temáticas, sendo {len(listas[0])} finalísticas e "
        f"{len(listas[1])} de apoio e suporte.\n\n" +
        "\n\n".join(f"- {nome}: {juntar(itens)}." for nome, itens in zip(nomes, listas, strict=True) if itens)
    )
    blocos = [fixo("A-21-T3", "antes_T3", lista_areas=fixo_areas)]
    grupos = detalhes.groupby("grupo_area_tematica")[["programado_anual", "programado_periodo"]].sum().reindex([*nomes, "Outros"], fill_value=0)
    valores = grupos["programado_anual"]
    partes = dict(zip(nomes, ("Finalísticas", "de Apoio e Suporte"), strict=True))
    lider, outro = sorted(nomes, key=valores.get, reverse=True)
    alerta_anual = ("R04",) if valores["Outros"] > valores[outro] else ()
    if valores[lider] > valores[outro]:
        texto = molde("T3.A", grupo_maior=partes[lider], grupo_menor=partes[outro],
                      ano=periodo.ano, valor_grupo_maior=reais(valores[lider]),
                      valor_grupo_menor=reais(valores[outro]), valor_outros=reais(valores["Outros"]))
        blocos.append(Bloco("T3.A", ancora, texto, "D+C", "T3A.R1" if lider == nomes[1] else "T3A.R2", alerta_anual))
    else:
        blocos.append(Bloco("T3.A", ancora, f"As Áreas Temáticas Finalísticas e as de Apoio e Suporte tiveram "
                            f"a mesma programação anual, de {reais(valores[lider])} em cada grupo. "
                            f"A programação de Outros Poderes foi de {reais(valores['Outros'])}.", "D+C", alertas=alerta_anual))
    v = grupos["programado_periodo"]
    periodo_b = f"no exercício de {periodo.ano}" if periodo.anual else f"no {periodo.ordinal} bimestre"
    alerta_b = () if v[lider] > v[outro] >= v["Outros"] else ("R04",)
    if alerta_b:
        texto = f"Na programação {periodo_b}, os valores por grupo foram: " + juntar(
            f"{g} ({reais(val)})" for g, val in v.sort_values(ascending=False).rename(index={"Outros": "Outros Poderes"}).items()
        ) + "."
    else:
        texto = molde("T3.B", ord_ext=periodo.ordinal, grupo_maior=partes[lider], grupo_menor=partes[outro],
                      v1=reais(v[lider]), v2=reais(v[outro]), v3=reais(v["Outros"]))
        if periodo.anual:
            texto = texto.replace(f"no {periodo.ordinal} bimestre", periodo_b)
    blocos.append(Bloco("T3.B", ancora, texto, "D+C", "T3B", alerta_b))

    areas = detalhes.loc[detalhes["grupo_area_tematica"].isin(nomes)]
    taxas = ranking(areas, "area_tematica", taxa, 5)
    partes_execucao = ranking(areas, "area_tematica", "analise_vertical", 5)
    if taxas.empty:
        blocos.append(revisar("T3.C", ancora, "R07"))
    else:
        texto = molde("T3.C", lista_area_taxa=lista_valores(taxas, percentual))
        if periodo.anual:
            texto = texto.replace("para o período", "para o exercício")
        blocos.append(Bloco("T3.C", ancora, texto, ramo="T3C"))
    if partes_execucao.empty:
        blocos.append(revisar("T3.D", ancora, "R07"))
    else:
        soma = partes_execucao["analise_vertical"].sum()
        texto = molde("T3.D", lista_area_part=lista_valores(partes_execucao, percentual), soma_part=percentual(soma))
        blocos.append(Bloco("T3.D", ancora, texto, ramo="T3D", alertas=("R09",) if soma > 1 + 1e-9 else ()))
    return blocos


def analisar(tabelas, acoes, ano, bimestre):
    periodo = Periodo(ano, bimestre)
    taxa = "execucao_anual" if periodo.anual else "execucao_periodo"
    titulo = f"EXECUÇÃO GLOBAL DE {ano}" if periodo.anual else f"EXECUÇÃO GLOBAL ATÉ O {bimestre}º BIMESTRE DE {ano}"
    blocos = [
        Bloco("TITULO.21", "inicio", f"## 2.1 {titulo}", tipo="P"),
        fixo("A-21-ABRE", "inicio"), fixo("T1.APRESENTA", "antes_T1", ate_o_periodo=periodo.ate_o_periodo),
        _tabela1(tabelas["Tabela 1"], periodo, taxa), fixo("A-21-T2", "antes_T2"),
        _tabela2(tabelas["Tabela 2"], acoes, taxa),
        *_areas(tabelas["Tabela 3"], periodo, taxa), fixo("A-21-T4", "antes_T4"),
    ]
    funcoes = tabelas["Tabela 4"].loc[tabelas["Tabela 4"]["funcao"].ne("Total Geral")]
    maior_parte = ranking(funcoes, "funcao", "analise_vertical", 6)
    maior_taxa = ranking(funcoes, "funcao", taxa, 5)
    if maior_parte.empty or maior_taxa.empty:
        blocos.append(revisar("T4.ANALISE", "depois_T4", "R07"))
    else:
        blocos.append(Bloco("T4.ANALISE", "depois_T4", molde(
            "T4.ANALISE", ao_periodo="ao exercício" if periodo.anual else f"ao {periodo.ordinal} bimestre",
            no_periodo_func=f"no exercício de {ano}" if periodo.anual else "no período",
            lista_funcao_part=lista_valores(maior_parte, percentual), lista_funcao_taxa=lista_valores(maior_taxa, percentual),
        ), ramo="T4"))
    return blocos
