"""Lê as ações e identifica os quatro agrupamentos da Execução Global."""

import numpy as np

from src.config import GRUPO_POR_AREA
from src.preparar import codigo_area_sigplan, codigo_texto
from src.preparar_acoes import normalizar_codigo_sigplan


VALORES = ["programado_anual", "programado_periodo", "realizado"]


def preparar_acoes_global(acoes):
    """Seleciona e classifica os campos usados pelas Tabelas 1 a 4."""
    colunas = ["codigo_uo", "codigo_acao", "codigo_tipo_acao", "iag",
               "codigo_area_tematica", "area_tematica", "codigo_funcao", "funcao", *VALORES]
    dados = acoes[colunas].copy()
    dados["codigo_funcao"] = normalizar_codigo_sigplan(dados["codigo_funcao"])
    if not np.isfinite(dados[VALORES].to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Há valores financeiros ausentes ou inválidos nas ações.")

    # A Tabela 1 separa investimento das empresas pelos tipos 3, 6 e 8.
    # As quatro tabelas usam todas as ações do período e os mesmos três valores.
    dados["tipo_orcamento"] = "Orçamento Fiscal"
    dados.loc[dados["codigo_tipo_acao"].isin(["3", "6", "8"]), "tipo_orcamento"] = (
        "Orçamento de Investimento das Empresas Controladas pelo Estado"
    )
    dados["tipo_acompanhamento"] = dados["iag"].map({"0": "Demais Projetos e Atividades", "1": "Projetos Estratégicos"})
    # O código padronizado permite agrupar grafias 06 e 06AT06 na mesma área.
    dados["codigo_area_tematica"] = codigo_area_sigplan(codigo_texto(dados["codigo_area_tematica"]))
    dados["grupo_area_tematica"] = dados["codigo_area_tematica"].map(GRUPO_POR_AREA).replace("Outros Poderes", "Outros")
    dados["area_tematica"] = codigo_texto(dados["area_tematica"])
    outros = dados["codigo_area_tematica"].eq("15") & dados["area_tematica"].isna()
    dados.loc[outros, "area_tematica"] = "Outros Poderes"
    dados["funcao"] = codigo_texto(dados["funcao"])
    classificacoes = ["codigo_tipo_acao", "tipo_acompanhamento", "codigo_area_tematica",
                      "grupo_area_tematica", "area_tematica", "codigo_funcao", "funcao"]
    if dados[classificacoes].isna().any().any():
        raise ValueError("Há ação sem classificação para a Execução Global.")
    for codigo, nome in [("codigo_area_tematica", "area_tematica"), ("codigo_funcao", "funcao")]:
        if dados[[codigo, nome]].drop_duplicates()[codigo].duplicated().any():
            raise ValueError(f"Há mais de uma denominação para {codigo}.")
    return dados
