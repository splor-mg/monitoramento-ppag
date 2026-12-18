"""Publicação de uma rodada completa, com fontes e produtos rastreáveis."""

import hashlib
import json
import os
import re
import shutil
import sys
import warnings
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import uuid4

from src.config import PASTA_RAIZ


PRODUTOS_POR_BLOCO = {
    "imrs": {".xlsx": 1, ".png": 2},
    "global": {".xlsx": 1},
    "desempenho": {".xlsx": 1, ".png": 2},
    "regionalizacao": {".xlsx": 1, ".png": 5},
    "pessoal": {".xlsx": 1},
}
_FONTES = ContextVar("fontes_da_rodada", default=None)


@dataclass(frozen=True)
class PastasDaRodada:
    produtos: Path
    memorias: Path
    destino: Path


def _sha256(caminho):
    with caminho.open("rb") as arquivo:
        return hashlib.file_digest(arquivo, "sha256").hexdigest()


def _estado(caminho):
    info = caminho.stat()
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


def registrar_fonte(caminho):
    """Identifica uma fonte uma vez por rodada, antes de seu primeiro uso."""
    fontes = _FONTES.get()
    if fontes is None or not isinstance(caminho, (str, os.PathLike)):
        return
    caminho = Path(caminho).resolve()
    if caminho not in fontes:
        estado = _estado(caminho)
        digest = _sha256(caminho)
        if _estado(caminho) != estado:
            raise ValueError(f"A fonte mudou durante a leitura: {caminho}.")
        fontes[caminho] = (estado, digest)


def _versao_codigo():
    digest = hashlib.sha256()
    arquivos = sorted([
        PASTA_RAIZ / "main.py", PASTA_RAIZ / "pyproject.toml", PASTA_RAIZ / "poetry.lock",
        *(PASTA_RAIZ / "src").rglob("*.py"),
    ])
    for caminho in arquivos:
        digest.update(caminho.relative_to(PASTA_RAIZ).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(_sha256(caminho)))
    return digest.hexdigest()


def _inventario(pasta, raiz):
    return [
        {"arquivo": caminho.relative_to(raiz).as_posix(), "bytes": caminho.stat().st_size, "sha256": _sha256(caminho)}
        for caminho in sorted(pasta.rglob("*")) if caminho.is_file()
    ]


def _conferir_pacote(produtos, memorias, blocos, *, rim_completo=False):
    esperado = Counter()
    for bloco in blocos:
        esperado.update(PRODUTOS_POR_BLOCO[bloco])
    if rim_completo:
        esperado.update({".docx": 1, ".md": 1})
    obtido = Counter(Path(produto["arquivo"]).suffix for produto in produtos)
    blocos_memoria = {Path(memoria["arquivo"]).parts[1] for memoria in memorias}
    if obtido != esperado or blocos_memoria != set(blocos):
        raise ValueError(f"Rodada incompleta. Produtos esperados: {dict(esperado)}; obtidos: {dict(obtido)}.")
    if any(Path(item["arquivo"]).suffix != ".parquet" for item in memorias):
        raise ValueError("A memória da rodada deve conter somente arquivos Parquet.")
    if any(not item["bytes"] for item in (*produtos, *memorias)):
        raise ValueError("A rodada produziu pelo menos um arquivo vazio.")


def _atualizar_copias(rodada, itens, destinos):
    """Atualiza os destinos finais com cópias individuais substituídas por inteiro."""
    falhas = []
    for item in itens:
        relativo = Path(item["arquivo"])
        pasta, *partes = relativo.parts
        arquivo = rodada / relativo
        alvo = destinos[pasta].joinpath(*partes)
        temporario = None
        try:
            alvo.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=alvo.parent, prefix=".rim-", delete=False) as aberto:
                temporario = Path(aberto.name)
            shutil.copy2(arquivo, temporario)
            temporario.replace(alvo)
        except OSError as erro:
            falhas.append(str(erro))
        finally:
            if temporario is not None and temporario.exists():
                try:
                    temporario.unlink()
                except OSError as erro:
                    falhas.append(str(erro))
    return falhas


def _limpar_rodadas_anteriores(anteriores, destino, manifesto):
    """Descarta somente pacotes do mesmo período e conjunto de demonstrativos."""
    for pasta in anteriores:
        if not re.fullmatch(r"\d{8}T\d{12}Z-[0-9a-f]{8}", pasta.name):
            continue
        try:
            if not pasta.is_dir() or pasta.resolve() != pasta or (pasta / "PRESERVAR").exists():
                continue
            anterior = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(anterior, dict) or not isinstance(anterior.get("demonstrativos"), list):
            continue
        if (
            anterior.get("id") != pasta.name
            or anterior.get("estado") != "concluida"
            or anterior.get("ano") != manifesto["ano"]
            or anterior.get("bimestre") != manifesto["bimestre"]
            or sorted(anterior["demonstrativos"], key=str) != sorted(manifesto["demonstrativos"])
        ):
            continue
        try:
            shutil.rmtree(pasta)
        except OSError as erro:
            warnings.warn(f"O pacote novo está em {destino}. Falha ao limpar {pasta}: {erro}", stacklevel=2)


@contextmanager
def publicar_rodada(pasta_saida, pasta_processados, *, ano, bimestre, blocos, referencias=None, rim_completo=False):
    """Disponibiliza o pacote completo após a geração e as conferências."""
    inicio = datetime.now(UTC)
    identificador = f"{inicio:%Y%m%dT%H%M%S%fZ}-{uuid4().hex[:8]}"
    pasta_saida = Path(pasta_saida).resolve()
    pasta_execucoes = pasta_saida / "execucoes" / f"{ano}_{bimestre}bim"
    pasta_execucoes.mkdir(parents=True, exist_ok=True)
    destino = pasta_execucoes / identificador
    # Captura apenas as rodadas anteriores ao início desta execução.
    anteriores = tuple(pasta for pasta in pasta_execucoes.iterdir() if pasta.name < identificador)
    versao_codigo = _versao_codigo()
    fontes = {}
    avisos = []
    token = _FONTES.set(fontes)
    try:
        with TemporaryDirectory(dir=pasta_execucoes, prefix=".em-preparacao-") as temporario:
            raiz = Path(temporario) / "rodada"
            rodada = PastasDaRodada(raiz / "produtos", raiz / "memorias", destino)
            rodada.produtos.mkdir(parents=True)
            rodada.memorias.mkdir()
            with warnings.catch_warnings(record=True) as avisos:
                yield rodada

            produtos = _inventario(rodada.produtos, raiz)
            memorias = _inventario(rodada.memorias, raiz)
            _conferir_pacote(produtos, memorias, blocos, rim_completo=rim_completo)
            for caminho, (estado, _) in fontes.items():
                if _estado(caminho) != estado:
                    raise ValueError(f"A fonte mudou durante a rodada: {caminho}.")
            if _versao_codigo() != versao_codigo:
                raise ValueError("O código mudou durante a rodada. Execute novamente para publicar os produtos.")

            manifesto = {
                "esquema": 1, "id": identificador, "estado": "concluida", "ano": ano, "bimestre": bimestre,
                "inicio_utc": inicio.isoformat(), "fim_utc": datetime.now(UTC).isoformat(),
                "demonstrativos": list(blocos), "referencias": referencias or {},
                "codigo_sha256": versao_codigo, "python": sys.version.split()[0],
                "bibliotecas": {nome: version(nome) for nome in ("pandas", "geopandas", "matplotlib", "pyarrow", "openpyxl", "python-docx")},
                "fontes": [
                    {"arquivo": str(caminho), "bytes": estado[0], "sha256": digest}
                    for caminho, (estado, digest) in fontes.items()
                ],
                "avisos": [str(aviso.message) for aviso in avisos],
                "produtos": produtos, "memorias": memorias,
            }
            (raiz / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            raiz.rename(destino)
    finally:
        _FONTES.reset(token)
        for aviso in avisos:
            warnings.showwarning(aviso.message, aviso.category, aviso.filename, aviso.lineno)

    destinos = {"produtos": pasta_saida}
    itens = produtos
    if pasta_processados is not None:
        destinos["memorias"] = Path(pasta_processados)
        itens = (*produtos, *memorias)
    falhas = _atualizar_copias(destino, itens, destinos)
    _limpar_rodadas_anteriores(anteriores, destino, manifesto)
    print(f"Rodada concluída: {destino}")
    if falhas:
        warnings.warn(
            f"A rodada está completa em {destino}, mas {len(falhas)} atualização(ões) dos destinos de saída falharam. "
            f"Primeira falha: {falhas[0]}", stacklevel=2,
        )
