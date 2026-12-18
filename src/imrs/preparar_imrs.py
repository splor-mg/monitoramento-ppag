"""Bases do IMRS, recorte dos 50 municípios e rateio territorial."""

import numpy as np
import pandas as pd

from src.config import GRUPOS, N_MUNICIPIOS_MG, PASTA_DADOS
from src.preparar import carregar_excel, codigo_texto, numero_decimal


N_MUNICIPIOS_IMRS = 50
COD_IBGE = "codigo_ibge"
COD_REGIAO = "codigo_regiao_intermediaria"
CHAVES_AREA = ["grupo_area_tematica", "area_tematica"]


# O recorte de 2024 usado no RIM de 2026 (1º e 2º bimestres) seleciona
# Presidente Olegário entre os três municípios com IMRS 0,225 no corte.
DESEMPATE_IMRS_RIM = {2024: "3153400"}

def _ler_imrs(caminho, ano_imrs):
    """Lê o índice municipal da edição usada para definir o recorte."""
    # Filtra a aba Geral pelo ano da edição e conserva IBGE7 e o índice. A
    # seleção dos 50 menores valores é feita depois nesta preparação.
    coluna_indice = "Índice Mineiro de Responsabilidade Social (imrs)"
    dados = carregar_excel(caminho, sheet_name="Geral", usecols=["Ano", "IBGE7", coluna_indice], dtype="string")
    anos = pd.to_numeric(dados["Ano"], errors="raise")
    edicao = dados.loc[anos.eq(ano_imrs), ["IBGE7", coluna_indice]].rename(
        columns={"IBGE7": "codigo_ibge", coluna_indice: "imrs"}
    )
    if edicao.empty:
        raise ValueError(f"A edição {ano_imrs} do IMRS não consta em {caminho.name}.")
    edicao["imrs"] = numero_decimal(edicao["imrs"])
    if ano_imrs in DESEMPATE_IMRS_RIM:
        edicao["prioridade_desempate"] = edicao["codigo_ibge"].ne(DESEMPATE_IMRS_RIM[ano_imrs])
    return edicao


def _padronizar_areas(planejamento, monitoramento):
    """Usa uma denominação por código de área nas duas fontes do SIGPlan."""
    chaves = ["codigo_area", "area_tematica"]
    nomes_plan = planejamento[chaves].dropna().drop_duplicates()
    nomes_mon = monitoramento[chaves].dropna().drop_duplicates()
    if nomes_plan["codigo_area"].duplicated().any() or nomes_mon["codigo_area"].duplicated().any():
        raise ValueError("Há mais de uma denominação para o mesmo código de área em uma base.")

    # O nome do planejamento tem prioridade quando a diferença é de grafia.
    # Se só houver nome no monitoramento, usa esse nome nas duas bases.
    nomes = pd.concat([nomes_plan, nomes_mon]).drop_duplicates("codigo_area").set_index("codigo_area")
    for base in (planejamento, monitoramento):
        base["area_tematica"] = base["codigo_area"].map(nomes["area_tematica"])


def preparar_bases_imrs(territoriais, ano_imrs):
    """Adapta as bases territoriais e acrescenta a edição do índice."""
    # A padronização substitui a coluna de nomes somente nestas cópias.
    planejamento = territoriais.planejamento.copy(deep=False)
    monitoramento = territoriais.monitoramento.copy(deep=False)
    _padronizar_areas(planejamento, monitoramento)
    externas = PASTA_DADOS / "raw" / "externas"
    imrs = _ler_imrs(externas / "IMRS-consulta-indicadores.xlsx", ano_imrs)
    return planejamento, monitoramento, territoriais.populacao, imrs


def classificar_areas(base):
    """Confere o vínculo entre cada Área Temática e seu grupo antes do rateio."""
    # A preparação associa o código da Área Temática a um grupo do PPAG e
    # padroniza a denominação entre planejamento e monitoramento. Aqui, limpa
    # os espaços nas duas chaves e trata textos vazios como dados ausentes.
    dados = base.copy()
    for coluna in CHAVES_AREA:
        dados[coluna] = dados[coluna].astype("string").str.strip().replace("", pd.NA)

    # Quando o registro já pertence a Outros Poderes e a área está vazia,
    # preenche a área com Outros Poderes para incluí-la no agrupamento.
    outros_poderes = dados["grupo_area_tematica"].eq("Outros Poderes").fillna(False)
    sem_area = dados["area_tematica"].isna()
    dados.loc[outros_poderes & sem_area, "area_tematica"] = "Outros Poderes"
    # Interrompe se sobrar área em branco ou se o grupo estiver fora da lista.
    # Assim, nenhum valor fica fora dos subtotais por falta de classificação.
    if not dados["grupo_area_tematica"].isin(GRUPOS).all() or dados["area_tematica"].isna().any():
        raise ValueError("Há registros sem classificação válida de área temática e grupo.")
    return dados


def selecionar_menores_imrs(df, coluna="imrs"):
    """Ordena uma edição do IMRS e retorna os 50 municípios do recorte."""
    # Converte o índice em número para que a ordenação use o valor do IMRS.
    dados = df.copy()
    dados[COD_IBGE] = codigo_texto(dados[COD_IBGE])
    dados[coluna] = pd.to_numeric(dados[coluna], errors="raise")
    # Exige um índice finito por código IBGE e pelo menos 50 registros válidos.
    if dados[COD_IBGE].isna().any() or dados[COD_IBGE].duplicated().any():
        raise ValueError("A edição do IMRS contém código IBGE ausente ou duplicado.")
    indices = dados[coluna].to_numpy(dtype=float, na_value=np.nan)
    if len(dados) < N_MUNICIPIOS_IMRS or not np.isfinite(indices).all():
        raise ValueError("A edição do IMRS precisa ter índices válidos para o recorte.")

    # Ordena do menor IMRS para o maior. Em empate, usa primeiro a prioridade
    # da edição, quando definida, e depois o código IBGE crescente. A saída
    # corresponde à lista imrs_2024_50 da referência quando a edição é 2024.
    dados["prioridade_desempate"] = dados.get("prioridade_desempate", False)
    ordem = [coluna, "prioridade_desempate", COD_IBGE]
    return dados.sort_values(ordem).head(N_MUNICIPIOS_IMRS).drop(columns="prioridade_desempate")


def calcular_pesos_populacionais(populacao, recorte):
    """Retorna a referência de MG e o recorte com os dois pesos municipais."""
    referencia = populacao[[COD_IBGE, "municipio", COD_REGIAO, "populacao"]].copy()
    for coluna in [COD_IBGE, "municipio", COD_REGIAO]:
        referencia[coluna] = codigo_texto(referencia[coluna])
    referencia["populacao"] = pd.to_numeric(referencia["populacao"], errors="raise")

    # Os denominadores usam todos os municípios, inclusive os fora do recorte.
    codigos_mg = referencia[COD_IBGE].str.fullmatch(r"31\d{5}", na=False)
    codigos_duplicados = referencia[COD_IBGE].duplicated().any()
    if len(referencia) != N_MUNICIPIOS_MG or not codigos_mg.all() or codigos_duplicados:
        raise ValueError("A população deve conter uma linha por município dos 853 de Minas Gerais.")
    if referencia[["municipio", COD_REGIAO]].isna().any().any():
        raise ValueError("Há municípios sem nome ou sem região intermediária.")
    habitantes = referencia["populacao"].to_numpy(dtype=float, na_value=np.nan)
    if not (np.isfinite(habitantes) & (habitantes > 0)).all():
        raise ValueError("A população de cada município deve ser positiva e finita.")

    # Equivale a % pop. Reginte e % pop Estado da aba pop_2025_ibge.
    # O transform repete o total populacional da Região Intermediária em cada
    # município da região. A população municipal é dividida por esse total e
    # pela população total de MG para obter os dois pesos, respectivamente.
    populacao_regiao = referencia.groupby(COD_REGIAO)["populacao"].transform("sum")
    populacao_mg = referencia["populacao"].sum()
    referencia["peso_municipio_regiao"] = referencia["populacao"].div(populacao_regiao)
    referencia["peso_municipio_mg"] = referencia["populacao"].div(populacao_mg)

    # Busca os 50 municípios e seus pesos por código IBGE, preservando o recorte.
    if len(recorte) != N_MUNICIPIOS_IMRS or not recorte[COD_IBGE].isin(referencia[COD_IBGE]).all():
        raise ValueError("O recorte precisa conter 50 municípios presentes na referência populacional.")
    municipios = recorte[[COD_IBGE]].merge(referencia, on=COD_IBGE, validate="one_to_one")
    return referencia, municipios


def calcular_valores_imrs(df, coluna_valor, referencia, municipios):
    """Calcula a parcela do valor de cada localizador apropriada ao recorte."""
    # valor guarda a Previsão Orçamentária ou a Despesa Realizada Total antes
    # do rateio. Uma célula financeira vazia entra como zero. A Tabela 11
    # usa esse valor para aplicar os pesos individuais de cada município.
    dados = df.copy()
    for coluna in ["tipo_localizador", COD_IBGE, COD_REGIAO]:
        dados[coluna] = codigo_texto(dados[coluna])
    dados["valor"] = pd.to_numeric(dados[coluna_valor], errors="raise").fillna(0).astype(float)
    if not np.isfinite(dados["valor"]).all():
        raise ValueError(f"A coluna {coluna_valor} contém valor financeiro infinito.")

    # Valida os localizadores antes do rateio. Um código válido fora do recorte
    # pode apropriar zero. Um código desconhecido indica falha na preparação.
    municipal = dados["tipo_localizador"].eq("municipal").fillna(False)
    regional = dados["tipo_localizador"].eq("regional").fillna(False)
    estadual = dados["tipo_localizador"].eq("estadual").fillna(False)
    if not (municipal | regional | estadual).all():
        raise ValueError("Há registros com tipo de localizador inválido ou ausente.")
    if not dados.loc[municipal, COD_IBGE].isin(referencia[COD_IBGE]).all():
        raise ValueError("Há localizador municipal sem código IBGE válido de Minas Gerais.")
    if not dados.loc[regional, COD_REGIAO].isin(referencia[COD_REGIAO]).all():
        raise ValueError("Há localizador regional sem código válido de região intermediária.")

    # Para localizador municipal, usa peso 1 se o código IBGE estiver na lista
    # dos 50 menores IMRS e peso 0 para os demais.
    peso = pd.Series(0.0, index=dados.index)
    peso.loc[municipal] = dados.loc[municipal, COD_IBGE].isin(municipios[COD_IBGE]).astype(float)

    # Para localizador regional, usa a participação dos municípios do recorte
    # na população da Região Intermediária. A soma dos pesos individuais dá
    # essa proporção. Regiões sem município no recorte recebem peso zero.
    pesos_regiao = municipios.groupby(COD_REGIAO)["peso_municipio_regiao"].sum()
    peso.loc[regional] = dados.loc[regional, COD_REGIAO].map(pesos_regiao).fillna(0)

    # Para localizador estadual, usa a população dos 50 municípios dividida
    # pela população de MG, equivalente à soma dos seus pesos estaduais.
    # valor_imrs é valor vezes o peso e corresponde a Proporcional Reginte IMRS
    # na referência. As Tabelas 9 e 10 somam essa coluna.
    peso.loc[estadual] = municipios["peso_municipio_mg"].sum()
    dados["valor_imrs"] = dados["valor"].mul(peso)
    return dados
