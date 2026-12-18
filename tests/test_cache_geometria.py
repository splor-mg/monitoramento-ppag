from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import geopandas as gpd
import pandas as pd
from geopandas.testing import assert_geodataframe_equal
from shapely.geometry import box

from src.preparar_mapas import COD_IBGE, COD_REGIAO, NOME_REGIAO, montar_malha_regional


class TestCacheGeometriaRegional(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        codigos = [str(numero) for numero in range(1, 15)]
        regioes = list(range(1, 14)) + [1]
        formas = [box(2 * numero, 0, 2 * numero + 1, 1) for numero in range(1, 14)]
        formas.append(box(3, 0, 4, 1))
        self.malha = gpd.GeoDataFrame({COD_IBGE: codigos}, geometry=formas, crs=5880)
        self.vinculos = pd.DataFrame({
            COD_IBGE: codigos,
            COD_REGIAO: [str(regiao) for regiao in regioes],
            NOME_REGIAO: [f"Região {regiao}" for regiao in regioes],
        })

    def test_reutiliza_mesma_geometria_com_populacao_e_ordem_diferentes(self):
        esperado = montar_malha_regional(self.malha, self.vinculos, pasta_cache=self.pasta)
        vinculos = self.vinculos.iloc[::-1].assign(populacao=900)
        with patch.object(gpd.GeoDataFrame, "dissolve", side_effect=AssertionError("Cache não usado")):
            obtido = montar_malha_regional(self.malha, vinculos, pasta_cache=self.pasta)
        assert_geodataframe_equal(esperado, obtido)
        self.assertEqual(esperado.geometry.to_wkb().tolist(), obtido.geometry.to_wkb().tolist())
        self.assertEqual(len(list(self.pasta.glob("*.parquet"))), 1)

    def test_mudancas_na_malha_nos_vinculos_e_nos_nomes_invalidam_o_cache(self):
        montar_malha_regional(self.malha, self.vinculos, pasta_cache=self.pasta)
        malha_alterada = self.malha.copy()
        malha_alterada.at[0, "geometry"] = box(0, 0, 1, 1)
        vinculos_alterados = self.vinculos.copy()
        vinculos_alterados.loc[13, [COD_REGIAO, NOME_REGIAO]] = ["2", "Região 2"]
        nomes_alterados = self.vinculos.replace({NOME_REGIAO: {"Região 1": "Nome atualizado"}})

        for quantidade, (malha, vinculos) in enumerate([
            (malha_alterada, self.vinculos),
            (self.malha, vinculos_alterados),
            (self.malha, nomes_alterados),
        ], start=2):
            with self.subTest(quantidade=quantidade):
                esperado = montar_malha_regional(malha, vinculos)
                obtido = montar_malha_regional(malha, vinculos, pasta_cache=self.pasta)
                assert_geodataframe_equal(esperado, obtido)
                self.assertEqual(len(list(self.pasta.glob("*.parquet"))), quantidade)

    def test_cache_ilegivel_e_reconstruido(self):
        esperado = montar_malha_regional(self.malha, self.vinculos, pasta_cache=self.pasta)
        arquivo, = self.pasta.glob("*.parquet")
        arquivo.write_bytes(b"incompleto")
        reconstruido = montar_malha_regional(self.malha, self.vinculos, pasta_cache=self.pasta)
        assert_geodataframe_equal(esperado, reconstruido)
        with patch.object(gpd.GeoDataFrame, "dissolve", side_effect=AssertionError("Cache não reconstruído")):
            obtido = montar_malha_regional(self.malha, self.vinculos, pasta_cache=self.pasta)
        assert_geodataframe_equal(esperado, obtido)

    def test_saida_do_cache_indisponivel_preserva_o_resultado(self):
        pasta_indisponivel = self.pasta / "arquivo"
        pasta_indisponivel.touch()
        esperado = montar_malha_regional(self.malha, self.vinculos)
        obtido = montar_malha_regional(self.malha, self.vinculos, pasta_cache=pasta_indisponivel)
        assert_geodataframe_equal(esperado, obtido)
