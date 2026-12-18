"""Tabela 1 — Programado e Realizado por tipo de orçamento."""

from .calculos import agregar, finalizar_tabela


def gerar_tabela_1(acoes):
    # Reúne os valores das ações em Orçamento Fiscal e Investimento das Empresas.
    detalhes = agregar(acoes, ["tipo_orcamento"])
    return finalizar_tabela(detalhes, "tipo_orcamento")
