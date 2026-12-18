"""Gráfico 2 — desempenho com programação, separado por IAG e dimensão."""

import pandas as pd

from src.desempenho.preparar_desempenho import INTERVALOS


CORES_GRAFICO_2 = {
    "Sem execução": "#e5813a",
    "Crítico": "#f8c226",
    "Satisfatório": "#74ac4b",
    "Subestimado": "#984b18",
}


def calcular_grafico_2(tabela_6):
    """Calcula os percentuais do Gráfico 2 por dimensão e grupo de IAG."""
    quantidades = tabela_6.set_index("intervalo_desempenho").loc[INTERVALOS[1:]]
    linhas = []
    nomes = []
    for grupo, rotulo in [("demais", "Demais Projetos\ne Atividades"), ("estrategicos", "Projetos\nEstratégicos")]:
        for dimensao, nome in [("fisico", "Físico"), ("orcamentario", "Orçamentário")]:
            # Cada combinação IAG/dimensão tem seu próprio denominador,
            # excluindo Sem meta estabelecida e a linha Total Geral.
            serie = quantidades[f"qtd_acoes_validas_{dimensao}_{grupo}"]
            linhas.append(serie / serie.sum() if serie.sum() else serie.astype(float) * float("nan"))
            nomes.append(f"{rotulo}\n{nome}")
    return pd.DataFrame(linhas, index=nomes)
