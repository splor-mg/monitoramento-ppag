"""Nomes dos produtos na ordem em que aparecem no RIM."""

_SUFIXOS_PRODUTOS = {
    "rim_geral": "00_rim_geral.docx",
    "tabelas_global": "01_tab_01_04_global.xlsx",
    "tabelas_desempenho": "02_tab_05_06_desempenho.xlsx",
    "grafico_1": "03_graf_01_desempenho.png",
    "grafico_2": "04_graf_02_desempenho.png",
    "mapa_1": "05_map_01_regionalizacao.png",
    "tabelas_regionalizacao": "06_tab_07_08_regionalizacao.xlsx",
    "mapa_2": "07_map_02_regionalizacao.png",
    "mapa_3": "08_map_03_regionalizacao.png",
    "mapa_4": "09_map_04_regionalizacao.png",
    "mapa_5": "10_map_05_regionalizacao.png",
    "tabelas_imrs": "11_tab_09_11_imrs.xlsx",
    "mapa_6": "12_map_06_imrs.png",
    "mapa_7": "13_map_07_imrs.png",
    "tabela_pessoal": "15_tab_12_pessoal_auxilios.xlsx",
    "texto_rim": "16_texto_rim.md",
}


def nome_produto(ano, bimestre, componente):
    return f"{bimestre}bim_{ano}_{_SUFIXOS_PRODUTOS[componente]}"
