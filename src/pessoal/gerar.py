"""Gera a Tabela 12 do RIM a partir do QDD Fiscal e da exportação do BO."""

import argparse
from pathlib import Path

import pandas as pd

from src.config import MESES_BIMESTRAIS, PASTA_DADOS, PASTA_SAIDAS
from src.exportacao.excel import exportar_excel
from src.exportacao.execucao import publicar_rodada
from src.exportacao.nomes import nome_produto
from src.exportacao.parquet import salvar_bases_processadas
from src.pessoal.preparar_pessoal import preparar_pessoal
from src.pessoal.tabela_12 import TOTAL, gerar_tabela_12


MONITORAMENTO = PASTA_DADOS / "raw" / "monitoramento"
QDD_PADRAO = PASTA_DADOS / "raw" / "planejamento" / "BASE_QDD_FISCAL.xlsx"


def fontes_pessoal(ano, bimestre, *, bo=None, qdd=None, acoes=None):
    bo = Path(bo) if bo is not None else MONITORAMENTO / f"despesa_de_pessoal_executada_{ano}.csv"
    qdd = Path(qdd) if qdd is not None else QDD_PADRAO
    acoes = Path(acoes) if acoes is not None else MONITORAMENTO / f"{bimestre}bim" / "acoes_monitoramento.txt"
    return {"bo": bo, "qdd": qdd, "acoes": acoes}


def gerar_componentes_pessoal(ano, bimestre, rodada, *, bo, qdd, acoes):
    """Gera a Tabela 12 e sua memória dentro da rodada recebida."""
    nome = nome_produto(ano, bimestre, "tabela_pessoal")
    programado, realizado = preparar_pessoal(ano, bimestre, qdd=qdd, bo=bo, acoes=acoes)
    tabela = gerar_tabela_12(programado, realizado)
    cabecalho = (
        "Setor de Governo", f"Programado PPAG {ano} (A)",
        f"Realizado Jan-{MESES_BIMESTRAIS[bimestre - 1]} (B)", "Análise Vertical (C)", "B/A",
    )
    linhas = [
        ("total" if linha[0] == TOTAL else "dado", tuple(None if pd.isna(valor) else valor for valor in linha))
        for linha in tabela.itertuples(index=False, name=None)
    ]
    exportar_excel(
        {"Tabela 12": tabela}, rodada.produtos / nome,
        quadros={"Tabela 12": (cabecalho, (58, 25, 25, 18, 12), linhas)},
    )
    salvar_bases_processadas(
        {"qdd_elegivel": programado, "bo_elegivel": realizado, "tabela_12": tabela},
        rodada.memorias / "pessoal",
    )


def gerar_pessoal(ano, bimestre, *, bo=None, qdd=None, acoes=None, saida=None):
    """Publica apenas o demonstrativo de Pessoal e Auxílios."""
    fontes = fontes_pessoal(ano, bimestre, bo=bo, qdd=qdd, acoes=acoes)
    pasta = Path(saida) if saida is not None else PASTA_SAIDAS / str(ano)
    with publicar_rodada(pasta, None, ano=ano, bimestre=bimestre, blocos=("pessoal",)) as rodada:
        gerar_componentes_pessoal(ano, bimestre, rodada, **fontes)
    return rodada.destino


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera a Tabela 12 de Pessoal e Auxílios do RIM.")
    parser.add_argument("--ano", type=int, required=True, help="Exercício do RIM.")
    parser.add_argument("--bimestre", type=int, choices=range(1, 7), required=True)
    parser.add_argument("--bo", type=Path, help="CSV de execução exportado do BO.")
    parser.add_argument("--qdd", type=Path, help="Planilha do QDD Fiscal com o programado anual.")
    parser.add_argument("--acoes", type=Path, help="Cadastro de ações do SIGPlan do bimestre.")
    parser.add_argument("--saida", type=Path, help="Pasta da planilha. O padrão é outputs/<ano>/.")
    try:
        gerar_pessoal(**vars(parser.parse_args()))
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro: {erro}\n")
