"""Exporta os textos de rodadas publicadas em um arquivo Markdown."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from src.config import PASTA_SAIDAS
from src.exportacao.nomes import nome_produto
from src.texto_rim.analise import DEMONSTRATIVOS, analisar_demonstrativo, escrever_markdown, nomes_memorias
from src.texto_rim.comum import Periodo


def _rodadas(ano, bimestre, pastas):
    pasta = PASTA_SAIDAS / str(ano) / "execucoes" / f"{ano}_{bimestre}bim"
    manifestos = [p / "manifesto.json" for p in pastas] if pastas else sorted(pasta.glob("*/manifesto.json"))
    encontrados = {}
    for arquivo in manifestos:
        manifesto = json.loads(arquivo.read_text(encoding="utf-8"))
        if (manifesto["ano"], manifesto["bimestre"], manifesto["estado"]) != (ano, bimestre, "concluida"):
            raise ValueError(f"Rodada fora do período ou incompleta: {arquivo}.")
        for bloco in manifesto["demonstrativos"]:
            if bloco in DEMONSTRATIVOS and (
                bloco not in encontrados or manifesto["fim_utc"] > encontrados[bloco][1]["fim_utc"]
            ):
                encontrados[bloco] = arquivo.parent.resolve(), manifesto
    if not encontrados:
        raise ValueError(f"Nenhuma rodada disponível para {ano}, {bimestre}º bimestre.")
    return encontrados


def _ler_memorias(pasta, manifesto, bloco, nomes):
    caminhos = {}
    for item in manifesto["memorias"]:
        relativo = Path(item["arquivo"])
        if relativo.parts[:2] == ("memorias", bloco) and relativo.stem in nomes:
            if relativo.stem in caminhos:
                raise ValueError(f"Memória duplicada no manifesto de {pasta}: {relativo.stem}.")
            caminhos[relativo.stem] = item
    dados = {}
    for nome in nomes:
        if nome not in caminhos:
            raise ValueError(f"Memória {nome} ausente no demonstrativo {bloco}, em {pasta}.")
        item = caminhos[nome]
        arquivo = (pasta / item["arquivo"]).resolve()
        if not arquivo.is_relative_to(pasta):
            raise ValueError(f"Memória fora do pacote: {arquivo}.")
        with arquivo.open("rb") as origem:
            if hashlib.file_digest(origem, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"Memória alterada após a publicação: {arquivo}.")
            origem.seek(0)
            dados[nome] = pd.read_parquet(origem)
    return dados


def exportar_texto(ano, bimestre, *, pastas=(), saida=None):
    periodo = Periodo(ano, bimestre)
    rodadas = _rodadas(ano, bimestre, pastas)
    blocos = []
    for demonstrativo in DEMONSTRATIVOS:
        if demonstrativo in rodadas:
            pasta, manifesto = rodadas[demonstrativo]
            dados = _ler_memorias(pasta, manifesto, demonstrativo, nomes_memorias(demonstrativo))
            blocos.extend(analisar_demonstrativo(demonstrativo, dados, ano, bimestre))
    caminho = Path(saida) if saida is not None else (
        PASTA_SAIDAS / str(ano) / nome_produto(ano, bimestre, "texto_rim")
    )
    escrever_markdown(blocos, periodo, caminho)
    return caminho, tuple(bloco for bloco in DEMONSTRATIVOS if bloco not in rodadas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera o texto do RIM a partir de rodadas publicadas.")
    parser.add_argument("--ano", type=int, required=True)
    parser.add_argument("--bimestre", type=int, choices=range(1, 7), required=True)
    parser.add_argument("--rodada", type=Path, action="append", default=[], help="Pasta com manifesto.json. Pode ser repetido.")
    parser.add_argument("--saida", type=Path, help="Caminho do Markdown.")
    args = parser.parse_args()
    try:
        caminho, ausentes = exportar_texto(args.ano, args.bimestre, pastas=args.rodada, saida=args.saida)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro: {erro}\n")
    print(f"Texto gerado em {caminho}")
    if ausentes:
        print("Demonstrativos sem rodada no período: " + ", ".join(ausentes))
