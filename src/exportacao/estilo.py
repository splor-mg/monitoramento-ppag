"""Cores, créditos e formatação numérica dos relatórios do RIM."""

AZUL = "1F4E78"
AZUL_CLARO = "DDEBF7"
FONTE = "Fonte: Sistema de Informações Gerenciais e de Planejamento (SIGPlan)."
FONTE_PESSOAL = "Fonte: QDD Fiscal, BO/SIAFI e SIGPlan."
ELABORACAO = "Elaboração: Superintendência Central de Planejamento e Orçamento (SCPO)."
NOTA_PODERES = "Outros Poderes reúne os programas sem vinculação às áreas temáticas do Executivo."

# Os quadros do IMRS têm a mesma ordem de colunas no Excel e no Word.
# A coluna IBGE da Tabela 11 é retirada apenas na versão impressa.
FORMATOS_COLUNAS_RIM = {
    "Tabela 9": (None, None, "moeda", "moeda"),
    "Tabela 10": (None, "moeda", "moeda", "percentual", "percentual", "percentual"),
    "Tabela 11": (None, None, "moeda", "moeda"),
    "Tabela 12": (None, "moeda", "moeda", "percentual", "percentual"),
}


def numero_br(valor, casas=2):
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def reais(valor):
    return f"R$ {numero_br(valor)}"


def percentual(valor):
    return f"{numero_br(valor * 100)}%"
