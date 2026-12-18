"""Entradas de cada seção, compartilhadas pela exportação avulsa e pelo RIM."""

from importlib import import_module

from src.texto_rim.comum import texto_com_alertas


DEMONSTRATIVOS = {
    "global": ("execucao_global", (1, 2, 3, 4), ("acoes",)),
    "desempenho": ("desempenho", (5, 6), ("acoes", "grafico_1", "grafico_2")),
    "regionalizacao": ("regionalizacao", (7, 8), ()),
    "imrs": ("imrs", (9, 10, 11), ("planejado", "monitorado", "referencia")),
    "pessoal": ("pessoal", (12,), ()),
}


def nomes_memorias(bloco):
    _, numeros, extras = DEMONSTRATIVOS[bloco]
    return (*(f"tabela_{n}" for n in numeros), *extras)


def tabelas_da_secao(bloco, dados):
    _, numeros, _ = DEMONSTRATIVOS[bloco]
    return {f"Tabela {n}": dados[f"tabela_{n}"] for n in numeros}


def analisar_demonstrativo(bloco, dados, ano, bimestre):
    modulo, _, _ = DEMONSTRATIVOS[bloco]
    analisar = import_module(f"src.{modulo}.texto").analisar
    tabelas = tabelas_da_secao(bloco, dados)
    if bloco == "imrs":
        return analisar(tabelas, dados, ano, bimestre, incluir_mapas=True)
    if bloco == "global":
        return analisar(tabelas, dados["acoes"], ano, bimestre)
    if bloco == "desempenho":
        graficos = {n: dados[f"grafico_{n}"].set_index(dados[f"grafico_{n}"].columns[0]) for n in (1, 2)}
        return analisar(tabelas, graficos, dados["acoes"], ano, bimestre)
    if bloco == "pessoal":
        return analisar(tabelas["Tabela 12"], ano, bimestre)
    return analisar(tabelas, ano, bimestre)


def escrever_markdown(blocos, periodo, caminho):
    titulo = str(periodo.ano) if periodo.anual else f"{periodo.bimestre}º bimestre de {periodo.ano}"
    linhas = [f"# Texto do RIM Geral — {titulo}"]
    if periodo.anual:
        linhas.append("**[REVISAR: R06] Conferir os cabeçalhos do fechamento anual na edição de referência.**")
    for bloco in blocos:
        ramo = f", {bloco.ramo}" if bloco.ramo else ""
        linhas.append(f"<!-- {bloco.id}, {bloco.ancora}{ramo} -->")
        texto = texto_com_alertas(bloco)
        for codigo in bloco.alertas:
            texto = texto.replace(f"[REVISAR: {codigo}]", f"**[REVISAR: {codigo}]**")
        linhas.append(texto)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("\n\n".join(linhas) + "\n", encoding="utf-8")
