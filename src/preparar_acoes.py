"""Leitura e normalização comuns às ações do monitoramento do SIGPlan."""

import numpy as np

from src.config import MESES_BIMESTRAIS, PASTA_DADOS
from src.preparar import (
    COLUNAS_PERIODO, carregar_txt, codigo_texto, numero_decimal, validar_periodo_monitoramento,
)


CAMPOS_CHAVE_ACAO = {
    "Código da Unidade Orçamentária Responsável pela Ação": "codigo_uo",
    "Código da Ação": "codigo_acao",
}


def normalizar_codigo_sigplan(serie):
    """Retira os zeros de preenchimento de códigos de ação e classificações."""
    return codigo_texto(serie).str.replace(r"^0+(?=\d)", "", regex=True)


def carregar_acoes_monitoramento(
    ano, bimestre, *, incluir_global=False, incluir_desempenho=False, incluir_realizado=False,
):
    """Lê a união dos campos solicitados e normaliza chaves, classificadores e LOA."""
    if bimestre not in range(1, 7):
        raise ValueError("O bimestre deve estar entre 1 e 6.")
    mes_final = MESES_BIMESTRAIS[bimestre - 1]
    caminho = PASTA_DADOS / "raw" / "monitoramento" / f"{bimestre}bim" / "acoes_monitoramento.txt"
    campos = {**CAMPOS_CHAVE_ACAO, f"Previsão Orçamentária {ano} (LOA)": "programado_anual"}
    codigos = list(CAMPOS_CHAVE_ACAO.values())
    if incluir_global or incluir_desempenho:
        campos.update({
            "Código do Tipo de Ação": "codigo_tipo_acao",
            "Código do Identificador de Ação Governamental (IAG)": "iag",
        })
        codigos.extend(["codigo_tipo_acao", "iag"])
    if incluir_global:
        campos.update({
            "Código da Área Temática": "codigo_area_tematica",
            "Área Temática": "area_tematica",
            "Código da Função": "codigo_funcao",
            "Função": "funcao",
            f"Orç. Programado Inicial de Jan a {mes_final}": "programado_periodo",
        })
    if incluir_global or incluir_realizado:
        campos[f"Despesa Realizada {ano}"] = "realizado"
    if incluir_desempenho:
        campos.update({
            "Título da Ação": "acao",
            f"Fis Programado Inicial de Jan  a {mes_final}": "meta_fisica_periodo",
            f"Realização Física {ano}": "realizado_fisico",
            "Total Prog. Inicial Outras Desp.": "programado_orcamentario_periodo",
        })

    dados = carregar_txt(caminho, usecols=[*campos, *COLUNAS_PERIODO], dtype="string")
    validar_periodo_monitoramento(dados, caminho, ano, bimestre)
    dados = dados[list(campos)].rename(columns=campos)
    chaves = list(CAMPOS_CHAVE_ACAO.values())
    for coluna in codigos:
        dados[coluna] = normalizar_codigo_sigplan(dados[coluna])
    if dados[chaves].isna().any().any() or dados.duplicated(chaves).any():
        raise ValueError("Há UO/ação ausente ou repetida na base de ações.")
    for coluna in ("programado_anual", "programado_periodo", "realizado"):
        if coluna in dados:
            dados[coluna] = numero_decimal(dados[coluna])
    return dados


def totais_acoes_monitoramento(acoes):
    """Calcula os totais de LOA e realizado usados na conciliação territorial."""
    valores = acoes[["programado_anual", "realizado"]]
    if not np.isfinite(valores.to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Há valores financeiros ausentes ou inválidos nas ações.")
    return valores.sum().to_numpy(dtype=float)
