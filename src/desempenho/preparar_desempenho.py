"""Prepara as ações do SIGPlan para as Tabelas 5 e 6 do RIM."""

import numpy as np
import pandas as pd

from src.preparar import numero_decimal
from src.preparar_acoes import CAMPOS_CHAVE_ACAO, normalizar_codigo_sigplan
from src.preparar_territorio import carregar_localizadores_monitoramento, colunas_despesa_desempenho


CHAVES = list(CAMPOS_CHAVE_ACAO.values())
INTERVALOS = ["Sem meta estabelecida", "Sem execução", "Crítico", "Satisfatório", "Subestimado"]
GRUPOS_IAG = {"0": "demais", "1": "estrategicos"}


def classificar_desempenho(programado, realizado):
    """Devolve a taxa como fração e o intervalo, antes do arredondamento."""
    # Programação zero recebe Sem meta estabelecida, inclusive quando existe
    # realização. A divisão fica ausente nesses registros.
    taxa = realizado.div(programado.where(programado.ne(0)))
    intervalo = pd.Series(pd.NA, index=programado.index, dtype="string")
    intervalo.loc[programado.eq(0)] = INTERVALOS[0]
    intervalo.loc[taxa.eq(0)] = INTERVALOS[1]
    intervalo.loc[taxa.gt(0) & taxa.lt(0.7)] = INTERVALOS[2]
    intervalo.loc[taxa.ge(0.7) & taxa.le(1.3)] = INTERVALOS[3]
    intervalo.loc[taxa.gt(1.3)] = INTERVALOS[4]
    return taxa, intervalo


def preparar_acoes_desempenho(acoes, ano, bimestre, *, localizadores=None):
    """Classifica ações e apropria Investimento e Outros de localizadores do período."""
    numericas = ["meta_fisica_periodo", "realizado_fisico", "programado_orcamentario_periodo"]
    colunas = [*CHAVES, "acao", "codigo_tipo_acao", "iag", "programado_anual", *numericas]
    acoes = acoes[colunas].rename(columns={"programado_anual": "previsao_orcamentaria_loa"})
    if not acoes["iag"].isin(GRUPOS_IAG).all() or acoes["codigo_tipo_acao"].isna().any():
        raise ValueError("Há IAG desconhecido ou Tipo de Ação ausente.")
    for coluna in numericas:
        acoes[coluna] = numero_decimal(acoes[coluna])
    if not np.isfinite(acoes["previsao_orcamentaria_loa"].to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Há previsão orçamentária da LOA ausente ou inválida.")

    # Cada localizador contribui com Investimento + Outros. A parcela de
    # Pessoal e Auxílios fica fora desta soma, como na planilha de desempenho.
    valores = colunas_despesa_desempenho(ano)
    if localizadores is None:
        localizadores = carregar_localizadores_monitoramento(
            ano, bimestre, incluir_territoriais=False, incluir_desempenho=True,
        )
    localizadores = localizadores[[*CAMPOS_CHAVE_ACAO, *valores]].rename(columns=CAMPOS_CHAVE_ACAO)
    for coluna in CHAVES:
        localizadores[coluna] = normalizar_codigo_sigplan(localizadores[coluna])
    for coluna in valores:
        localizadores[coluna] = numero_decimal(localizadores[coluna])
    if localizadores[CHAVES + valores].isna().any().any():
        raise ValueError("Há chave ou parcela de despesa ausente nos localizadores.")
    localizadores["realizado_orcamentario"] = localizadores[valores].sum(axis=1)
    despesas = localizadores.groupby(CHAVES, as_index=False)["realizado_orcamentario"].sum()
    # Agrega antes de juntar para evitar multiplicar as ações e suas despesas.
    vinculos = despesas.merge(acoes[CHAVES], on=CHAVES, how="left", indicator=True, validate="one_to_one")
    if vinculos["_merge"].ne("both").any():
        raise ValueError("Há localizadores sem correspondência na base de ações.")
    acoes = acoes.merge(despesas, on=CHAVES, how="left", validate="one_to_one")
    acoes["realizado_orcamentario"] = acoes["realizado_orcamentario"].fillna(0)

    # A validade depende somente da LOA e do Tipo de Ação. As metas físicas
    # serão usadas na classificação, preservando as ações válidas sem meta.
    acoes["valida_orcamentaria"] = acoes["previsao_orcamentaria_loa"].ne(0)
    acoes["valida_fisica"] = acoes["valida_orcamentaria"] | acoes["codigo_tipo_acao"].eq("5")
    for dimensao, programado, realizado in [
        ("fisico", "meta_fisica_periodo", "realizado_fisico"),
        ("orcamentario", "programado_orcamentario_periodo", "realizado_orcamentario"),
    ]:
        validade = "valida_fisica" if dimensao == "fisico" else "valida_orcamentaria"
        usados = acoes.loc[acoes[validade], [programado, realizado]]
        if not np.isfinite(usados.to_numpy(dtype=float, na_value=np.nan)).all():
            raise ValueError(f"Há valores ausentes ou inválidos nas ações válidas do {dimensao}.")
        taxa, intervalo = classificar_desempenho(acoes[programado], acoes[realizado])
        if intervalo.loc[acoes[validade]].isna().any():
            raise ValueError(f"Há taxa fora das faixas documentadas no {dimensao}. Conferir valores negativos.")
        acoes[f"taxa_{dimensao}"] = taxa
        acoes[f"intervalo_{dimensao}"] = intervalo
    return acoes
