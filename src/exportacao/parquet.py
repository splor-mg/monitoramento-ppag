"""Grava a memória de cálculo de cada execução em Parquet."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory


def salvar_bases_processadas(bases, pasta):
    """Guarda os DataFrames do processamento juntos em uma pasta por execução."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")

    # Disponibiliza os arquivos juntos e mantém os índices originais quando existirem.
    with TemporaryDirectory(dir=pasta) as temporario:
        registros = Path(temporario) / "registros"
        registros.mkdir()
        for nome, df in bases.items():
            df.to_parquet(registros / f"{nome}.parquet", index=None, engine="pyarrow", compression="zstd")
        registros.rename(destino)
    return destino
