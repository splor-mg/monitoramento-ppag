"""Compara os produtos de duas rodadas completas do mesmo período."""

import argparse
import hashlib
import json
import re
from filecmp import cmp
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

from src.exportacao.nomes import nome_produto


def _planilha(caminho):
    livro = load_workbook(caminho)
    try:
        return {
            aba.title: (
                [[(c.value, c.data_type, c.number_format, c.style_id) for c in linha] for linha in aba.rows],
                str(aba.merged_cells), [dimensao.hidden for dimensao in aba.column_dimensions.values()],
            ) for aba in livro
        }
    finally:
        livro.close()


def _arquivos(pasta, extensoes):
    return {
        caminho.relative_to(pasta).as_posix(): caminho
        for caminho in pasta.rglob("*") if caminho.is_file() and caminho.suffix in extensoes
    }


def _produtos(pasta):
    legados = {
        "Global.xlsx": "tabelas_global",
        "Desempenho.xlsx": "tabelas_desempenho",
        "Regionalizacao.xlsx": "tabelas_regionalizacao",
        "IMRS.xlsx": "tabelas_imrs",
        **{f"Grafico_{n}.png": f"grafico_{n}" for n in (1, 2)},
        **{f"Mapa_{n}.png": f"mapa_{n}" for n in range(1, 6)},
        **{f"Mapa_{n}_IMRS.png": f"mapa_{n}" for n in (6, 7)},
    }
    produtos = {}
    for relativo, caminho in _arquivos(pasta, {".xlsx", ".docx", ".png"}).items():
        periodo = re.fullmatch(r"(.+)_(\d{4})_([1-6])bim", caminho.stem)
        nome = relativo
        if periodo:
            prefixo, ano, bimestre = periodo.groups()
            componente = legados.get(prefixo + caminho.suffix)
            if componente:
                nome = nome_produto(ano, bimestre, componente)
            elif prefixo == "IMRS" and caminho.suffix == ".docx":
                nome = f"{bimestre}bim_{ano}_14_relatorio_imrs.docx"
        if nome in produtos:
            raise AssertionError(f"Há mais de uma versão do produto {nome} em {pasta}.")
        produtos[nome] = caminho
    return produtos


def _parquets(pasta):
    arquivos = _arquivos(pasta, {".parquet"})
    sem_data = {re.sub(r"/\d{8}T\d{12}Z/", "/execucao/", nome): caminho for nome, caminho in arquivos.items()}
    if len(sem_data) != len(arquivos):
        raise AssertionError(f"Há mais de uma versão da mesma memória em {pasta}.")
    return sem_data


def _conferir_nomes(antes, depois, categoria):
    if not antes or antes.keys() != depois.keys():
        raise AssertionError(f"Conjunto de {categoria} diferente: {sorted(antes.keys() ^ depois.keys())}.")


def comparar_produtos(produtos_antes, memorias_antes, produtos_depois, memorias_depois):
    """Compara também referências anteriores ao formato de pacote por rodada."""
    antes = _produtos(produtos_antes)
    depois = _produtos(produtos_depois)
    _conferir_nomes(antes, depois, "produtos")
    for nome, atual in depois.items():
        anterior = antes[nome]
        if atual.suffix == ".xlsx":
            iguais = _planilha(atual) == _planilha(anterior)
        elif atual.suffix == ".docx":
            with ZipFile(atual) as a, ZipFile(anterior) as b:
                iguais = all(a.read(parte) == b.read(parte) for parte in ("word/document.xml", "word/styles.xml"))
        else:
            iguais = cmp(atual, anterior, shallow=False)
        if not iguais:
            raise AssertionError(f"Produto diferente: {nome}.")

    antes, depois = _parquets(memorias_antes), _parquets(memorias_depois)
    _conferir_nomes(antes, depois, "memórias")
    for nome, arquivo in depois.items():
        pd.testing.assert_frame_equal(pd.read_parquet(antes[nome]), pd.read_parquet(arquivo), check_exact=True, obj=nome)


def _ler_manifesto(rodada):
    manifesto = json.loads((rodada / "manifesto.json").read_text(encoding="utf-8"))
    if manifesto["estado"] != "concluida":
        raise ValueError(f"Rodada incompleta em {rodada}.")
    for item in (*manifesto["produtos"], *manifesto["memorias"]):
        arquivo = (rodada / item["arquivo"]).resolve()
        if not arquivo.is_relative_to(rodada.resolve()):
            raise ValueError(f"Arquivo fora da rodada: {arquivo}.")
        with arquivo.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"Arquivo alterado após a publicação: {arquivo}.")
    return manifesto


def comparar_rodadas(antes, depois):
    a, b = _ler_manifesto(antes), _ler_manifesto(depois)
    for campo in ("ano", "bimestre", "referencias", "demonstrativos", "avisos"):
        if a[campo] != b[campo]:
            raise ValueError(f"Campo diferente nos manifestos: {campo}.")
    fontes = lambda rodada: sorted((Path(item["arquivo"]).name, item["sha256"]) for item in rodada["fontes"])
    if fontes(a) != fontes(b):
        raise ValueError("As rodadas usaram fontes diferentes.")
    comparar_produtos(antes / "produtos", antes / "memorias", depois / "produtos", depois / "memorias")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compara duas rodadas publicadas do mesmo bimestre.")
    parser.add_argument("antes", type=Path)
    parser.add_argument("depois", type=Path)
    args = parser.parse_args()
    try:
        comparar_rodadas(args.antes, args.depois)
    except (AssertionError, OSError, ValueError) as erro:
        parser.exit(1, f"Diferença: {erro}\n")
    print("Produtos e memórias equivalentes.")
