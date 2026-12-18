"""Mapa 7 do RIM, execução acumulada nos municípios do IMRS."""

from src.exportacao.nomes import nome_produto
from src.imrs.cartografia import desenhar_mapa


def gerar_mapa_07(malha, ano, bimestre, saida):
    """Gera o PNG a partir da malha já associada aos valores municipais."""
    destino = saida / nome_produto(ano, bimestre, "mapa_7")
    desenhar_mapa(malha, "realizado", ('#b6e5e0', '#236a68'), destino)
    return destino
