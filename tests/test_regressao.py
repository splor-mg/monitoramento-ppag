import hashlib
import json
import unittest
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import geopandas as gpd
import pandas as pd
from openpyxl import Workbook
from shapely.geometry import box

from src.desempenho.gerar import calcular_desempenho
from src.exportacao.execucao import publicar_rodada, registrar_fonte
from src.regionalizacao.cartografia import preparar_desenho
from tests.comparar_rodadas import comparar_rodadas


class TestDesempenho(unittest.TestCase):
    def test_graficos_excluem_acoes_sem_meta_dos_denominadores(self):
        acoes = pd.DataFrame({
            "iag": ["0", "0", "1", "1"],
            "valida_fisica": [True] * 4,
            "valida_orcamentaria": [True] * 4,
            "intervalo_fisico": ["Sem meta estabelecida", "Crítico", "Crítico", "Satisfatório"],
            "intervalo_orcamentario": ["Sem meta estabelecida", "Sem execução", "Satisfatório", "Satisfatório"],
        })
        tabelas, graficos = calcular_desempenho(acoes)
        tabela = tabelas["Tabela 5"].set_index("intervalo_desempenho")
        self.assertEqual(tabela.loc["Crítico", "percentual_acoes_validas_fisico"], 0.5)
        self.assertEqual(graficos[1].loc["Crítico", "Físico"], 2 / 3)
        self.assertEqual(graficos[2].iloc[0]["Crítico"], 1.0)
        self.assertNotIn("Sem meta estabelecida", graficos[1].index)


class TestCartografia(unittest.TestCase):
    def test_divisas_e_rotulos_preservam_geometria_e_numero_regional(self):
        municipios = gpd.GeoDataFrame(geometry=[box(0, 0, 2, 2), box(2, 0, 4, 2)], crs=5880)
        regioes = gpd.GeoDataFrame({"numero_regiao": [2, 1]}, geometry=municipios.geometry, crs=5880)
        desenho = preparar_desenho(municipios, regioes)
        self.assertEqual(desenho.divisas.to_wkb().tolist(), municipios.boundary.to_wkb().tolist())
        self.assertEqual(desenho.rotulos, {2: (1.0, 1.0), 1: (3.0, 1.0)})


class TestPublicacao(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.saidas = self.raiz / "outputs"
        self.memoria = self.raiz / "processed"
        self.fonte = self.raiz / "acoes.txt"
        self.fonte.write_text("programado|realizado\n20|10\n", encoding="utf-8")

    def abrir_rodada(self):
        return publicar_rodada(self.saidas, self.memoria, ano=2026, bimestre=1, blocos=("global",))

    def preencher(self, rodada, valor=20):
        registrar_fonte(self.fonte)
        registrar_fonte(self.fonte)
        livro = Workbook()
        livro.active["A1"] = valor
        livro.save(rodada.produtos / "global.xlsx")
        memoria = rodada.memorias / "global"
        memoria.mkdir()
        pd.DataFrame({"valor": [valor]}).to_parquet(memoria / "tabela_1.parquet")

    def test_publica_pacote_e_manifesto_e_so_entao_atualiza_copias(self):
        with warnings.catch_warnings(record=True) as avisos:
            with self.abrir_rodada() as rodada:
                self.preencher(rodada)
                warnings.warn("Diferença entre fontes no teste.")
                self.assertFalse(rodada.destino.exists())
                self.assertFalse((self.saidas / "global.xlsx").exists())
        manifesto = json.loads((rodada.destino / "manifesto.json").read_text(encoding="utf-8"))
        self.assertEqual(manifesto["estado"], "concluida")
        self.assertEqual(manifesto["bimestre"], 1)
        self.assertEqual(manifesto["avisos"], ["Diferença entre fontes no teste."])
        self.assertEqual(len(avisos), 1)
        self.assertEqual(len(manifesto["fontes"]), 1)
        self.assertEqual(manifesto["fontes"][0]["sha256"], hashlib.sha256(self.fonte.read_bytes()).hexdigest())
        self.assertEqual((self.saidas / "global.xlsx").read_bytes(), (rodada.destino / "produtos/global.xlsx").read_bytes())
        self.assertTrue((self.memoria / "global/tabela_1.parquet").is_file())

    def test_falha_ou_fonte_alterada_preservam_a_entrega_anterior(self):
        with self.abrir_rodada() as primeira:
            self.preencher(primeira)
        anterior = (self.saidas / "global.xlsx").read_bytes()

        with self.assertRaisesRegex(ValueError, "Rodada incompleta"):
            with self.abrir_rodada() as incompleta:
                (incompleta.produtos / "global.xlsx").write_bytes(b"arquivo parcial")

        with self.assertRaisesRegex(ValueError, "fonte mudou durante a rodada"):
            with self.abrir_rodada() as alterada:
                self.preencher(alterada, valor=25)
                self.fonte.write_text("mudou o dado", encoding="utf-8")

        self.assertEqual(list(primeira.destino.parent.iterdir()), [primeira.destino])
        self.assertEqual((self.saidas / "global.xlsx").read_bytes(), anterior)

    def test_copia_bloqueada_nao_desfaz_pacote_concluido(self):
        with patch("src.exportacao.execucao._atualizar_copias", return_value=["Excel aberto"]):
            with self.assertWarnsRegex(UserWarning, "atualização.* falharam"):
                with self.abrir_rodada() as rodada:
                    self.preencher(rodada)
        self.assertTrue((rodada.destino / "manifesto.json").is_file())
        self.assertTrue((rodada.destino / "produtos/global.xlsx").is_file())

    def test_retencao_preserva_outros_blocos_e_pacotes_marcados(self):
        with self.abrir_rodada() as preservada:
            self.preencher(preservada)
        (preservada.destino / "PRESERVAR").touch()
        with self.abrir_rodada() as anterior:
            self.preencher(anterior)
        with publicar_rodada(self.saidas, self.memoria, ano=2026, bimestre=1, blocos=("regionalizacao",)) as avulsa:
            for nome in ("regional.xlsx", *(f"mapa_{n}.png" for n in range(1, 6))):
                (avulsa.produtos / nome).write_bytes(b"produto")
            pasta = avulsa.memorias / "regionalizacao"
            pasta.mkdir()
            pd.DataFrame({"valor": [1]}).to_parquet(pasta / "tabela.parquet")
        with self.abrir_rodada() as atual:
            self.preencher(atual, valor=25)
            self.assertTrue(anterior.destino.is_dir())
        self.assertEqual(set(atual.destino.parent.iterdir()), {atual.destino, preservada.destino, avulsa.destino})
        self.assertTrue((atual.destino / "manifesto.json").is_file())

    def test_regressao_compara_valores_e_detecta_alteracao_em_planilha(self):
        with self.abrir_rodada() as anterior:
            self.preencher(anterior)
        (anterior.destino / "PRESERVAR").touch()
        with self.abrir_rodada() as igual:
            self.preencher(igual)
        comparar_rodadas(anterior.destino, igual.destino)

        with self.abrir_rodada() as diferente:
            self.preencher(diferente, valor=25)
        with self.assertRaisesRegex(AssertionError, "Produto diferente: global.xlsx"):
            comparar_rodadas(anterior.destino, diferente.destino)
