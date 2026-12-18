"""Mapa 6 do RIM, programação anual nos municípios do IMRS."""

from src.exportacao.nomes import nome_produto
from src.imrs.cartografia import desenhar_mapa


def gerar_mapa_06(malha, ano, bimestre, saida):
    """Gera o PNG a partir da malha já associada aos valores municipais."""
    destino = saida / nome_produto(ano, bimestre, "mapa_6")
    desenhar_mapa(malha, "programado", ('#f5d4d0', '#a44b44'), destino)
    return destino
