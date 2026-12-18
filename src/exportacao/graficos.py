"""Renderiza os gráficos de colunas do RIM a partir de dados calculados."""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter


def desenhar_colunas(dados, caminho, *, cores_por_serie=None):
    """Exporta colunas agrupadas, recebendo percentuais em frações."""
    figura = Figure(figsize=(10, 5), dpi=180, layout="constrained")
    eixo = figura.subplots()
    largura = 0.8 / len(dados.columns)
    posicoes = np.arange(len(dados))
    cores_padrao = ("#205580", "#8dbbd9", "#b4753d", "#5e9277")
    for numero, coluna in enumerate(dados.columns):
        cor = cores_padrao[numero] if cores_por_serie is None else cores_por_serie[coluna]
        valores = dados[coluna].to_numpy(dtype=float, na_value=np.nan)
        barras = eixo.bar(posicoes + (numero - (len(dados.columns) - 1) / 2) * largura,
                          valores, largura, label=coluna, color=cor)
        # Rótulos usam duas casas apenas na apresentação. Percentuais ausentes
        # aparecem sem barra e sem rótulo, preservando o denominador inexistente.
        eixo.bar_label(barras, labels=[f"{v:.2%}".replace(".", ",") if np.isfinite(v) else "" for v in valores],
                       fontsize=8, padding=3)
    eixo.set_xticks(posicoes, dados.index)
    eixo.yaxis.set_major_formatter(PercentFormatter(1))
    eixo.set_ylim(0, 1.12)
    eixo.spines[["top", "right"]].set_visible(False)
    eixo.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=len(dados.columns))
    caminho.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(caminho)
    return caminho
