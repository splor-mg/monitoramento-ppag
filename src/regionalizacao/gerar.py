"""Executa Tabelas 7 e 8 e Mapas 1 a 5 da Regionalização do RIM."""

import argparse
import warnings
from pathlib import Path

import numpy as np

from src.config import PASTA_DADOS, PASTA_SAIDAS
from src.exportacao.excel import exportar_excel
from src.exportacao.execucao import publicar_rodada
from src.exportacao.nomes import nome_produto
from src.exportacao.parquet import salvar_bases_processadas
from src.preparar_acoes import carregar_acoes_monitoramento, totais_acoes_monitoramento
from src.preparar_mapas import MALHA_PADRAO
from src.preparar_territorio import carregar_bases_territoriais
from .cartografia import preparar_desenho, preparar_geometrias
from .mapa_01 import gerar_mapa_1
from .mapa_02 import gerar_mapa_2
from .mapa_03 import gerar_mapa_3
from .mapa_04 import gerar_mapa_4
from .mapa_05 import gerar_mapa_5
from .preparar_regionalizacao import (
    ANO_POPULACAO_PADRAO, agregar_populacao, apropriar_regioes, preparar_bases_regionalizacao,
)
from .tabela_07 import gerar_tabela_7
from .tabela_08 import gerar_tabela_8


def calcular_regionalizacao(planejamento, monitoramento, populacao):
    """Calcula as tabelas regionais e reúne os intermediários do rateio."""
    regioes = agregar_populacao(populacao)
    programado = apropriar_regioes(planejamento, "programado", populacao, regioes)
    executado = apropriar_regioes(monitoramento, "executado", populacao, regioes)
    tabela_7 = gerar_tabela_7(programado, executado)
    tabela_8 = gerar_tabela_8(tabela_7, regioes)
    tabelas = {"Tabela 7": tabela_7, "Tabela 8": tabela_8}
    memoria = {
        "planejamento": planejamento, "monitoramento": monitoramento, "populacao": populacao,
        "regioes": regioes, "programado": programado, "executado": executado,
        "tabela_7": tabela_7, "tabela_8": tabela_8,
    }
    return tabelas, memoria


def gerar_regionalizacao(
    ano, bimestre, ano_populacao=ANO_POPULACAO_PADRAO, saida=None, malha=MALHA_PADRAO, *,
    bases=None, acoes=None, malha_municipal=None, pasta_processados=None,
):
    """Produz as tabelas regionais, os cinco mapas e a memória de cálculo."""
    if bases is None:
        territoriais = carregar_bases_territoriais(ano, bimestre, ano_populacao, incluir_nomes_regioes=True)
        bases = preparar_bases_regionalizacao(territoriais)
    tabelas, memoria = calcular_regionalizacao(*bases)
    tabela_7, tabela_8 = tabelas["Tabela 7"], tabelas["Tabela 8"]
    # A conciliação avulsa usa apenas as chaves e os dois valores das ações.
    if acoes is None:
        acoes = carregar_acoes_monitoramento(ano, bimestre, incluir_realizado=True)
    esperado = totais_acoes_monitoramento(acoes)
    obtido = tabela_7.iloc[-1][["programado", "executado"]].to_numpy(dtype=float)
    if not np.allclose(obtido, esperado, rtol=0, atol=0.005):
        # As exportações de ações e localizadores podem divergir na origem.
        # Sinaliza a diferença e conserva os valores da fonte territorial.
        warnings.warn(
            f"Diferença entre fontes em {ano}/{bimestre}bim. "
            f"Regionalização (programado, executado): {obtido.tolist()}; "
            f"ações da Execução Global: {esperado.tolist()}.",
            stacklevel=2,
        )
    pasta = Path(saida) if saida else PASTA_SAIDAS / str(ano)
    municipios, geometrias = preparar_geometrias(
        memoria["populacao"], Path(malha), malha_municipal=malha_municipal,
        pasta_cache=PASTA_DADOS / "cache" / "geometrias-regionais",
    )
    desenho = preparar_desenho(municipios, geometrias)
    gerar_mapa_1(municipios, geometrias, pasta / nome_produto(ano, bimestre, "mapa_1"), desenho=desenho)
    for numero, funcao, tabela in [(2, gerar_mapa_2, tabela_7), (3, gerar_mapa_3, tabela_7),
                                    (4, gerar_mapa_4, tabela_8), (5, gerar_mapa_5, tabela_8)]:
        funcao(municipios, geometrias, tabela, pasta / nome_produto(ano, bimestre, f"mapa_{numero}"), desenho=desenho)
    formatos = dict.fromkeys(["programado", "executado", "programado_per_capita", "executado_per_capita"], "#,##0.00")
    formatos.update(dict.fromkeys(["execucao", "analise_vertical"], "0.00%"))
    exportar_excel(tabelas, pasta / nome_produto(ano, bimestre, "tabelas_regionalizacao"), formatos=formatos)
    raiz = pasta_processados if pasta_processados is not None else PASTA_DADOS / "processed"
    salvar_bases_processadas(memoria, raiz / "regionalizacao" / str(ano) / f"{bimestre}bim" / f"pop_{ano_populacao}")
    return tabelas


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera as Tabelas 7 e 8 e os Mapas 1 a 5 do RIM.")
    parser.add_argument("--ano", type=int, required=True)
    parser.add_argument("--bimestre", type=int, required=True, choices=range(1, 7))
    parser.add_argument("--ano-populacao", type=int, default=ANO_POPULACAO_PADRAO,
                        help="Referência da Regionalização: IBGE 2025, total de 21.393.441 habitantes.")
    parser.add_argument("--saida", type=Path, help="Pasta de saída do Excel e dos PNGs.")
    parser.add_argument("--malha", type=Path, default=MALHA_PADRAO)
    args = parser.parse_args()
    try:
        pasta_saida = args.saida or PASTA_SAIDAS / str(args.ano)
        with publicar_rodada(
            pasta_saida, PASTA_DADOS / "processed", ano=args.ano, bimestre=args.bimestre,
            blocos=("regionalizacao",), referencias={"ano_populacao": args.ano_populacao},
        ) as rodada:
            args.saida = rodada.produtos
            gerar_regionalizacao(**vars(args), pasta_processados=rodada.memorias)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro: {erro}\n")
