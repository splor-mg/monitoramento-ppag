"""Redação da seção 2.3 do RIM a partir das tabelas e indicadores dos mapas."""

from src.exportacao.estilo import percentual, reais
from src.regionalizacao.preparar_regionalizacao import CODIGO, NOME
from src.texto_rim.comum import Bloco, Periodo, fixo, lista_valores, molde, ranking, revisar


PREFIXO = "Região Intermediária de "


def _detalhes(tabela):
    dados = tabela.loc[tabela[CODIGO].notna()].copy()
    dados[NOME] = dados[NOME].str.removeprefix(PREFIXO)
    return dados


def _ler_mapas(dados, programado, executado, mapas, rotulo, rotulo_plural):
    n1, n2 = mapas
    ancora = f"depois_M{n2}"
    identificar = "M23" if n1 == 2 else "M45"
    base = dados.dropna(subset=[programado, executado, NOME])
    if base.empty:
        return [revisar(f"{identificar}.LEITURA", ancora, "R02")]
    nome_prog = base.loc[base[programado].idxmax(), NOME]
    nome_exec = base.loc[base[executado].idxmax(), NOME]
    max_prog, max_exec = reais(base[programado].max()), reais(base[executado].max())
    if nome_prog == nome_exec:
        maximos = (f"Ressalta-se que a {PREFIXO}{nome_prog} apresentou os maiores valores {rotulo_plural}, "
                   f"tanto no programado, com {max_prog} (Mapa {n1}), "
                   f"quanto no executado, com {max_exec} (Mapa {n2}).")
        ramo = f"{identificar}.MAX.IGUAL"
    else:
        maximos = (f"O maior valor {rotulo} programado foi o da {PREFIXO}{nome_prog} ({max_prog}, Mapa {n1}). "
                   f"O maior executado foi o da {PREFIXO}{nome_exec} ({max_exec}, Mapa {n2}).")
        ramo = f"{identificar}.MAX.DIF"
    min_prog = base.loc[base[programado].idxmin()]
    min_exec = base.loc[base[executado].idxmin()]
    valor_min_prog, valor_min_exec = reais(min_prog[programado]), reais(min_exec[executado])
    if min_prog[NOME] == min_exec[NOME]:
        minimos = (f"Os menores valores, tanto programado ({valor_min_prog}, Mapa {n1}) "
                   f"quanto executado ({valor_min_exec}, Mapa {n2}), foram os da {PREFIXO}{min_prog[NOME]}.")
        ramo_minimo = f"{identificar}.MIN.IGUAL"
    else:
        minimos = (f"Os menores valores foram o programado da {PREFIXO}{min_prog[NOME]} ({valor_min_prog}, Mapa {n1}) "
                   f"e o executado da {PREFIXO}{min_exec[NOME]} ({valor_min_exec}, Mapa {n2}).")
        ramo_minimo = f"{identificar}.MIN.DIF"
    media_prog, media_exec = reais(base[programado].mean()), reais(base[executado].mean())
    return [
        Bloco(f"{identificar}.MEDIAS", ancora,
              f"Assim, no Mapa {n1}, as regiões com coloração mais escura são aquelas cujo valor {rotulo} "
              f"programado foi superior a {media_prog}, a média das regiões. Seguindo a mesma lógica, "
              f"no Mapa {n2}, referente ao valor {rotulo} executado, as regiões mais escuras são aquelas "
              f"com valores superiores à média de {media_exec}."),
        Bloco(f"{identificar}.MIN", ancora,
              "As regiões de coloração mais clara apresentam valores entre o mínimo e a média. " + minimos,
              "D+C", ramo_minimo),
        Bloco(f"{identificar}.MAX", ancora, maximos, "D+C", ramo),
    ]


def analisar(tabelas, ano, bimestre):
    periodo = Periodo(ano, bimestre)
    global_reg = _detalhes(tabelas["Tabela 7"])
    per_capita = _detalhes(tabelas["Tabela 8"])
    blocos = [fixo("A-23", "antes_M1"), fixo("A-23-T7", "antes_T7")]
    participacoes = ranking(global_reg, NOME, "analise_vertical", 3)
    taxas = ranking(global_reg, NOME, "execucao", 4)
    if participacoes.empty:
        blocos.append(revisar("T7.PART", "depois_T7", "R07"))
    else:
        soma = participacoes["analise_vertical"].sum()
        blocos.append(Bloco("T7.PART", "depois_T7",
            f"Conforme a tabela acima, as regiões com maior participação na execução "
            f"{periodo.no_periodo} foram: {lista_valores(participacoes, percentual, prefixo=PREFIXO)}, "
            f"totalizando {percentual(soma)} do valor executado.",
            alertas=("R09",) if soma > 1 + 1e-9 else ()))
    if taxas.empty:
        blocos.append(revisar("T7.TAXA", "depois_T7", "R07"))
    else:
        blocos.append(Bloco("T7.TAXA", "depois_T7",
            "Em relação aos valores programados, as maiores taxas de execução foram: "
            + lista_valores(taxas, percentual, prefixo=PREFIXO) + "."))
    exec_fin = "a execução financeira anual" if periodo.anual else f"a execução financeira do {bimestre}º bimestre"
    blocos.append(Bloco("M23.APRESENTA", "antes_M2", molde("M23.APRESENTA", ano=ano, exec_financeira=exec_fin), "P"))
    blocos.extend(_ler_mapas(global_reg, "programado", "executado", (2, 3), "global", "globais"))
    blocos.append(Bloco("T8.APRESENTA", "antes_T8", molde("T8.APRESENTA", no_periodo_t8=periodo.no_periodo), "P"))
    maiores = ranking(per_capita, NOME, "executado_per_capita", 3)
    if maiores.empty:
        blocos.append(revisar("T8.LEITURA", "depois_T8", "R07"))
    else:
        blocos.append(Bloco("T8.LEITURA", "depois_T8",
            f"Verifica-se que, {periodo.janela}, as regiões que apresentaram maior gasto per capita foram: "
            + lista_valores(maiores, reais, prefixo=PREFIXO) + ".", ramo="T8"))
    blocos.append(Bloco("M45.APRESENTA", "antes_M4",
                       "Analogamente, o gasto global programado e executado per capita pode ser visualizado nos mapas abaixo.", "F"))
    blocos.extend(_ler_mapas(per_capita, "programado_per_capita", "executado_per_capita", (4, 5), "per capita", "per capita"))
    return blocos
