import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from src.regionalizacao.preparar_regionalizacao import CODIGO, NOME, preparar_bases_regionalizacao
from src.regionalizacao.texto import _ler_mapas


class TextoRegionalizacaoTest(unittest.TestCase):
    def test_minimos_e_maximos_na_mesma_regiao(self):
        dados = pd.DataFrame({NOME: ["Uberaba", "Belo Horizonte"], "programado": [10, 50], "executado": [5, 40]})
        for mapas, rotulo, plural in (((2, 3), "global", "globais"), ((4, 5), "per capita", "per capita")):
            with self.subTest(mapas=mapas):
                media, minimo, maximo = _ler_mapas(dados, "programado", "executado", mapas, rotulo, plural)
                self.assertIn(f"valor {rotulo}", media.texto)
                self.assertIn(f"maiores valores {plural},", maximo.texto)
                self.assertEqual(minimo.texto.count("Uberaba"), 1)
                self.assertEqual(maximo.texto.count("Belo Horizonte"), 1)
                self.assertIn("R$ 10,00", minimo.texto)
                self.assertIn("R$ 5,00", minimo.texto)

    def test_minimos_e_maximos_em_regioes_diferentes(self):
        dados = pd.DataFrame({NOME: ["Uberaba", "Varginha"], "programado": [10, 50], "executado": [40, 5]})
        _, minimo, maximo = _ler_mapas(dados, "programado", "executado", (2, 3), "global", "globais")
        self.assertEqual(minimo.ramo, "M23.MIN.DIF")
        self.assertEqual(maximo.ramo, "M23.MAX.DIF")
        self.assertIn("Uberaba (R$ 10,00, Mapa 2)", minimo.texto)
        self.assertIn("Varginha (R$ 5,00, Mapa 3)", minimo.texto)
        self.assertIn("Varginha (R$ 50,00, Mapa 2)", maximo.texto)
        self.assertIn("Uberaba (R$ 40,00, Mapa 3)", maximo.texto)

    def test_grafia_normalizada_na_base_regional(self):
        codigos = [str(n) for n in range(1, 14)]
        nomes = ["Região Intermediária de Juíz de Fora", *(f"Região {n}" for n in range(2, 14))]
        bases = SimpleNamespace(
            planejamento=pd.DataFrame(), monitoramento=pd.DataFrame(),
            nomes_regioes=pd.DataFrame({CODIGO: codigos, NOME: nomes}),
            populacao=pd.DataFrame({CODIGO: codigos, "codigo_ibge": codigos, "populacao": [1] * 13}),
        )
        with patch("src.regionalizacao.preparar_regionalizacao.N_MUNICIPIOS_MG", 13), patch(
            "src.regionalizacao.preparar_regionalizacao.POPULACAO_MG_ESPERADA", 13,
        ):
            _, _, populacao = preparar_bases_regionalizacao(bases)
        self.assertEqual(populacao.loc[0, NOME], "Região Intermediária de Juiz de Fora")
        self.assertFalse(populacao[NOME].str.contains("Juíz").any())
