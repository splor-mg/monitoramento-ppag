"""Executa os quatro componentes de Desempenho Consolidado do RIM."""

import argparse
from pathlib import Path

from src.config import PASTA_DADOS, PASTA_SAIDAS
from src.desempenho.grafico_01 import calcular_grafico_1
from src.desempenho.grafico_02 import CORES_GRAFICO_2, calcular_grafico_2
from src.desempenho.preparar_desempenho import preparar_acoes_desempenho
from src.desempenho.tabela_05 import gerar_tabela_5
from src.desempenho.tabela_06 import gerar_tabela_6
from src.exportacao.excel import exportar_excel
from src.exportacao.execucao import publicar_rodada
from src.exportacao.graficos import desenhar_colunas
from src.exportacao.nomes import nome_produto
from src.exportacao.parquet import salvar_bases_processadas
from src.preparar_acoes import carregar_acoes_monitoramento


def calcular_desempenho(acoes):
    """Calcula e confere as tabelas e os dados dos dois gráficos em memória."""
    tabela_5 = gerar_tabela_5(acoes)
    tabela_6 = gerar_tabela_6(acoes)
    # Cada contagem dos dois IAGs precisa recompor a mesma linha da Tabela 5,
    # incluindo o total. Esta conferência precede a exportação dos produtos.
    for dimensao in ("fisico", "orcamentario"):
        coluna = f"qtd_acoes_validas_{dimensao}"
        soma = tabela_6[f"{coluna}_demais"] + tabela_6[f"{coluna}_estrategicos"]
        if not soma.equals(tabela_5[coluna]):
            raise ValueError(f"Tabela 6 diverge da Tabela 5 no {dimensao}.")
    tabelas = {"Tabela 5": tabela_5, "Tabela 6": tabela_6}
    graficos = {1: calcular_grafico_1(tabela_5), 2: calcular_grafico_2(tabela_6)}
    return tabelas, graficos


def gerar_desempenho(ano, bimestre, saida=None, *, acoes=None, pasta_processados=None):
    """Produz as duas tabelas, os dois gráficos e a memória de cálculo."""
    if acoes is None:
        acoes = carregar_acoes_monitoramento(ano, bimestre, incluir_desempenho=True)
        acoes = preparar_acoes_desempenho(acoes, ano, bimestre)
    tabelas, graficos = calcular_desempenho(acoes)
    pasta = Path(saida) if saida else PASTA_SAIDAS / str(ano)
    for numero, dados in graficos.items():
        desenhar_colunas(
            dados, pasta / nome_produto(ano, bimestre, f"grafico_{numero}"),
            cores_por_serie=CORES_GRAFICO_2 if numero == 2 else None,
        )
    formatos = {c: "0.00%" for t in tabelas.values() for c in t if c.startswith("percentual_")}
    exportar_excel(tabelas, pasta / nome_produto(ano, bimestre, "tabelas_desempenho"), formatos=formatos)
    # Registra os DataFrames usados na execução, seguindo o fluxo do IMRS.
    # Os gráficos são calculados em memória a partir das tabelas, sem reler Excel.
    processadas = {
        "acoes": acoes, "tabela_5": tabelas["Tabela 5"], "tabela_6": tabelas["Tabela 6"],
        **{f"grafico_{numero}": dados.reset_index() for numero, dados in graficos.items()},
    }
    raiz = pasta_processados if pasta_processados is not None else PASTA_DADOS / "processed"
    salvar_bases_processadas(processadas, raiz / "desempenho" / str(ano) / f"{bimestre}bim")
    return tabelas


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera Tabelas 5 e 6 e Gráficos 1 e 2 do RIM.")
    parser.add_argument("--ano", type=int, required=True)
    parser.add_argument("--bimestre", type=int, required=True, choices=range(1, 7))
    parser.add_argument("--saida", type=Path, help="Pasta de destino dos componentes.")
    args = parser.parse_args()
    try:
        pasta_saida = args.saida or PASTA_SAIDAS / str(args.ano)
        with publicar_rodada(
            pasta_saida, PASTA_DADOS / "processed", ano=args.ano, bimestre=args.bimestre, blocos=("desempenho",),
        ) as rodada:
            gerar_desempenho(args.ano, args.bimestre, rodada.produtos, pasta_processados=rodada.memorias)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro: {erro}\n")
