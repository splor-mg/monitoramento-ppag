"""Layout institucional do RIM, conforme a referência Opção 10."""

import os
import re
import subprocess
import warnings

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Twips


DEEP, BLUE, MID, SKY = "0F2A44", "1E4E79", "2E75B6", "9DC3E6"
BLUE_L, BLUE_XL = "D9E2F3", "EEF3FA"
LARGURA_PAGINA, ALTURA_PAGINA, MARGEM_LATERAL = 11906, 16838, 1548
LARGURA_UTIL = LARGURA_PAGINA - 2 * MARGEM_LATERAL
PLANO = "PLANO PLURIANUAL DE AÇÃO GOVERNAMENTAL 2024-2027"


def xml(tag, **atributos):
    no = OxmlElement(f"w:{tag}")
    for chave, valor in atributos.items():
        no.set(qn(f"w:{chave}"), str(valor))
    return no


def _cor(fonte, rgb):
    fonte.color.rgb = RGBColor.from_string(rgb)


def _estilos(doc):
    estilos = doc.styles
    normal = estilos["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.5)
    _cor(normal.font, "000000")
    normal.element.get_or_add_rPr().append(xml("lang", val="pt-BR"))
    corpo = normal.paragraph_format
    corpo.line_spacing = 1.4
    corpo.space_after = Twips(150)
    corpo.widow_control = True
    corpo.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    def estilo(nome, tamanho, cor, *, negrito=False, antes=0, depois=0, entrelinha=1, manter=False):
        item = estilos[nome] if nome in estilos else estilos.add_style(nome, WD_STYLE_TYPE.PARAGRAPH)
        item.base_style = normal
        item.font.name, item.font.size, item.font.bold = "Arial", Pt(tamanho), negrito
        _cor(item.font, cor)
        # Evita que o tema sobreponha a fonte do estilo nativo Heading.
        fontes = item.element.rPr.find(qn("w:rFonts"))
        for atributo in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "csTheme"):
            fontes.attrib.pop(qn(f"w:{atributo}"), None)
        formato = item.paragraph_format
        formato.alignment = WD_ALIGN_PARAGRAPH.LEFT
        formato.space_before, formato.space_after = Twips(antes), Twips(depois)
        formato.line_spacing = entrelinha
        formato.keep_with_next = manter
        formato.keep_together = True
        return item

    for nome in ("Heading 1", "RIM Sumário"):
        item = estilo(nome, 16, BLUE, negrito=True, depois=300, manter=True)
        formato = item.paragraph_format
        formato.left_indent = formato.right_indent = Twips(170)
        ppr = item.element.get_or_add_pPr()
        bordas = xml("pBdr")
        for lado in ("top", "left", "bottom", "right"):
            bordas.append(xml(lado, val="single", sz=18 if lado == "bottom" else 48,
                               space=3, color=BLUE if lado == "bottom" else BLUE_XL))
        ppr.insert_element_before(bordas, "w:spacing", "w:ind", "w:outlineLvl")
        ppr.insert_element_before(xml("shd", val="clear", fill=BLUE_XL), "w:spacing", "w:ind", "w:outlineLvl")
    estilo("Heading 2", 12, BLUE, negrito=True, antes=360, depois=120, manter=True)
    estilo("RIM Legenda", 9.5, BLUE, negrito=True, antes=260, depois=100, manter=True)
    estilo("RIM Fonte", 8.5, "595959", depois=200, entrelinha=1.05)
    estilo("RIM Célula", 9, "000000", antes=20, depois=20)
    estilo("RIM Imagem", 10.5, "000000", manter=True).paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    citacao = estilo("RIM Citação", 8.5, "404040", depois=140, entrelinha=1.1)
    citacao.paragraph_format.left_indent = Twips(2268)
    citacao.paragraph_format.right_indent = Twips(170)
    citacao.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    citacao.element.pPr.insert_element_before(xml("shd", val="clear", fill=BLUE_XL), "w:spacing")
    lista = estilo("List Bullet", 10.5, "000000", depois=70, entrelinha=1.4)
    lista.paragraph_format.keep_together = False
    lista.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    numeracao = doc.part.numbering_part.element
    # A lista nativa é selecionada pelo vínculo ao estilo ListBullet.
    for nivel in numeracao.xpath(".//w:lvl[w:pStyle[@w:val='ListBullet']]"):
        nivel.find(qn("w:lvlText")).set(qn("w:val"), "•")
        nivel.find(qn("w:pPr")).find(qn("w:ind")).attrib.update({qn("w:left"): "454", qn("w:hanging"): "284"})
        fonte = nivel.find(qn("w:rPr"))
        if fonte is not None:
            nivel.remove(fonte)
        fonte = xml("rPr")
        fonte.append(xml("rFonts", ascii="Arial", hAnsi="Arial"))
        fonte.append(xml("color", val=BLUE))
        nivel.append(fonte)
    for nivel in (1, 2):
        item = estilo(f"toc {nivel}", 10, BLUE if nivel == 1 else "000000",
                      negrito=nivel == 1, antes=120 if nivel == 1 else 0, depois=40 if nivel == 1 else 30)
        item.element.attrib.pop(qn("w:customStyle"), None)
        item.paragraph_format.left_indent = Twips(340 if nivel == 2 else 0)
        item.paragraph_format.tab_stops.add_tab_stop(Twips(LARGURA_UTIL), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)


def _dimensoes(tabela, larguras, recuo=0):
    tabela.autofit = False
    props = tabela._tbl.tblPr
    props.find(qn("w:tblW")).attrib.update({qn("w:type"): "dxa", qn("w:w"): str(sum(larguras))})
    props.insert_element_before(xml("tblInd", w=recuo, type="dxa"), "w:tblLayout")
    margens = xml("tblCellMar")
    for lado in ("top", "left", "bottom", "right"):
        margens.append(xml(lado, w=0, type="dxa"))
    props.insert_element_before(margens, "w:tblLook")
    for coluna, largura in zip(tabela.columns, larguras, strict=True):
        coluna.width = Twips(largura)
    for linha in tabela.rows:
        linha._tr.get_or_add_trPr().append(xml("cantSplit"))
        for celula, largura in zip(linha.cells, larguras, strict=True):
            celula.width = Twips(largura)


def _minimo(par):
    p = par.paragraph_format
    p.space_before = p.space_after = Pt(0)
    p.line_spacing = Pt(1)


def _texto_faixa(par, texto, tamanho, cor, *, negrito=False, letras=0):
    run = par.add_run(texto)
    run.font.name, run.font.size, run.bold = "Arial", Pt(tamanho), negrito
    _cor(run.font, cor)
    if letras:
        run._r.get_or_add_rPr().insert_element_before(xml("spacing", val=letras), "w:sz")
    return run


def _altura(linha, altura, fundo):
    linha.height_rule, linha.height = WD_ROW_HEIGHT_RULE.EXACTLY, Twips(altura)
    for celula in linha.cells:
        celula._tc.get_or_add_tcPr().append(xml("shd", val="clear", fill=fundo))
        celula.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def _capa(doc, periodo):
    tabela = doc.add_table(rows=3, cols=1)
    _dimensoes(tabela, (LARGURA_PAGINA,))
    for linha, altura in zip(tabela.rows, (4400, 6700, 5700), strict=True):
        _altura(linha, altura, DEEP)
    superior, central, inferior = [linha.cells[0] for linha in tabela.rows]
    superior.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    inferior.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
    topo = superior.paragraphs[0]
    exercicio = superior.add_paragraph()
    titulo = central.paragraphs[0]
    periodo_capa = inferior.paragraphs[0]
    for par in (topo, exercicio, titulo, periodo_capa):
        f = par.paragraph_format
        f.alignment = WD_ALIGN_PARAGRAPH.LEFT
        f.left_indent, f.right_indent = Twips(1701), Twips(1395)
        f.space_before = f.space_after = Pt(0)
        f.line_spacing = 1
    topo.paragraph_format.space_before = Twips(1500)
    topo.paragraph_format.space_after = Twips(60)
    _texto_faixa(topo, PLANO, 11, SKY, negrito=True, letras=40)
    _texto_faixa(exercicio, f"EXERCÍCIO {periodo.ano}", 11, SKY, letras=40)
    titulo.paragraph_format.line_spacing = 235 / 240
    _texto_faixa(titulo, "RELATÓRIO INSTITUCIONAL DE MONITORAMENTO – GERAL", 14.5, "FFFFFF", negrito=True)
    periodo_capa.paragraph_format.space_after = Twips(700)
    _texto_faixa(periodo_capa, f"{periodo.bimestre}º", 200, MID, negrito=True)
    _texto_faixa(periodo_capa, " bimestre / ", 14, "FFFFFF")
    _texto_faixa(periodo_capa, str(periodo.ano), 80, "FFFFFF", negrito=True)


def _faixas(secao, ano):
    secao.header.is_linked_to_previous = False
    secao.footer.is_linked_to_previous = False
    for caixa, larguras, altura, cor in (
        (secao.header, (LARGURA_PAGINA - 4200, 4200), 640, DEEP),
        (secao.footer, (LARGURA_PAGINA,), 560, BLUE_XL),
    ):
        tabela = caixa.add_table(rows=1, cols=len(larguras), width=Twips(LARGURA_PAGINA))
        minimo = caixa.paragraphs[0]
        tabela._tbl.addnext(minimo._p)
        _minimo(minimo)
        _dimensoes(tabela, larguras, -MARGEM_LATERAL)
        _altura(tabela.rows[0], altura, cor)
    esq, dir_ = secao.header.tables[0].rows[0].cells
    for celula in (esq, dir_):
        par = celula.paragraphs[0]
        par.paragraph_format.space_after = Pt(0)
        par.paragraph_format.line_spacing = 1
    esq.paragraphs[0].paragraph_format.left_indent = Twips(MARGEM_LATERAL)
    esq.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    dir_.paragraphs[0].paragraph_format.right_indent = Twips(MARGEM_LATERAL)
    dir_.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _texto_faixa(esq.paragraphs[0], PLANO, 8, "FFFFFF", negrito=True, letras=20)
    _texto_faixa(dir_.paragraphs[0], f"EXERCÍCIO {ano}", 8, BLUE_L, letras=20)
    rodape = secao.footer.tables[0]
    bordas = xml("tblBorders")
    bordas.append(xml("top", sz=18, val="single", color=DEEP))
    rodape._tbl.tblPr.insert_element_before(bordas, "w:tblLayout")
    par = rodape.cell(0, 0).paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    par.paragraph_format.right_indent = Twips(MARGEM_LATERAL)
    par.paragraph_format.space_after = Pt(0)
    par.paragraph_format.line_spacing = 1
    run = _texto_faixa(par, "", 9, DEEP, negrito=True)
    campo = xml("fldSimple", instr=" PAGE ")
    par._p.remove(run._r)
    campo.append(run._r)
    par._p.append(campo)


def novo_documento(periodo):
    doc = Document()
    _estilos(doc)
    capa = doc.sections[0]
    capa.page_width, capa.page_height = Twips(LARGURA_PAGINA), Twips(ALTURA_PAGINA)
    capa.top_margin = capa.bottom_margin = capa.left_margin = capa.right_margin = Twips(0)
    capa.header_distance = capa.footer_distance = Twips(0)
    _capa(doc, periodo)
    sumario = doc.add_section(WD_SECTION.NEW_PAGE)
    _minimo(doc.paragraphs[-1])
    sumario.top_margin, sumario.bottom_margin = Twips(1700), Twips(1500)
    sumario.left_margin = sumario.right_margin = Twips(MARGEM_LATERAL)
    sumario._sectPr.insert_element_before(xml("pgNumType", start=2), "w:cols")
    _faixas(sumario, periodo.ano)
    doc.add_paragraph("SUMÁRIO", style="RIM Sumário")
    posicao_sumario = doc.add_paragraph()
    corpo = doc.add_section(WD_SECTION.NEW_PAGE)
    _minimo(doc.paragraphs[-1])
    corpo._sectPr.remove(corpo._sectPr.find(qn("w:pgNumType")))
    return doc, posicao_sumario


def inserir_titulo(doc, texto, nivel):
    par = doc.add_heading(level=nivel)
    numero, _, resto = texto.partition(" ")
    if re.fullmatch(r"\d+(?:\.\d+)?", numero):
        _cor(par.add_run(numero).font, MID)
        par.add_run(" " + resto)
        if numero == "2":
            par.paragraph_format.page_break_before = True
    else:
        par.add_run(texto)


def inserir_sumario(doc, posicao):
    titulos = [p for p in doc.paragraphs if p.style.name in ("Heading 1", "Heading 2")]
    inicio = posicao.add_run()
    inicio._r.append(xml("fldChar", fldCharType="begin", dirty="true"))
    instrucao = xml("instrText")
    instrucao.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    instrucao.text = r' TOC \o "1-2" \h \z \u '
    posicao.add_run()._r.append(instrucao)
    posicao.add_run()._r.append(xml("fldChar", fldCharType="separate"))
    atual = posicao
    for indice, titulo in enumerate(titulos, start=1):
        nome = f"RIMSecao{indice}"
        titulo._p.insert(1, xml("bookmarkStart", id=indice, name=nome))
        titulo._p.append(xml("bookmarkEnd", id=indice))
        estilo = f"toc {titulo.style.name[-1]}"
        entrada = posicao if indice == 1 else doc.add_paragraph()
        entrada.style = estilo
        if indice > 1:
            atual._p.addnext(entrada._p)
        link = xml("hyperlink", anchor=nome)
        run = xml("r")
        rotulo = xml("t")
        rotulo.text = titulo.text
        run.append(rotulo)
        run.append(xml("tab"))
        link.append(run)
        link.append(xml("fldSimple", instr=f" PAGEREF {nome} \\h "))
        entrada._p.append(link)
        atual = entrada
    atual.add_run()._r.append(xml("fldChar", fldCharType="end"))
    doc.settings.element.insert_element_before(xml("updateFields", val="true"), "w:compat")


# Só um editor com motor de paginação pode calcular PAGE e PAGEREF.
_ATUALIZAR_WORD = r"""
$ErrorActionPreference = 'Stop'
$tipo = [type]::GetTypeFromProgID('Word.Application')
if (-not $tipo) { exit 3 }
$word = [Activator]::CreateInstance($tipo)
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open($env:RIM_DOCX_SUMARIO, $false, $false, $false)
    try {
        $doc.Repaginate()
        $doc.TablesOfContents.Item(1).Update()
        $doc.Repaginate()
        $doc.TablesOfContents.Item(1).UpdatePageNumbers()
        $doc.Save()
    } finally { $doc.Close(0) }
} finally { $word.Quit(0) }
"""


def atualizar_sumario(caminho):
    if os.name == "nt":
        try:
            processo = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _ATUALIZAR_WORD],
                env={**os.environ, "RIM_DOCX_SUMARIO": str(caminho.resolve())},
                capture_output=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if processo.returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
    warnings.warn("Abra o RIM no Word e atualize o sumário com F9 para calcular a paginação.", stacklevel=2)
