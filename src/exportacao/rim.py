"""Monta o corpo analítico do RIM a partir dos produtos da mesma rodada."""

from collections import defaultdict
from itertools import chain

import pandas as pd

from src.exportacao.estilo import ELABORACAO, FONTE, FONTE_PESSOAL
from src.exportacao.layout_word import atualizar_sumario, inserir_sumario, novo_documento
from src.exportacao.nomes import nome_produto
from src.exportacao.word import (
    _tabela, escrever_blocos, inserir_imagem, inserir_notas, inserir_quadro_imrs,
)
from src.imrs.gerar import montar_quadros
from src.pessoal.tabela_12 import TOTAL
from src.texto_rim.analise import (
    DEMONSTRATIVOS, analisar_demonstrativo, escrever_markdown, nomes_memorias, tabelas_da_secao,
)
from src.texto_rim.comum import Bloco, Periodo, fixo, molde


ORDEM_COMPONENTES = {
    "global": ("T1", "T2", "T3", "T4"),
    "desempenho": ("T5", "G1", "T6", "G2"),
    "regionalizacao": ("M1", "T7", "M2", "M3", "T8", "M4", "M5"),
    "imrs": ("T9", "T10", "T11", "M6", "M7"),
    "pessoal": ("T12",),
}

TITULOS = {
    "T1": "Programação e execução por tipo de orçamento",
    "T2": "Programação e execução por tipo de acompanhamento de ação",
    "T3": "Programação e execução por área temática",
    "T4": "Programação e execução por função",
    "T5": "Ações válidas por intervalo de desempenho físico e orçamentário",
    "T6": "Ações válidas por intervalo de desempenho e IAG",
    "T7": "Valor global programado e executado por região intermediária",
    "T8": "Gasto per capita programado e executado por região intermediária",
    "T9": "Recursos programados e aplicados por programa nos municípios do IMRS",
    "T10": "Recursos aplicados por área temática nos municípios do IMRS",
    "T11": "Recursos programados e aplicados por município do recorte do IMRS",
    "T12": "Programação e execução da despesa de Pessoal e Auxílios por Setor de Governo",
    "G1": "Ações com programação por intervalo de desempenho",
    "G2": "Ações com programação por intervalo de desempenho e IAG",
    "M1": "Regiões Geográficas Intermediárias de Minas Gerais – IBGE",
    "M2": "Gasto Global Programado por Região Geográfica Intermediária",
    "M3": "Gasto Global Executado por Região Geográfica Intermediária",
    "M4": "Gasto Global Programado Per Capita por Região Geográfica Intermediária",
    "M5": "Gasto Global Executado Per Capita por Região Geográfica Intermediária",
    "M6": "Valor Global Programado nos Municípios Classificados nas Cinquenta Piores Posições do IMRS",
    "M7": "Valor Global Executado nos Municípios Classificados nas Cinquenta Últimas Posições do IMRS",
}

GRUPOS_IAG = {"demais": "Demais projetos", "estrategicos": "Projetos estratégicos"}


def _carregar_memorias(rodada, secao):
    dados = {}
    for nome in nomes_memorias(secao):
        arquivos = list((rodada.memorias / secao).rglob(f"{nome}.parquet"))
        if len(arquivos) != 1:
            raise ValueError(f"Esperava uma memória {nome} em {secao}, encontrei {len(arquivos)}.")
        dados[nome] = pd.read_parquet(arquivos[0])
    return dados


def _esquema_tabela(numero, periodo):
    ano, janela = periodo.ano, periodo.janela_curta
    if numero <= 4:
        rotulo, coluna = (
            ("Tipo de orçamento", "tipo_orcamento"),
            ("Tipo de acompanhamento", "tipo_acompanhamento"),
            ("Área temática", "area_tematica"),
            ("Função", "funcao"),
        )[numero - 1]
        programado_periodo = "LOA + Créditos" if periodo.anual else f"Programado {janela}"
        return (
            (coluna, rotulo, None, 27),
            ("programado_anual", f"Programado PPAG {ano} (A)", "moeda", 15),
            ("programado_periodo", f"{programado_periodo} (B)", "moeda", 15),
            ("realizado", f"Realizado {janela} (C)", "moeda", 15),
            ("analise_vertical", "Análise vertical (D)", "percentual", 10),
            ("execucao_anual", "C/A", "percentual", 9),
            ("execucao_periodo", "C/B", "percentual", 9),
        )
    if numero in (5, 6):
        colunas = [("intervalo_desempenho", "Intervalo de desempenho", None, 25)]
        grupos = ("",) if numero == 5 else tuple(GRUPOS_IAG)
        for grupo in grupos:
            sufixo = "_" + grupo if grupo else ""
            linha = GRUPOS_IAG[grupo] + "\n" if grupo else ""
            for dimensao, rotulo in (("fisico", "Físico"), ("orcamentario", "Orç.")):
                colunas.extend((
                    (f"qtd_acoes_validas_{dimensao}{sufixo}", f"{linha}{rotulo} qtd.", "inteiro", 9),
                    (f"percentual_acoes_validas_{dimensao}{sufixo}", f"{linha}{rotulo} %", "percentual", 9),
                ))
        return colunas
    if numero == 12:
        return (
            ("setor_governo", "Setor de Governo", None, 45),
            ("programado_anual", f"Programado PPAG {ano} (A)", "moeda", 20),
            ("realizado", f"Realizado {janela} (B)", "moeda", 17),
            ("analise_vertical", "Análise vertical (C)", "percentual", 11),
            ("execucao", "B/A", "percentual", 9),
        )
    sufixo = "_per_capita" if numero == 8 else ""
    return (
        ("regiao_intermediaria", "Região Geográfica Intermediária", None, 38),
        (f"programado{sufixo}", f"Programado PPAG {ano} (A)", "moeda", 20),
        (f"executado{sufixo}", f"Executado {janela} (B)", "moeda", 20),
        ("execucao", "B/A", "percentual", 9),
        ("analise_vertical", "Análise vertical (C)", "percentual", 13),
    )


def _inserir_tabela(doc, numero, dados, quadros_imrs, periodo):
    if 9 <= numero <= 11:
        inserir_quadro_imrs(doc, numero, quadros_imrs[f"Tabela {numero}"])
        return
    colunas, cabecalhos, formatos, larguras = zip(*_esquema_tabela(numero, periodo), strict=True)
    linhas = []
    for valores in dados.loc[:, list(colunas)].itertuples(index=False, name=None):
        rotulo = str(valores[0])
        tipo = "total" if rotulo.startswith(("Total", "Subtotal")) or rotulo == TOTAL else "dado"
        linhas.append((tipo, valores))
    _tabela(doc, cabecalhos, larguras, linhas, formatos)
    inserir_notas(doc, FONTE_PESSOAL if numero == 12 else FONTE, ELABORACAO)


def _inserir_secao(doc, secao, tabelas, blocos, periodo, produtos):
    por_ancora = defaultdict(list)
    for bloco in blocos:
        por_ancora[bloco.ancora].append(bloco)
    escrever_blocos(doc, por_ancora.pop("inicio", ()))
    quadros_imrs = montar_quadros(tabelas, periodo.ano, periodo.bimestre) if secao == "imrs" else {}
    rotulos = {"T": "Tabela", "G": "Gráfico", "M": "Mapa"}
    legenda = str(periodo.ano) if periodo.anual else f"{periodo.bimestre}º bimestre de {periodo.ano}"
    for id in ORDEM_COMPONENTES[secao]:
        escrever_blocos(doc, por_ancora.pop(f"antes_{id}", ()))
        especie, numero = id[0], int(id[1:])
        titulo = f"{rotulos[especie]} {numero} – {TITULOS[id]}"
        if especie != "M":
            titulo += f" – {legenda}"
        elif numero != 1:
            periodo_mapa = str(periodo.ano)
            if numero in (3, 5, 7) and not periodo.anual:
                de = " de" if numero == 7 else ""
                periodo_mapa = f"{periodo.ordinal} Bimestre{de} {periodo.ano}"
            titulo += f" – Minas Gerais – {periodo_mapa}"
        if especie == "T":
            doc.add_paragraph(titulo, style="RIM Legenda")
            _inserir_tabela(doc, numero, tabelas[f"Tabela {numero}"], quadros_imrs, periodo)
        else:
            chave = f"grafico_{numero}" if especie == "G" else f"mapa_{numero}"
            caminho = produtos / nome_produto(periodo.ano, periodo.bimestre, chave)
            fonte = FONTE if especie == "G" else "Fonte: SIGPlan e Instituto Brasileiro de Geografia e Estatística (IBGE)."
            inserir_imagem(doc, caminho, titulo, fonte, ELABORACAO)
        escrever_blocos(doc, por_ancora.pop(f"depois_{id}", ()))
    if por_ancora:
        raise ValueError(f"Há texto da seção {secao} sem posição no Word: {', '.join(por_ancora)}.")


def montar_rim(ano, bimestre, rodada):
    """Exporta o Word consolidado e a redação em Markdown antes da publicação."""
    periodo = Periodo(ano, bimestre)
    if ano == 2026:
        introducao = fixo("A-INTRO", "inicio")
        titulo_2 = fixo("A-TITULO2", "inicio", ano=ano)
    else:
        texto = "\n\n".join(molde("A-INTRO").split("\n\n")[:2])
        introducao = Bloco("A-INTRO", "inicio", texto, "F", alertas=("INTRO_LEGISLACAO",))
        titulo_2 = Bloco("A-TITULO2", "inicio", f"# 2 ANÁLISE CONSOLIDADA DA EXECUÇÃO DO PPAG, EXERCÍCIO {ano}", "P")
    doc, posicao_sumario = novo_documento(periodo)
    abertura = [introducao, titulo_2]
    if periodo.anual:
        abertura.append(Bloco("FECHAMENTO", "inicio", "", alertas=("R06",)))
    escrever_blocos(doc, abertura)
    secoes = []
    for secao in DEMONSTRATIVOS:
        dados = _carregar_memorias(rodada, secao)
        blocos = analisar_demonstrativo(secao, dados, ano, bimestre)
        _inserir_secao(doc, secao, tabelas_da_secao(secao, dados), blocos, periodo, rodada.produtos)
        secoes.append(blocos)
    inserir_sumario(doc, posicao_sumario)
    word = rodada.produtos / nome_produto(ano, bimestre, "rim_geral")
    doc.save(word)
    atualizar_sumario(word)
    escrever_markdown(chain([introducao, titulo_2], *secoes), periodo,
                       rodada.produtos / nome_produto(ano, bimestre, "texto_rim"))
