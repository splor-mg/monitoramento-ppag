"""Execução principal das rotinas de monitoramento do PPAG."""

import argparse
from pathlib import Path

from src.config import PASTA_DADOS, PASTA_SAIDAS
from src.exportacao.execucao import publicar_rodada
from src.exportacao.nomes import nome_produto
from src.imrs.gerar import gerar_imrs
from src.imrs.preparar_imrs import preparar_bases_imrs
from src.preparar_mapas import MALHA_PADRAO, carregar_malha_municipal
from src.preparar_territorio import carregar_bases_territoriais, carregar_localizadores_monitoramento


def main(
    ano, bimestre, ano_imrs=2024, ano_populacao=2025, saida=None, *,
    regionalizacao=False, global_desempenho=False, rim=False,
):
    """Gera todos os produtos de cada demonstrativo selecionado."""
    caminho = Path(saida) if saida else (
        PASTA_SAIDAS / str(ano) / nome_produto(ano, bimestre, "tabelas_imrs")
    )
    if caminho.suffix.lower() != ".xlsx":
        raise ValueError("A saída do Excel deve ter extensão .xlsx.")
    if rim:
        from src.exportacao.rim import montar_rim
        from src.pessoal.gerar import fontes_pessoal, gerar_componentes_pessoal
        from src.texto_rim.analise import DEMONSTRATIVOS

        fontes = fontes_pessoal(ano, bimestre)
        verificar_entradas_rim(bimestre, ano_populacao, fontes)
        blocos = list(DEMONSTRATIVOS)
    else:
        blocos = ["imrs"]
        if global_desempenho:
            blocos.extend(["global", "desempenho"])
        if regionalizacao:
            blocos.append("regionalizacao")
    with publicar_rodada(
        caminho.parent, PASTA_DADOS / "processed", ano=ano, bimestre=bimestre, blocos=blocos,
        referencias={"ano_imrs": ano_imrs, "ano_populacao": ano_populacao}, rim_completo=rim,
    ) as rodada:
        _gerar_demonstrativos(
            ano, bimestre, ano_imrs, ano_populacao, rodada.produtos / caminho.name, rodada.memorias,
            regionalizacao=rim or regionalizacao, global_desempenho=rim or global_desempenho,
        )
        if rim:
            gerar_componentes_pessoal(ano, bimestre, rodada, **fontes)
            montar_rim(ano, bimestre, rodada)
    return rodada.destino


def verificar_entradas_rim(bimestre, ano_populacao, fontes_pessoal):
    raw = PASTA_DADOS / "raw"
    entradas = (
        *fontes_pessoal.values(),
        raw / "monitoramento" / f"{bimestre}bim" / "localizadores_monitoramento.txt",
        raw / "planejamento" / "localizadores_todos_planejamento.txt",
        raw / "externas" / f"estimativa_dou_{ano_populacao}.xls",
        raw / "externas" / "IMRS-consulta-indicadores.xlsx",
        MALHA_PADRAO,
    )
    faltantes = [str(caminho) for caminho in entradas if not caminho.is_file()]
    if faltantes:
        raise FileNotFoundError("Faltam bases para gerar o RIM completo:\n- " + "\n- ".join(faltantes))


def _gerar_demonstrativos(
    ano, bimestre, ano_imrs, ano_populacao, caminho, memorias, *,
    regionalizacao, global_desempenho,
):
    acoes_global = None
    localizadores = None
    if global_desempenho:
        from src.desempenho.gerar import gerar_desempenho
        from src.desempenho.preparar_desempenho import preparar_acoes_desempenho
        from src.execucao_global.gerar import gerar_global
        from src.execucao_global.preparar_global import preparar_acoes_global
        from src.preparar_acoes import carregar_acoes_monitoramento

        acoes = carregar_acoes_monitoramento(ano, bimestre, incluir_global=True, incluir_desempenho=True)
        acoes_global = preparar_acoes_global(acoes)
        localizadores = carregar_localizadores_monitoramento(ano, bimestre, incluir_desempenho=True)
        acoes_desempenho = preparar_acoes_desempenho(acoes, ano, bimestre, localizadores=localizadores)

    territoriais = carregar_bases_territoriais(
        ano, bimestre, ano_populacao, incluir_nomes_regioes=regionalizacao, localizadores_monitoramento=localizadores,
    )
    del localizadores
    bases = preparar_bases_imrs(territoriais, ano_imrs)
    if regionalizacao:
        from src.regionalizacao.gerar import gerar_regionalizacao
        from src.regionalizacao.preparar_regionalizacao import preparar_bases_regionalizacao

        bases_regionais = preparar_bases_regionalizacao(territoriais)

    malha_municipal = None
    if regionalizacao:
        malha_municipal = carregar_malha_municipal()
    gerar_imrs(
        ano, bimestre, ano_imrs, ano_populacao, caminho, bases=bases, malha_municipal=malha_municipal,
        pasta_processados=memorias,
    )

    if global_desempenho:
        gerar_global(ano, bimestre, saida=caminho.parent, acoes=acoes_global, pasta_processados=memorias)
        gerar_desempenho(
            ano, bimestre, saida=caminho.parent, acoes=acoes_desempenho, pasta_processados=memorias,
        )

    if regionalizacao:
        gerar_regionalizacao(
            ano, bimestre, ano_populacao, saida=caminho.parent, bases=bases_regionais,
            acoes=acoes_global, malha_municipal=malha_municipal, pasta_processados=memorias,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera o RIM completo ou os demonstrativos selecionados.")
    parser.add_argument("--ano", type=int, required=True, help="Ano de referência do PPAG.")
    parser.add_argument(
        "--bimestre", type=int, choices=range(1, 7), required=True,
        help="Bimestre de referência (1 a 6).",
    )
    parser.add_argument(
        "--ano-imrs", type=int, default=2024, help="Edição de referência do IMRS (padrão 2024).",
    )
    parser.add_argument(
        "--ano-populacao", type=int, default=2025, help="Ano da estimativa municipal do IBGE (padrão 2025).",
    )
    parser.add_argument("--saida", type=Path, help="Caminho do arquivo Excel a gerar.")
    # Aceita a opção legada. Os Mapas 6 e 7 fazem parte de toda execução do IMRS.
    parser.add_argument("--mapas", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--regionalizacao", action="store_true", help="Inclui a Regionalização usando as mesmas bases territoriais.")
    parser.add_argument("--global-desempenho", action="store_true", help="Inclui a Execução Global e o Desempenho Consolidado.")
    parser.add_argument("--rim", action="store_true", help="Gera os cinco demonstrativos e o RIM Geral em Word e Markdown.")
    args = parser.parse_args()
    del args.mapas
    try:
        main(**vars(args))
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro: {erro}\n")
