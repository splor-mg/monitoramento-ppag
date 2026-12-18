"""Consolidação da programação anual e da execução por Setor de Governo."""

import pandas as pd


TOTAL = "Despesa de Pessoal e Auxílios"


def gerar_tabela_12(programado, realizado):
    """Soma os valores em centavos e calcula os indicadores após a consolidação."""
    agrupado = pd.concat(
        [
            programado.groupby("setor_governo")["centavos"].sum().rename("programado_anual"),
            realizado.groupby("setor_governo")["centavos"].sum().rename("realizado"),
        ],
        axis=1,
    ).fillna(0).sort_index()

    total = agrupado.sum()
    if total["programado_anual"] != programado["centavos"].sum() or total["realizado"] != realizado["centavos"].sum():
        raise ValueError("Os valores por setor não fecham com as despesas elegíveis do QDD e do BO.")
    agrupado.loc[TOTAL] = total

    a = agrupado["programado_anual"]
    b = agrupado["realizado"]
    agrupado["analise_vertical"] = b / total["realizado"] if total["realizado"] else pd.NA
    agrupado["execucao"] = b / a.where(a.ne(0))
    agrupado["programado_anual"] = a / 100
    agrupado["realizado"] = b / 100
    return agrupado.reset_index()
