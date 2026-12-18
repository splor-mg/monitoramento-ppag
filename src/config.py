"""Configurações gerais do projeto."""

from pathlib import Path


PASTA_RAIZ = Path(__file__).resolve().parents[1]

PASTA_DADOS = PASTA_RAIZ / "data"
PASTA_SAIDAS = PASTA_RAIZ / "outputs"
N_MUNICIPIOS_MG = 853
MESES_BIMESTRAIS = ("Fev", "Abr", "Jun", "Ago", "Out", "Dez")


GRUPOS = (
    "Áreas Temáticas Finalísticas",
    "Áreas Temáticas de Apoio e Suporte",
    "Outros Poderes",
)

# Classificação do PPAG 2024–2027, conforme o parecer da ALMG sobre o PL 1496/2023.
# Os códigos são os da exportação do SIGPlan. A área 15 agrega Outros Poderes.
GRUPO_POR_AREA = {
    **dict.fromkeys(["02", "03", "04", "05", "06", "07", "09", "10", "11"], GRUPOS[0]),
    **dict.fromkeys(["01", "08", "12", "13", "14"], GRUPOS[1]),
    "15": GRUPOS[2],
}
