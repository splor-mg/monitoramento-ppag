"""Leitura, padronização e validação de dados do PPAG."""

import pandas as pd

from src.exportacao.execucao import registrar_fonte

COLUNAS_PERIODO = ("Ano Monitoramento", "Mês Inicial", "Mês Final")


def carregar_excel(caminho, **kwargs):
    """Lê o Excel com as opções de aba, cabeçalho e tipos do chamador."""
    registrar_fonte(caminho)
    return pd.read_excel(caminho, **kwargs)


def carregar_txt(caminho, **kwargs):
    """
    Carrega arquivos TXT delimitados por |.

    Tenta primeiro UTF-8 e, se a decodificação falhar, usa Windows-1252.
    O chamador pode pedir só as colunas que usa e manter códigos como texto.
    """
    registrar_fonte(caminho)
    try:
        return pd.read_csv(
            caminho,
            sep="|",
            encoding="utf-8",
            low_memory=False,
            **kwargs,
        )
    except UnicodeDecodeError:
        return pd.read_csv(
            caminho,
            sep="|",
            encoding="windows-1252",
            low_memory=False,
            **kwargs,
        )


def codigo_texto(serie):
    """Uniformiza identificadores de junção e sinaliza códigos em branco."""
    return serie.astype("string").str.strip().replace("", pd.NA)


def codigo_area_sigplan(serie):
    """Obtém o código de dois dígitos em grafias como 06 e 06AT06."""
    return serie.str.extract(r"^(\d{2})(?:AT\1)?$", expand=False)


def numero_decimal(serie):
    """Converte valores numéricos e textos decimais no formato brasileiro."""
    # Em valores como 1.234,56, o ponto separa milhares e a vírgula é decimal.
    # Células vazias ficam ausentes. Um texto financeiro inválido gera erro.
    texto = serie.astype("string").str.strip().replace("", pd.NA)
    com_virgula = texto.str.contains(",", na=False)
    texto.loc[com_virgula] = (
        texto.loc[com_virgula].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    )
    return pd.to_numeric(texto, errors="raise")


def validar_periodo_monitoramento(dados, caminho, ano, bimestre):
    """Confere se o arquivo cobre janeiro até o último mês do bimestre."""
    esperado = zip(COLUNAS_PERIODO, (ano, 1, 2 * bimestre), strict=True)
    for campo, valor in esperado:
        iguais = pd.to_numeric(dados[campo], errors="raise").eq(valor).fillna(False)
        if dados.empty or not iguais.all():
            raise ValueError(f"{caminho.name} não corresponde a {ano}, {bimestre}º bimestre ({campo}).")
