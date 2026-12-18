"""Formata as tabelas, o texto e as imagens do RIM em Word."""

import pandas as pd
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Twips

from src.exportacao.estilo import (
    ELABORACAO, FONTE, FORMATOS_COLUNAS_RIM, NOTA_PODERES, numero_br, percentual,
)
from src.exportacao.layout_word import BLUE, BLUE_L, LARGURA_UTIL, inserir_titulo, xml
from src.texto_rim.comum import texto_com_alertas


MARGEM_CELULA = 64  # twips em cada lado, cerca de 3,2 pt
# Avanços em milésimos de em de Arial e Arial Bold. Os dois têm dígitos tabulares.
AVANCOS_NUMERICOS = {".": 278, ",": 278, "-": 333, "–": 556, "%": 889}


def _texto_celula(valor, formato):
    if pd.isna(valor):
        return ""
    if formato == "percentual":
        return percentual(valor)
    if formato == "inteiro":
        return str(int(valor))
    if formato == "moeda":
        return numero_br(valor) if valor else "–"
    return str(valor)


def _largura_numero(texto, tamanho):
    # Converte o avanço da fonte em twips e reserva espaço para as margens.
    avancos = sum(AVANCOS_NUMERICOS.get(c, 556) for c in texto)
    return round(avancos * tamanho / 50) + 2 * MARGEM_CELULA + 20


def _larguras_tabela(proporcoes, linhas, tamanho_numero):
    minimos = [0] * len(proporcoes)
    for _, dados in linhas:
        for i, (texto, numerico) in enumerate(dados):
            if numerico:
                minimos[i] = max(minimos[i], _largura_numero(texto, tamanho_numero))
    pesos = proporcoes
    disponivel = LARGURA_UTIL - sum(minimos)
    if disponivel > 0:
        total = sum(proporcoes)
        pesos = [max(LARGURA_UTIL * p / total - minimo, 0) for p, minimo in zip(proporcoes, minimos, strict=True)]
    else:
        # Se o conjunto de números não couber na largura útil, o Word ajusta
        # apenas os números das células cuja largura ainda for insuficiente.
        minimos = [0] * len(proporcoes)
        disponivel = LARGURA_UTIL
    total = sum(pesos)
    limite, acumulado = 0, 0
    larguras = []
    for peso, minimo in zip(pesos, minimos, strict=True):
        acumulado += minimo + disponivel * peso / total
        proximo = round(acumulado)
        larguras.append(proximo - limite)
        limite = proximo
    return larguras


def _tabela(doc, cabecalho, larguras, linhas, formatos):
    linhas_formatadas = []
    for tipo, valores in linhas:
        dados = []
        for i, valor in enumerate(valores[:1] if tipo == "grupo" else valores):
            formato = formatos[i] if tipo != "grupo" else None
            texto = _texto_celula(valor, formato)
            dados.append((texto, bool(texto) and (bool(formato) or texto.isdecimal())))
        linhas_formatadas.append((tipo, dados))
    # As tabelas com três valores monetários precisam preservar a largura dos rótulos.
    tamanho_numero = 8.5 if formatos.count("moeda") == 3 else 9
    larguras = _larguras_tabela(larguras, linhas_formatadas, tamanho_numero)
    tabela = doc.add_table(rows=1, cols=len(cabecalho))
    tabela.autofit = False
    props = tabela._tbl.tblPr
    props.find(qn("w:tblW")).attrib.update({qn("w:type"): "dxa", qn("w:w"): str(LARGURA_UTIL)})
    bordas = xml("tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if lado in ("left", "right", "insideV"):
            bordas.append(xml(lado, val="nil"))
        else:
            bordas.append(xml(lado, val="single", sz=4 if lado == "insideH" else 8,
                               color="BFBFBF" if lado == "insideH" else BLUE))
    props.insert_element_before(bordas, "w:tblLayout")
    margens = xml("tblCellMar")
    for lado in ("left", "right"):
        margens.append(xml(lado, type="dxa", w=MARGEM_CELULA))
    props.insert_element_before(margens, "w:tblLook")
    for coluna, largura in zip(tabela.columns, larguras, strict=True):
        coluna.width = Twips(largura)
    tabela.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for tipo, dados in [("cabecalho", [(texto, False) for texto in cabecalho]), *linhas_formatadas]:
        linha = tabela.rows[0] if tipo == "cabecalho" else tabela.add_row()
        linha._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for celula, coluna in zip(linha.cells, tabela.columns, strict=True):
            celula.width = coluna.width
        if tipo == "grupo":
            linha.cells[0].merge(linha.cells[-1])
        escura = tipo in ("cabecalho", "grupo")
        fundo = BLUE if tipo == "cabecalho" else BLUE_L if tipo in ("grupo", "total") else "FFFFFF"
        for i, (celula, (texto, numerico)) in enumerate(zip(linha.cells, dados)):
            formato = formatos[i]
            par = celula.paragraphs[0]
            par.style = "RIM Célula"
            par.paragraph_format.keep_with_next = tipo in ("cabecalho", "grupo")
            par.alignment = (WD_ALIGN_PARAGRAPH.CENTER if escura else
                             WD_ALIGN_PARAGRAPH.RIGHT if formato else WD_ALIGN_PARAGRAPH.LEFT)
            run = par.add_run(texto)
            run.bold = escura or tipo == "total"
            if tipo == "cabecalho":
                run.font.color.rgb = RGBColor.from_string("FFFFFF")
            props_celula = celula._tc.get_or_add_tcPr()
            props_celula.append(xml("shd", val="clear", fill=fundo))
            if numerico:
                run.font.size = Pt(tamanho_numero)
                props_celula.append(xml("noWrap"))
                if _largura_numero(texto, tamanho_numero) > larguras[i]:
                    props_celula.append(xml("tcFitText"))


def escrever_blocos(doc, blocos):
    """Insere os parágrafos e converte as marcas simples dos modelos."""
    for bloco in blocos:
        for linha in texto_com_alertas(bloco).splitlines():
            linha = linha.strip()
            if linha.startswith(("## ", "# ")):
                inserir_titulo(doc, linha.lstrip("# "), 2 if linha.startswith("## ") else 1)
            elif linha.startswith("- "):
                doc.add_paragraph(linha[2:].replace("*", ""), style="List Bullet")
            elif linha and linha != ">":
                estilo = "RIM Citação" if linha.startswith("> ") else "Normal"
                doc.add_paragraph(linha.removeprefix("> ").replace("*", ""), style=estilo)


def inserir_notas(doc, *notas, apos_imagem=False):
    par = doc.add_paragraph("\n".join(notas), style="RIM Fonte")
    if apos_imagem:
        par.paragraph_format.space_before = Twips(60)


def inserir_imagem(doc, arquivo, titulo, *notas):
    doc.add_paragraph(titulo, style="RIM Legenda")
    par = doc.add_paragraph(style="RIM Imagem")
    par.add_run().add_picture(str(arquivo), width=Twips(LARGURA_UTIL))
    par.paragraph_format.keep_with_next = bool(notas)
    if notas:
        inserir_notas(doc, *notas, apos_imagem=True)


def inserir_quadro_imrs(doc, numero, quadro):
    cabecalho, larguras, linhas = quadro
    formatos = FORMATOS_COLUNAS_RIM[f"Tabela {numero}"]
    if numero == 11:
        cabecalho, larguras = cabecalho[1:], larguras[1:]
        linhas = [(tipo, valores[1:]) for tipo, valores in linhas]
        formatos = formatos[1:]
    _tabela(doc, cabecalho, larguras, linhas, formatos)
    inserir_notas(doc, FONTE, ELABORACAO, *((NOTA_PODERES,) if numero == 10 else ()))
