"""Redação da seção 2.5 do RIM a partir da Tabela 12."""

from src.exportacao.estilo import percentual
from src.pessoal.tabela_12 import TOTAL
from src.texto_rim.comum import Bloco, Periodo, fixo, lista_valores, molde, ranking, revisar


def analisar(tabela, ano, bimestre):
    periodo = Periodo(ano, bimestre)
    abertura = fixo("A-25", "inicio", ano=ano)
    if ano != 2026:
        # As listas de UOs do guia pertencem à edição de 2026.
        par = abertura.texto.split("\n\n")
        abertura = Bloco(abertura.id, abertura.ancora, "\n\n".join(
            p for p in par if not p.startswith(("Nesse aspecto", "Ademais, existem"))
        ), "F", alertas=("R10",))
    blocos = [abertura, fixo("T12.APRESENTA", "antes_T12"), fixo("T12.SETORES", "depois_T12")]
    detalhes = tabela.loc[tabela["setor_governo"].ne(TOTAL)]
    configuracao = (
        ("T12.PART", "analise_vertical", "lista_setor_part",
         {"ate_o_periodo_t12": f"em {ano}" if periodo.anual else f"até o {periodo.ordinal} bimestre"}),
        ("T12.TAXA", "execucao", "lista_setor_taxa",
         {"ano": ano, "fim_periodo": "até o final do exercício" if periodo.anual else "até o período analisado"}),
    )
    for id, valor, slot, opcoes in configuracao:
        itens = ranking(detalhes, "setor_governo", valor, 4)
        if itens.empty:
            blocos.append(revisar(id, "depois_T12", "R07"))
        else:
            blocos.append(Bloco(id, "depois_T12", molde(id, **opcoes, **{slot: lista_valores(itens, percentual)}), ramo="T12"))
    return blocos
