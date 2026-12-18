"""Prepara as geometrias e os cruzamentos territoriais dos mapas do RIM."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import geopandas as gpd
import shapely
from pyarrow import ArrowException
from shapely.errors import GEOSException

from src.config import N_MUNICIPIOS_MG, PASTA_DADOS
from src.exportacao.execucao import registrar_fonte
from src.preparar import codigo_texto


MALHA_PADRAO = PASTA_DADOS / "auxiliares" / "MG_Municipios_2025.zip"
N_REGIOES_MG = 13
COD_IBGE = "codigo_ibge"
COD_REGIAO = "codigo_regiao_intermediaria"
NOME_REGIAO = "regiao_intermediaria"
ESQUEMA_CACHE_REGIONAL = 1


def carregar_malha_municipal(caminho=MALHA_PADRAO):
    """Carrega os limites projetados dos 853 municípios de Minas Gerais."""
    if not caminho.is_file():
        raise FileNotFoundError(f"Malha municipal ausente em {caminho}. Consulte o README ou use --malha.")
    registrar_fonte(caminho)
    if caminho.suffix.lower() == ".shp":
        for extensao in (".dbf", ".shx", ".prj", ".cpg"):
            componente = caminho.with_suffix(extensao)
            if componente.is_file():
                registrar_fonte(componente)
    malha = gpd.read_file(caminho, columns=["CD_MUN"])
    if "CD_MUN" not in malha or malha.crs is None:
        raise ValueError("A malha precisa conter o campo CD_MUN e um sistema de coordenadas.")

    # CD_MUN traz o código IBGE de sete dígitos. O prefixo 31 identifica MG,
    # inclusive quando o arquivo de origem contém municípios de outros estados.
    malha[COD_IBGE] = codigo_texto(malha["CD_MUN"])
    minas = malha[COD_IBGE].str.fullmatch(r"31\d{5}", na=False)
    malha = malha.loc[minas, [COD_IBGE, "geometry"]]
    if len(malha) != N_MUNICIPIOS_MG or malha[COD_IBGE].duplicated().any():
        raise ValueError("A malha deve conter uma geometria para cada um dos 853 municípios de MG.")
    if malha.geometry.isna().any() or malha.geometry.is_empty.any():
        raise ValueError("A malha contém municípios com geometria ausente ou vazia.")

    return malha.to_crs(epsg=5880)  # SIRGAS 2000 / Brasil Policônica


def juntar_dados_territoriais(malha, dados, chave, *, cobertura_completa=False):
    """Associa dados pela chave territorial e preserva todos os limites da malha."""
    codigos = dados[chave]
    if codigos.isna().any() or codigos.duplicated().any():
        raise ValueError(f"Os dados devem conter um registro por código válido de {chave}.")

    ausentes_na_malha = codigos.loc[~codigos.isin(malha[chave])]
    if not ausentes_na_malha.empty:
        raise ValueError(f"Códigos de {chave} ausentes na malha: {', '.join(ausentes_na_malha.astype(str))}.")
    if cobertura_completa:
        ausentes_nos_dados = malha.loc[~malha[chave].isin(codigos), chave]
        if not ausentes_nos_dados.empty:
            raise ValueError(f"Códigos de {chave} ausentes nos dados: {', '.join(ausentes_nos_dados.astype(str))}.")

    # O IMRS fornece valores só para o recorte. Os outros municípios
    # continuam na malha com valores ausentes e aparecem em cinza.
    return malha.merge(dados, on=chave, how="left", validate="one_to_one")


def _chave_geometria_regional(municipios, colunas):
    """Identifica a geometria projetada e os vínculos efetivamente usados na união."""
    versao = [ESQUEMA_CACHE_REGIONAL, gpd.__version__, shapely.__version__, shapely.geos_version_string]
    crs = municipios.crs.to_wkt() if municipios.crs is not None else None
    digest = hashlib.sha256(json.dumps([versao, crs, colunas]).encode("utf-8"))
    vinculos = municipios[colunas].itertuples(index=False, name=None)
    for vinculo, geometria in zip(vinculos, municipios.geometry, strict=True):
        digest.update(json.dumps(vinculo, ensure_ascii=False).encode("utf-8"))
        wkb = geometria.wkb
        digest.update(len(wkb).to_bytes(8, "big"))
        digest.update(wkb)
    return digest.hexdigest()


def _ler_cache_regional(arquivo, municipios, colunas_regionais):
    try:
        if not arquivo.is_file():
            return None
        regioes = gpd.read_parquet(arquivo)
        if regioes.crs != municipios.crs or not regioes["_chave_cache"].eq(arquivo.stem).fillna(False).all():
            return None
        if len(regioes) != N_REGIOES_MG or regioes[COD_REGIAO].duplicated().any():
            return None
        esperados = municipios[colunas_regionais].drop_duplicates().sort_values(COD_REGIAO).reset_index(drop=True)
        obtidos = regioes[colunas_regionais].sort_values(COD_REGIAO).reset_index(drop=True)
        if not obtidos.astype("string").equals(esperados.astype("string")):
            return None
        if regioes.geometry.isna().any() or regioes.geometry.is_empty.any():
            return None
        return regioes.drop(columns="_chave_cache")
    except (OSError, ArrowException, GEOSException, ValueError, KeyError, TypeError):
        return None


def _gravar_cache_regional(arquivo, regioes):
    temporario = None
    try:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=arquivo.parent, prefix=".geometria-", suffix=".parquet", delete=False) as criado:
            temporario = Path(criado.name)
        regioes.assign(_chave_cache=arquivo.stem).to_parquet(temporario, index=False, compression="zstd")
        temporario.replace(arquivo)
    except (OSError, ArrowException, ValueError):
        # O cache é dispensável. Os produtos usam a geometria que acabou de ser calculada.
        pass
    finally:
        if temporario is not None:
            try:
                temporario.unlink(missing_ok=True)
            except OSError:
                pass


def montar_malha_regional(malha_municipal, vinculos, *, pasta_cache=None):
    """Agrupa os municípios nas 13 Regiões Geográficas Intermediárias de MG."""
    colunas = [COD_IBGE, COD_REGIAO]
    if NOME_REGIAO in vinculos:
        colunas.append(NOME_REGIAO)
    regioes = vinculos[colunas].copy()
    regioes[COD_IBGE] = codigo_texto(regioes[COD_IBGE])
    regioes[COD_REGIAO] = codigo_texto(regioes[COD_REGIAO]).str.lstrip("0").replace("", None)
    if regioes[COD_REGIAO].isna().any() or regioes[COD_REGIAO].nunique() != N_REGIOES_MG:
        raise ValueError("Os vínculos devem identificar as 13 regiões intermediárias de Minas Gerais.")
    if NOME_REGIAO in regioes:
        regioes[NOME_REGIAO] = codigo_texto(regioes[NOME_REGIAO])
        nomes_por_regiao = regioes.groupby(COD_REGIAO)[NOME_REGIAO].nunique()
        if regioes[NOME_REGIAO].isna().any() or not nomes_por_regiao.eq(1).all():
            raise ValueError("Cada região intermediária deve ter um único nome.")

    municipios = juntar_dados_territoriais(
        malha_municipal, regioes.drop_duplicates(), COD_IBGE, cobertura_completa=True,
    )
    # Une as geometrias de cada região e elimina as divisas internas entre
    # seus municípios. A malha resultante serve aos cinco mapas regionais.
    arquivo_cache = None
    if pasta_cache is not None:
        chave = _chave_geometria_regional(municipios, colunas)
        arquivo_cache = Path(pasta_cache) / f"{chave}.parquet"
        cache = _ler_cache_regional(arquivo_cache, municipios, colunas[1:])
        if cache is not None:
            return cache

    geometrias = municipios.drop(columns=COD_IBGE).dissolve(by=COD_REGIAO, as_index=False)
    if arquivo_cache is not None:
        _gravar_cache_regional(arquivo_cache, geometrias)
    return geometrias
