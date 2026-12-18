"""Leitura do QDD, do BO e do cadastro de setores para a Tabela 12."""

import csv

import numpy as np
import pandas as pd

from src.exportacao.execucao import registrar_fonte
from src.preparar import (
    COLUNAS_PERIODO, carregar_excel, carregar_txt, codigo_texto, numero_decimal,
    validar_periodo_monitoramento,
)
from src.preparar_acoes import CAMPOS_CHAVE_ACAO, normalizar_codigo_sigplan


CHAVES = list(CAMPOS_CHAVE_ACAO.values())
CODIGOS_DESPESA = ("grupo_despesa", "elemento_despesa", "ipu")
COLUNAS_QDD = {
    "ANO": "ano", "COD_UO": "codigo_uo", "AÇÃO": "codigo_acao",
    "GRUPO_DESPESA": "grupo_despesa", "ELEMENTO_DESPESA": "elemento_despesa",
    "IPU": "ipu", "VALOR FINAL (R$)": "valor",
}
COLUNAS_BO = {
    "Ano de Exercício": "ano", "Mês - Numérico": "mes",
    "Unidade Orçamentária - Código": "codigo_uo", "Projeto_Atividade - Código": "codigo_acao",
    "Grupo Despesa - Código": "grupo_despesa", "Elemento Despesa - Código": "elemento_despesa",
    "Procedência - Código": "ipu", "Valor Despesa Realizada": "valor",
}
COLUNA_SETOR = "Setor de Governo"


def _ler_bo(caminho):
    registrar_fonte(caminho)
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with caminho.open(encoding=encoding, newline="") as arquivo:
                linhas = csv.reader(arquivo, delimiter=";")
                for linha in linhas:
                    if linha and linha[0].strip() == "Ano de Exercício":
                        cabecalho = linhas.line_num - 1
                        break
                else:
                    raise ValueError(f"Cabeçalho do BO não encontrado em {caminho.name}.")
            return pd.read_csv(
                caminho, sep=";", skiprows=cabecalho, encoding=encoding,
                usecols=list(COLUNAS_BO), dtype="string",
            ).rename(columns=COLUNAS_BO)
        except UnicodeDecodeError:
            if encoding == "cp1252":
                raise


def _selecionar_despesas(dados, ano, bimestre, caminho):
    periodo = pd.to_numeric(dados["ano"], errors="raise").eq(ano)
    dados = dados.loc[periodo].copy()
    if dados.empty:
        raise ValueError(f"{caminho.name} não contém registros do exercício {ano}.")
    if "mes" in dados:
        meses = pd.to_numeric(dados["mes"], errors="raise")
        if not meses.isin(range(1, 13)).all():
            raise ValueError(f"{caminho.name} contém mês ausente ou inválido no exercício {ano}.")
        faltantes = sorted(set(range(1, 2 * bimestre + 1)) - set(meses))
        if faltantes:
            raise ValueError(f"{caminho.name} não cobre os meses {faltantes} do bimestre solicitado.")
        dados = dados.loc[meses.le(2 * bimestre)].copy()

    for coluna in [*CHAVES, *CODIGOS_DESPESA]:
        dados[coluna] = normalizar_codigo_sigplan(dados[coluna])
        if not dados[coluna].str.fullmatch(r"\d+", na=False).all():
            raise ValueError(f"{caminho.name} contém código ausente ou inválido em {coluna}.")

    elegivel = (
        (dados["grupo_despesa"].eq("1") & dados["ipu"].ne("9"))
        | dados["elemento_despesa"].eq("34")
        | dados["ipu"].eq("7")
    )
    dados = dados.loc[elegivel].copy()
    centavos = numero_decimal(dados.pop("valor")).to_numpy(dtype=float, na_value=np.nan) * 100
    inteiros = np.rint(centavos)
    if not np.isfinite(centavos).all() or not np.allclose(centavos, inteiros, rtol=0, atol=0.0001):
        raise ValueError(f"{caminho.name} contém valor elegível ausente ou inválido em centavos.")
    dados["centavos"] = pd.array(inteiros, dtype="Int64")
    return dados


def _carregar_setores(caminho, ano, bimestre):
    campos = {**CAMPOS_CHAVE_ACAO, COLUNA_SETOR: "setor_governo"}
    dados = carregar_txt(caminho, usecols=[*campos, *COLUNAS_PERIODO], dtype="string")
    validar_periodo_monitoramento(dados, caminho, ano, bimestre)
    setores = dados[list(campos)].rename(columns=campos)
    for coluna in CHAVES:
        setores[coluna] = normalizar_codigo_sigplan(setores[coluna])
        if not setores[coluna].str.fullmatch(r"\d+", na=False).all():
            raise ValueError(f"{caminho.name} contém chave de ação ausente ou inválida.")
    setores["setor_governo"] = codigo_texto(setores["setor_governo"])
    setores = setores.drop_duplicates()
    if setores.duplicated(CHAVES).any():
        raise ValueError(f"{caminho.name} contém mais de um setor para a mesma UO e ação.")
    return setores


def _vincular_setores(despesas, setores, caminho):
    vinculadas = despesas.merge(setores, on=CHAVES, how="left", validate="many_to_one")
    sem_setor = vinculadas.loc[vinculadas["setor_governo"].isna(), CHAVES].drop_duplicates()
    if not sem_setor.empty:
        exemplos = ", ".join(f"{uo}/{acao}" for uo, acao in sem_setor.head().itertuples(index=False, name=None))
        raise ValueError(f"{caminho.name} contém {len(sem_setor)} chaves UO/ação elegíveis sem setor. Exemplos: {exemplos}.")
    return vinculadas


def preparar_pessoal(ano, bimestre, *, qdd, bo, acoes):
    """Filtra as despesas das duas fontes e associa cada linha a um setor."""
    if bimestre not in range(1, 7):
        raise ValueError("O bimestre deve estar entre 1 e 6.")
    setores = _carregar_setores(acoes, ano, bimestre)
    planejamento = carregar_excel(
        qdd, sheet_name="BASE_QDD_FISCAL", usecols=list(COLUNAS_QDD), dtype="string",
    ).rename(columns=COLUNAS_QDD)
    programado = _selecionar_despesas(planejamento, ano, bimestre, qdd)
    realizado = _selecionar_despesas(_ler_bo(bo), ano, bimestre, bo)
    return _vincular_setores(programado, setores, qdd), _vincular_setores(realizado, setores, bo)
