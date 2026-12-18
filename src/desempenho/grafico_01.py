"""Gráfico 1 — percentuais das ações válidas com programação no período."""

import pandas as pd

from src.desempenho.preparar_desempenho import INTERVALOS


def calcular_grafico_1(tabela_5):
    """Calcula os percentuais do Gráfico 1."""
    # Exclui Sem meta estabelecida e Total. Recalcula os percentuais usando
    # somente os quatro intervalos com programação, em cada dimensão.
    quantidades = tabela_5.set_index("intervalo_desempenho").loc[INTERVALOS[1:]]
    dados = pd.DataFrame(index=quantidades.index)
    for dimensao, rotulo in [("fisico", "Físico"), ("orcamentario", "Orçamentário")]:
        serie = quantidades[f"qtd_acoes_validas_{dimensao}"]
        dados[rotulo] = serie / serie.sum() if serie.sum() else float("nan")
    return dados
