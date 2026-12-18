"""Preparação dos localizadores do SIGPlan e da população municipal do IBGE."""

from dataclasses import dataclass

import pandas as pd

from src.config import GRUPO_POR_AREA, PASTA_DADOS
from src.preparar import (
    COLUNAS_PERIODO,
    carregar_excel,
    carregar_txt,
    codigo_area_sigplan,
    codigo_texto,
    numero_decimal,
    validar_periodo_monitoramento,
)
from src.preparar_acoes import CAMPOS_CHAVE_ACAO


# Colunas do SIGPlan usadas na preparação dos localizadores.
COLUNAS_SIGPLAN = {
    "Código do Programa": "codigo_programa",
    "Nome do Programa": "programa",
    "Código da Área Temática": "codigo_area",
    "Área Temática": "area_tematica",
    "Código do Município IBGE": "codigo_ibge",
    "Código da Região Geográfica Intermediária": "codigo_regiao_intermediaria",
}
EXCLUSAO_LOGICA_ACAO = "Exclusão Lógica da Ação"
CAMPO_CODIGO_REGIAO = "Código da Região Geográfica Intermediária"
CAMPO_NOME_REGIAO = "Região Geográfica Intermediária"
ARQUIVO_MONITORAMENTO = "localizadores_monitoramento.txt"


@dataclass(frozen=True)
class BasesTerritoriais:
    """Bases de um período. Cada demonstrativo deve preparar suas próprias visões."""

    planejamento: pd.DataFrame
    monitoramento: pd.DataFrame
    populacao: pd.DataFrame
    nomes_regioes: pd.DataFrame | None


def colunas_despesa_desempenho(ano):
    """Identifica as parcelas do realizado usadas pelo Desempenho."""
    return [f"Despesa Realizada Investimento {ano}", f"Despesa Realizada Outros {ano}"]


def carregar_localizadores_monitoramento(ano, bimestre, *, incluir_territoriais=True, incluir_desempenho=False):
    """Lê uma vez os campos solicitados e confere o período da fonte."""
    if bimestre not in range(1, 7):
        raise ValueError("O bimestre deve estar entre 1 e 6.")
    caminho = PASTA_DADOS / "raw" / "monitoramento" / f"{bimestre}bim" / ARQUIVO_MONITORAMENTO
    colunas = list(COLUNAS_PERIODO)
    if incluir_territoriais:
        colunas.extend([*COLUNAS_SIGPLAN, f"Despesa Realizada Total {ano}"])
    if incluir_desempenho:
        colunas.extend([*CAMPOS_CHAVE_ACAO, *colunas_despesa_desempenho(ano)])
    dados = carregar_txt(caminho, usecols=colunas, dtype="string")
    validar_periodo_monitoramento(dados, caminho, ano, bimestre)
    return dados


def _preparar_localizadores(dados, nome_arquivo, coluna_origem, coluna_valor, *, planejamento=False):
    if planejamento:
        # Remove da base de planejamento os localizadores de ações excluídas
        # antes do rateio do programado.
        excluida = dados[EXCLUSAO_LOGICA_ACAO].str.strip().str.casefold().eq("true")
        dados = dados.loc[~excluida.fillna(False)]

    # Mantém os campos de cálculo, com códigos como texto e valores numéricos.
    colunas = {**COLUNAS_SIGPLAN, coluna_origem: coluna_valor}
    dados = dados[list(colunas)].rename(columns=colunas)
    for campo in COLUNAS_SIGPLAN.values():
        dados[campo] = codigo_texto(dados[campo])
    dados[coluna_valor] = numero_decimal(dados[coluna_valor])

    # Planejamento usa códigos como 06AT06 e monitoramento usa 06. Normaliza
    # para 06 e usa o código para atribuir o grupo da Área Temática.
    dados["codigo_area"] = codigo_area_sigplan(dados["codigo_area"])
    dados["grupo_area_tematica"] = dados["codigo_area"].map(GRUPO_POR_AREA)

    # Códigos 3199901–3199913 representam regiões intermediárias. O código
    # 3199999 representa o estado. Confere se o sufixo dos códigos regionais
    # coincide com a Região Geográfica Intermediária informada. Os demais
    # códigos seguem como municipais para conferência com a base populacional.
    ibge = dados["codigo_ibge"]
    regional = ibge.str.fullmatch(r"31999(?:0[1-9]|1[0-3])", na=False)
    estadual = ibge.eq("3199999").fillna(False)
    regiao_esperada = ibge.loc[regional].str[-2:].str.lstrip("0")
    regiao_informada = dados.loc[regional, "codigo_regiao_intermediaria"].str.lstrip("0")
    if not regiao_informada.eq(regiao_esperada).fillna(False).all():
        raise ValueError(f"{nome_arquivo} contém localizador regional com código de região divergente.")
    dados["codigo_regiao_intermediaria"] = dados["codigo_regiao_intermediaria"].str.lstrip("0")
    dados["tipo_localizador"] = "municipal"
    dados.loc[regional, "tipo_localizador"] = "regional"
    dados.loc[estadual, "tipo_localizador"] = "estadual"
    return dados


def carregar_populacao(ano_populacao, planejamento, monitoramento):
    """Associa a população dos municípios de MG à região registrada no SIGPlan."""
    caminho = PASTA_DADOS / "raw" / "externas" / f"estimativa_dou_{ano_populacao}.xls"
    # A referência é a estimativa municipal do IBGE fornecida para o projeto,
    # correspondente à aba pop_2025_ibge da planilha manual. O código IBGE
    # combina o código da UF com os cinco dígitos municipais.
    colunas = ["UF", "COD. UF", "COD. MUNIC", "NOME DO MUNICÍPIO", "POPULAÇÃO ESTIMADA"]
    dados = carregar_excel(caminho, sheet_name="Municípios", header=1, usecols=colunas, dtype="string")
    mg = dados.loc[dados["UF"].eq("MG")].copy()
    populacao = pd.DataFrame({
        "codigo_ibge": mg["COD. UF"].str.strip() + mg["COD. MUNIC"].str.strip().str.zfill(5),
        "municipio": mg["NOME DO MUNICÍPIO"].str.strip(),
        "populacao": numero_decimal(mg["POPULAÇÃO ESTIMADA"]),
    })

    # Os registros municipais dos dois arquivos já contêm a região. Remove
    # repetições e valida que cada município tem uma única região intermediária.
    # Mantém todos os municípios do IBGE para formar a referência populacional.
    chaves = ["codigo_ibge", "codigo_regiao_intermediaria"]
    vinculos = pd.concat([
        planejamento.loc[planejamento["tipo_localizador"].eq("municipal"), chaves],
        monitoramento.loc[monitoramento["tipo_localizador"].eq("municipal"), chaves],
    ]).drop_duplicates()
    return populacao.merge(vinculos, on="codigo_ibge", how="left", validate="one_to_one")


def carregar_bases_territoriais(
    ano, bimestre, ano_populacao, *, incluir_nomes_regioes=False, localizadores_monitoramento=None,
):
    """Prepara as bases territoriais e aceita localizadores já validados no período."""
    if bimestre not in range(1, 7):
        raise ValueError("O bimestre deve estar entre 1 e 6.")
    raw = PASTA_DADOS / "raw"
    caminho = raw / "planejamento" / "localizadores_todos_planejamento.txt"
    coluna_programado = f"Previsão Orçamentária {ano}"
    extras = (CAMPO_NOME_REGIAO,) if incluir_nomes_regioes else ()
    colunas = [*COLUNAS_SIGPLAN, coluna_programado, EXCLUSAO_LOGICA_ACAO, *extras]
    dados = carregar_txt(caminho, usecols=colunas, dtype="string")
    nomes = None
    if incluir_nomes_regioes:
        # Os nomes vêm do planejamento completo, antes da exclusão lógica.
        nomes = dados[[CAMPO_CODIGO_REGIAO, CAMPO_NOME_REGIAO]].drop_duplicates()
        nomes = nomes.set_axis(["codigo_regiao_intermediaria", "regiao_intermediaria"], axis=1)
    planejamento = _preparar_localizadores(
        dados, caminho.name, coluna_programado, "previsao_orcamentaria", planejamento=True,
    )
    del dados
    if localizadores_monitoramento is None:
        localizadores_monitoramento = carregar_localizadores_monitoramento(ano, bimestre)
    monitoramento = _preparar_localizadores(
        localizadores_monitoramento, ARQUIVO_MONITORAMENTO, f"Despesa Realizada Total {ano}", "despesa_realizada_total",
    )
    populacao = carregar_populacao(ano_populacao, planejamento, monitoramento)
    return BasesTerritoriais(planejamento, monitoramento, populacao, nomes)
