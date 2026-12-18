"""Redação da seção 2.4 do RIM a partir dos resultados do IMRS."""

from src.config import GRUPOS
from src.exportacao.estilo import percentual, reais
from src.texto_rim.comum import (
    MESES, Bloco, Periodo, fixo, lista_valores, molde, ranking, revisar,
)


def agregar_areas(areas):
    subtotais = areas.groupby("grupo_area_tematica")[["programado", "realizado"]].sum().reindex(GRUPOS, fill_value=0)
    return subtotais, subtotais.sum()


def _programado(areas, grupos, total):
    ancora = "depois_T10"
    if not total:
        return revisar("T10.A", ancora, "R02")
    grupos = grupos.sort_values(ascending=False, kind="stable")
    lider = grupos.index[0]
    maior = "A maioria" if grupos[lider] / total > 0.5 else "A maior parte"
    alertas = []
    if maior == "A maior parte":
        alertas.append("R05")
    if grupos[GRUPOS[2]] > min(grupos[GRUPOS[0]], grupos[GRUPOS[1]]):
        alertas.append("R04")
    itens = ranking(areas, "area_tematica", "programado", 4)
    ordem = iter(range(len(itens)))

    def formatar(valor):
        sufixo = " do valor total programado" if next(ordem) < 2 else ""
        return f"{reais(valor)} ou {percentual(valor / total)}{sufixo}"

    lista = lista_valores(itens, formatar)
    ramo = ("T10A.FIN", "T10A.APO", "T10A.OUTROS")[GRUPOS.index(lider)]
    if lider in GRUPOS[:2] and lista:
        modelo = "T10.A.FIN" if lider == GRUPOS[0] else "T10.A.APO"
        texto = molde(
            modelo, pct_final=percentual(grupos[GRUPOS[0]] / total), valor_final=reais(grupos[GRUPOS[0]]),
            pct_apoio=percentual(grupos[GRUPOS[1]] / total), valor_apoio=reais(grupos[GRUPOS[1]]),
            pct_outros=percentual(grupos[GRUPOS[2]] / total), valor_outros=reais(grupos[GRUPOS[2]]),
            lista_area_prog=lista,
        ).replace("A maioria", maior, 1)
    else:
        texto = "A programação dos 50 municípios foi distribuída entre " + lista_valores(grupos.reset_index(), reais) + "."
        if lista:
            texto += " As áreas com maior programação foram: " + lista + "."
        else:
            alertas.append("R07")
    return Bloco("T10.A", ancora, texto, "D+C", ramo, tuple(alertas))


def _realizado(areas, grupos, total, periodo):
    ancora = "depois_T10"
    if not total:
        return revisar("T10.B", ancora, "R02")
    lider = grupos.idxmax()
    grupo = areas.loc[areas["grupo_area_tematica"].eq(lider)]
    destaque = ranking(grupo, "area_tematica", "participacao_grupo", 1)
    taxas = ranking(grupo.loc[grupo["programado"].gt(0)], "area_tematica", "execucao", 1)
    if destaque.empty:
        return revisar("T10.B", ancora, "R07")
    area_lider, parte = destaque.iloc[0]
    fecho = ""
    ramo = "T10B.SEM_TAXA"
    alertas = ["R04"] if grupos[GRUPOS[2]] > min(grupos[GRUPOS[0]], grupos[GRUPOS[1]]) else []
    if taxas.empty:
        alertas.append("R07")
    else:
        area, taxa = taxas.iloc[0]
        if area == area_lider:
            ramo = "T10B.IGUAL"
            fecho = (f"O padrão se mantém quando se observa o valor executado frente ao valor planejado por área, "
                     f"constatando-se que a área de {area} obteve o maior percentual, tendo em vista que foram "
                     f"executados {percentual(taxa)} em relação aos recursos planejados.")
        else:
            ramo = "T10B.DIF"
            pct_global = grupo.loc[grupo["area_tematica"].eq(area), "participacao_global"].iloc[0]
            ate_mes = "no exercício" if periodo.anual else f"até {MESES[periodo.bimestre - 1]}"
            fecho = (
                f"Quando se observa o valor executado frente ao valor planejado por área, constata-se que "
                f"a área de {area} obteve o maior percentual, tendo em vista que foram executados "
                f"{percentual(taxa)} em relação aos recursos planejados. Apesar da variação, essa área temática "
                f"concentrou {percentual(pct_global)} da execução total {ate_mes}."
            )
    if lider in GRUPOS[:2]:
        totais_grupo = (
            {"pct_final_real": percentual(grupos[lider] / total), "valor_final_real": reais(grupos[lider])}
            if lider == GRUPOS[0] else
            {"pct_apoio_real": percentual(grupos[lider] / total), "valor_apoio_real": reais(grupos[lider])}
        )
        texto = molde("T10.B" if lider == GRUPOS[0] else "T10.B.APO",
                      exec_periodo=f"em {periodo.ano}" if periodo.anual else "do período",
                      total_periodo="no exercício" if periodo.anual else "no período",
                      area_lider_part=area_lider, pct_area_lider=percentual(parte), fecho_t10=fecho, **totais_grupo)
    else:
        texto = (
            f"Na execução {periodo.no_periodo}, {lider} registrou {reais(grupos[lider])}, "
            f"ou {percentual(grupos[lider] / total)} do total realizado. "
            f"Nesse grupo, {area_lider} respondeu por {percentual(parte)} do realizado. {fecho}"
        )
    return Bloco("T10.B", ancora, texto.strip(), "D+C", ramo, tuple(alertas))


def _mapas(municipios, bases, periodo):
    ancora = "depois_M7"
    if municipios.empty or bases["referencia"].empty:
        return [revisar("MAPAS", ancora, "R02")]
    denominador = len(bases["referencia"])
    media_prog = bases["planejado"]["valor"].sum() / denominador
    media_exec = bases["monitorado"]["valor"].sum() / denominador
    acima_prog = ranking(municipios.loc[municipios["programado"].gt(media_prog)], "municipio", "programado", len(municipios))
    abaixo_prog = municipios.loc[municipios["programado"].le(media_prog)].nlargest(1, "programado")
    proximo = municipios.loc[municipios["programado"].sub(media_prog).abs().idxmin()]
    if acima_prog.empty:
        mapa6 = molde("M6.LEITURA", ano=periodo.ano, media_mun_prog=reais(media_prog),
                      m1=proximo["municipio"], v1=reais(proximo["programado"]))
        ramo6 = "M6.ABAIXO"
    else:
        verbo = "ultrapassou" if len(acima_prog) == 1 else "ultrapassaram"
        mapa6 = (
            f"No Mapa 6, a média estadual do valor programado para {periodo.ano} foi de {reais(media_prog)}. "
            f"{lista_valores(acima_prog, reais)} {verbo} essa média."
        )
        if not abaixo_prog.empty:
            linha = abaixo_prog.iloc[0]
            mapa6 += f" Entre os valores que não superaram a média, o mais próximo foi o de {linha['municipio']} ({reais(linha['programado'])})."
        ramo6 = "M6.ACIMA"
    alertas = ("R11",) if media_prog > 0 and proximo["programado"] < media_prog * 0.8 else ()

    acima = ranking(municipios.loc[municipios["realizado"].gt(media_exec)], "municipio", "realizado", len(municipios))
    abaixo = ranking(municipios.loc[municipios["realizado"].lt(media_exec)], "municipio", "realizado", 2)
    if acima.empty:
        ramo7 = "M7.ACIMA0"
        trecho_acima = "Destaca-se que, entre os municípios classificados nas cinquenta últimas posições do IMRS, nenhum município ultrapassou esse valor."
    else:
        ramo7 = "M7.ACIMA1" if len(acima) == 1 else "M7.ACIMAN"
        sujeito = "apenas " if len(acima) == 1 else ""
        verbo = "ultrapassou" if len(acima) == 1 else "ultrapassaram"
        trecho_acima = f"Entre os municípios classificados nas cinquenta últimas posições do IMRS, {sujeito}{lista_valores(acima, reais)} {verbo} esse valor."
    proximos = ""
    if not abaixo.empty:
        verbo = "foi o que mais se aproximou" if len(abaixo) == 1 else "foram os que mais se aproximaram"
        proximos = f"Entre os municípios que permaneceram abaixo da média, {lista_valores(abaixo, reais)} {verbo} desse patamar."
    ate = f"em {periodo.ano}" if periodo.anual else f"acumulado até o {periodo.bimestre}º bimestre de {periodo.ano}"
    mapa7 = molde("M7.LEITURA", ate_o_periodo_mapa=ate, media_mun_exec=reais(media_exec),
                  acima=trecho_acima, proximos=proximos).rstrip()
    return [
        Bloco("MAPA6.LEITURA", ancora, mapa6, "D+C", ramo6, alertas),
        Bloco("MAPA7.LEITURA", ancora, mapa7, "D+C", ramo7),
    ]


def analisar(tabelas, bases, ano, bimestre, *, incluir_mapas=False, agregados=None):
    """Devolve os blocos na ordem em que entram na seção do IMRS."""
    periodo = Periodo(ano, bimestre)
    areas = tabelas["Tabela 10"]
    grupos, totais = agregar_areas(areas) if agregados is None else agregados
    blocos = [
        fixo("A-24", "inicio"), fixo("A-24-T9NOTA", "depois_T9"),
        fixo("A-24-T10", "antes_T10"),
        _programado(areas, grupos["programado"], totais["programado"]),
        _realizado(areas, grupos["realizado"], totais["realizado"], periodo),
        fixo("A-24-T11", "antes_T11"),
    ]
    if incluir_mapas:
        blocos.append(fixo("A-24-MAPAS", "depois_T11"))
        blocos.extend(_mapas(tabelas["Tabela 11"], bases, periodo))
    return blocos
