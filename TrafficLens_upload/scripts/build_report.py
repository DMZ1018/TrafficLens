"""Build docs/实验报告.docx for TrafficLens (python-docx).

Run:
    .venv\\Scripts\\python.exe scripts\\build_report.py
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
IMG = DOCS / "images"
OUT = DOCS / "实验报告.docx"

BLACK = RGBColor(0, 0, 0)
CIT_RE = re.compile(r"\[\[([0-9,]+)\]\]")

TBLPR_ORDER = [
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
    "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders",
    "shd", "tblLayout", "tblCellMar", "tblLook", "tblCaption", "tblDescription",
    "tblPrChange",
]
PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
    "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
    "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
    "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
    "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
    "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr", "pPrChange",
]
TCPR_ORDER = [
    "cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
    "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark", "headers",
    "cellIns", "cellDel", "cellMerge", "tcPrChange",
]


def insert_ordered(parent, el, order):
    name = el.tag.split("}")[1]
    idx = order.index(name) if name in order else len(order)
    for child in list(parent):
        cname = child.tag.split("}")[1]
        if cname in order and order.index(cname) > idx:
            child.addprevious(el)
            return el
    parent.append(el)
    return el


def upsert_ordered(parent, tag, attrs, order):
    for old in parent.findall(qn(tag)):
        parent.remove(old)
    el = OxmlElement(tag)
    for k, v in attrs.items():
        el.set(qn(k), str(v))
    return insert_ordered(parent, el, order)


doc = Document()

# ------------------------------------------------------------------ helpers
def remove_theme_attrs(rPr) -> None:
    rFonts = rPr.rFonts
    if rFonts is not None:
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            key = qn("w:" + attr)
            if key in rFonts.attrib:
                del rFonts.attrib[key]
    col = rPr.find(qn("w:color"))
    if col is not None:
        for attr in list(col.attrib):
            if attr.endswith("}themeColor") or attr.endswith("}themeShade") or attr.endswith("}themeTint"):
                del col.attrib[attr]


def set_run_font(run, east="宋体", ascii_font="Times New Roman", size=10.5, bold=False, italic=False, color=BLACK):
    run.font.name = ascii_font
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.rFonts
    rFonts.set(qn("w:eastAsia"), east)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:cs"), ascii_font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def set_style_font(style, east, ascii_font, size, bold=False, italic=False):
    style.font.name = ascii_font
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = BLACK
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.rFonts
    rFonts.set(qn("w:eastAsia"), east)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:cs"), ascii_font)
    remove_theme_attrs(rPr)


def set_style_indent(style, *, first_pt=None, first_chars=None, left_pt=None, right_pt=None, hanging_pt=None, hanging_chars=None):
    pPr = style.element.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    for key in ("firstLine", "firstLineChars", "hanging", "hangingChars"):
        if qn("w:" + key) in ind.attrib:
            del ind.attrib[qn("w:" + key)]
    if first_pt is not None:
        ind.set(qn("w:firstLine"), str(int(first_pt * 20)))
    if first_chars is not None:
        ind.set(qn("w:firstLineChars"), str(int(first_chars)))
    if hanging_pt is not None:
        ind.set(qn("w:hanging"), str(int(hanging_pt * 20)))
    if hanging_chars is not None:
        ind.set(qn("w:hangingChars"), str(int(hanging_chars)))
    if left_pt is not None:
        ind.set(qn("w:left"), str(int(left_pt * 20)))
    if right_pt is not None:
        ind.set(qn("w:right"), str(int(right_pt * 20)))


def add_base_para_style(name, east="宋体", ascii_font="Times New Roman", size=10.5, bold=False, italic=False):
    from docx.enum.style import WD_STYLE_TYPE

    styles = doc.styles
    if name in [s.name for s in styles]:
        style = styles[name]
    else:
        style = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = styles["Normal"]
    set_style_font(style, east, ascii_font, size, bold, italic)
    style.paragraph_format.space_before = Pt(0)
    style.paragraph_format.space_after = Pt(0)
    style.paragraph_format.line_spacing = 1.0
    set_style_indent(style, first_pt=0, first_chars=0, left_pt=0, right_pt=0)
    return style


def setup_section(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)


def set_page_start(section, start: int = 1) -> None:
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        cols = sectPr.find(qn("w:cols"))
        if cols is not None:
            cols.addprevious(pgNumType)
        else:
            sectPr.append(pgNumType)
    pgNumType.set(qn("w:start"), str(start))


def add_field(paragraph, instr: str, placeholder: str = "") -> None:
    r_begin = paragraph.add_run()
    fld = OxmlElement("w:fldChar")
    fld.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld)

    r_instr = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r_instr._r.append(it)

    r_sep = paragraph.add_run()
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld2)

    if placeholder:
        r_text = paragraph.add_run(placeholder)
        set_run_font(r_text, "宋体", "Times New Roman", 9)

    r_end = paragraph.add_run()
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld3)


def add_runs_with_citations(paragraph, text: str) -> None:
    pos = 0
    for m in CIT_RE.finditer(text):
        if m.start() > pos:
            paragraph.add_run(text[pos : m.start()])
        r = paragraph.add_run("[" + m.group(1) + "]")
        r.font.superscript = True
        pos = m.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def para(text: str, style: str = "Normal"):
    p = doc.add_paragraph(style=style)
    add_runs_with_citations(p, text)
    return p


def heading(text: str, level: int = 1, page_break: bool = False):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    if page_break:
        p.paragraph_format.page_break_before = True
    return p


def figure(filename: str, caption: str, width_cm: float = 15.5) -> None:
    p = doc.add_paragraph(style="FigureImage")
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(IMG / filename), width=Cm(width_cm))
    cp = doc.add_paragraph(style="FigureCaption")
    cp.add_run(caption)


def _set_cell_width(cell, width_cm: float) -> None:
    cell.width = Cm(width_cm)


def table(caption: str, headers: list[str], rows: list[list[str]], widths: list[float], aligns: list[str] | None = None, font_size: float = 9.0) -> None:
    cap = doc.add_paragraph(style="TableCaption")
    cap.add_run(caption)

    n_cols = len(headers)
    t = doc.add_table(rows=1 + len(rows), cols=n_cols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr

    upsert_ordered(tblPr, "w:tblW", {"w:w": int(sum(widths) * 567), "w:type": "dxa"}, TBLPR_ORDER)
    upsert_ordered(tblPr, "w:tblLayout", {"w:type": "fixed"}, TBLPR_ORDER)

    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "8")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "000000")
        borders.append(e)
    for edge in ("left", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "nil")
        borders.append(e)
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    insert_ordered(tblPr, borders, TBLPR_ORDER)

    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)

    all_rows = [headers] + [[str(v) for v in r] for r in rows]
    for r_idx, vals in enumerate(all_rows):
        row = t.rows[r_idx]
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
        if r_idx == 0:
            th = OxmlElement("w:tblHeader")
            trPr.append(th)
        for c_idx, val in enumerate(vals):
            cell = row.cells[c_idx]
            _set_cell_width(cell, widths[c_idx])
            p = cell.paragraphs[0]
            p.style = doc.styles["TableText"]
            if r_idx == 0:
                align = "center"
            elif aligns and c_idx < len(aligns):
                align = aligns[c_idx]
            else:
                align = "center" if c_idx == 0 else "left"
            p.alignment = {
                "left": WD_ALIGN_PARAGRAPH.LEFT,
                "center": WD_ALIGN_PARAGRAPH.CENTER,
                "right": WD_ALIGN_PARAGRAPH.RIGHT,
            }[align]
            run = p.add_run(val)
            set_run_font(run, east="宋体", ascii_font="Times New Roman", size=font_size, bold=(r_idx == 0))
            if r_idx == 0:
                tcPr = cell._tc.get_or_add_tcPr()
                tcB = OxmlElement("w:tcBorders")
                bottom = OxmlElement("w:bottom")
                bottom.set(qn("w:val"), "single")
                bottom.set(qn("w:sz"), "4")
                bottom.set(qn("w:space"), "0")
                bottom.set(qn("w:color"), "000000")
                tcB.append(bottom)
                insert_ordered(tcPr, tcB, TCPR_ORDER)
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:color"), "auto")
                shd.set(qn("w:fill"), "F2F2F2")
                insert_ordered(tcPr, shd, TCPR_ORDER)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def code_block(text: str) -> None:
    p = doc.add_paragraph(style="CodeBlock")
    lines = text.strip("\n").split("\n")
    for i, line in enumerate(lines):
        run = p.add_run(line)
        set_run_font(run, east="宋体", ascii_font="Consolas", size=8.5)
        if i < len(lines) - 1:
            run.add_break()


def equation(parts: list[tuple[str, str]], number: int) -> None:
    p = doc.add_paragraph(style="Equation")
    p.add_run("\t")
    for text, kind in parts:
        r = p.add_run(text)
        set_run_font(r, east="宋体", ascii_font="Cambria Math", size=10.5, italic=(kind in ("i", "sub")))
        if kind == "sub":
            r.font.subscript = True
    p.add_run("\t")
    r = p.add_run(f"({number})")
    set_run_font(r, east="宋体", ascii_font="Cambria Math", size=10.5)


# ------------------------------------------------------------------ styles
normal = doc.styles["Normal"]
set_style_font(normal, "宋体", "Times New Roman", 10.5)
normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)
set_style_indent(normal, first_pt=21, first_chars=200, left_pt=0, right_pt=0)

h1 = doc.styles["Heading 1"]
set_style_font(h1, "黑体", "Times New Roman", 14, bold=True)
h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h1.paragraph_format.space_before = Pt(12)
h1.paragraph_format.space_after = Pt(6)
h1.paragraph_format.line_spacing = 1.25
h1.paragraph_format.keep_with_next = True
set_style_indent(h1, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

h2 = doc.styles["Heading 2"]
set_style_font(h2, "黑体", "Times New Roman", 10.5, bold=True)
h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h2.paragraph_format.space_before = Pt(6)
h2.paragraph_format.space_after = Pt(3)
h2.paragraph_format.line_spacing = 1.25
h2.paragraph_format.keep_with_next = True
set_style_indent(h2, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

h3 = doc.styles["Heading 3"]
set_style_font(h3, "黑体", "Times New Roman", 10.5, bold=True)
h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h3.paragraph_format.space_before = Pt(6)
h3.paragraph_format.space_after = Pt(2)
h3.paragraph_format.line_spacing = 1.25
h3.paragraph_format.keep_with_next = True
set_style_indent(h3, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

title_style = doc.styles["Title"]
set_style_font(title_style, "黑体", "Times New Roman", 18, bold=True)
tpPr = title_style.element.get_or_add_pPr()
for bdr in tpPr.findall(qn("w:pBdr")):
    tpPr.remove(bdr)
title_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
title_style.paragraph_format.space_before = Pt(0)
title_style.paragraph_format.space_after = Pt(12)
title_style.paragraph_format.line_spacing = 1.25
set_style_indent(title_style, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

sub_style = doc.styles["Subtitle"]
set_style_font(sub_style, "楷体", "Times New Roman", 14, bold=False, italic=False)
spPr = sub_style.element.get_or_add_pPr()
for bdr in spPr.findall(qn("w:pBdr")):
    spPr.remove(bdr)
sub_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub_style.paragraph_format.space_before = Pt(0)
sub_style.paragraph_format.space_after = Pt(24)
sub_style.paragraph_format.line_spacing = 1.25
set_style_indent(sub_style, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

# Abstract styles
abstract_cn = add_base_para_style("AbstractCN", east="仿宋", size=9)
abstract_cn.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
abstract_cn.paragraph_format.line_spacing = 1.5
set_style_indent(abstract_cn, first_pt=18, first_chars=200, left_pt=0, right_pt=0)

keywords_cn = add_base_para_style("KeywordsCN", east="仿宋", size=9)
keywords_cn.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
keywords_cn.paragraph_format.line_spacing = 1.5
keywords_cn.paragraph_format.space_before = Pt(6)
set_style_indent(keywords_cn, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

abstract_en = add_base_para_style("AbstractEN", east="Times New Roman", ascii_font="Times New Roman", size=9)
abstract_en.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
abstract_en.paragraph_format.line_spacing = 1.5
set_style_indent(abstract_en, first_pt=18, first_chars=200, left_pt=0, right_pt=0)

keywords_en = add_base_para_style("KeywordsEN", east="Times New Roman", ascii_font="Times New Roman", size=9)
keywords_en.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
keywords_en.paragraph_format.line_spacing = 1.5
keywords_en.paragraph_format.space_before = Pt(6)
set_style_indent(keywords_en, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

figure_image = add_base_para_style("FigureImage")
figure_image.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
figure_image.paragraph_format.space_before = Pt(6)
figure_image.paragraph_format.space_after = Pt(3)

figure_caption = add_base_para_style("FigureCaption", east="黑体", size=9)
figure_caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
figure_caption.paragraph_format.space_before = Pt(0)
figure_caption.paragraph_format.space_after = Pt(8)

table_caption = add_base_para_style("TableCaption", east="黑体", size=9)
table_caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
table_caption.paragraph_format.space_before = Pt(6)
table_caption.paragraph_format.space_after = Pt(3)
table_caption.paragraph_format.keep_with_next = True

table_text = add_base_para_style("TableText", east="宋体", size=9)
table_text.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
table_text.paragraph_format.line_spacing = 1.0
set_style_indent(table_text, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

code_style = add_base_para_style("CodeBlock", east="宋体", ascii_font="Consolas", size=8.5)
code_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
code_style.paragraph_format.line_spacing = 1.05
code_style.paragraph_format.space_before = Pt(4)
code_style.paragraph_format.space_after = Pt(6)
code_style.paragraph_format.keep_together = True
set_style_indent(code_style, first_pt=0, first_chars=0, left_pt=0, right_pt=0)
cpPr = code_style.element.get_or_add_pPr()
shd = OxmlElement("w:shd")
shd.set(qn("w:val"), "clear")
shd.set(qn("w:color"), "auto")
shd.set(qn("w:fill"), "F3F5F8")
insert_ordered(cpPr, shd, PPR_ORDER)

ref_style = add_base_para_style("ReferenceEntry", east="宋体", size=9)
ref_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
ref_style.paragraph_format.line_spacing = 1.15
ref_style.paragraph_format.space_after = Pt(2)
set_style_indent(ref_style, left_pt=21, right_pt=0, hanging_pt=21, hanging_chars=200)

eq_style = add_base_para_style("Equation", east="宋体", ascii_font="Cambria Math", size=10.5)
eq_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
eq_style.paragraph_format.line_spacing = 1.25
eq_style.paragraph_format.space_before = Pt(3)
eq_style.paragraph_format.space_after = Pt(3)
eq_style.paragraph_format.tab_stops.add_tab_stop(Cm(8.0), WD_TAB_ALIGNMENT.CENTER)
eq_style.paragraph_format.tab_stops.add_tab_stop(Cm(15.9), WD_TAB_ALIGNMENT.RIGHT)
set_style_indent(eq_style, first_pt=0, first_chars=0, left_pt=0, right_pt=0)

# ------------------------------------------------------------------ cover
setup_section(doc.sections[0])
for _ in range(3):
    doc.add_paragraph()

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_after = Pt(18)
r = p.add_run("计算机视觉开源项目实践报告")
set_run_font(r, east="黑体", ascii_font="Times New Roman", size=16, bold=True)

p = doc.add_paragraph(style="Title")
p.add_run("基于 Ultralytics YOLO 的车辆检测与双向越线计数系统")

p = doc.add_paragraph(style="Subtitle")
p.add_run("——TrafficLens 系统的设计、实现与实验")

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_before = Pt(36)
p.paragraph_format.space_after = Pt(8)
r = p.add_run("TrafficLens · 车流检测与越线计数系统")
set_run_font(r, east="楷体", ascii_font="Times New Roman", size=12)

for line in [
    "姓　　名：董铭政",
    "专　　业：人工智能",
    "学　　号：＿＿＿＿＿＿＿＿",
    "指导教师：＿＿＿＿＿＿＿＿",
    "完成日期：2026 年 12 月 23 日",
]:
    p = doc.add_paragraph(style="FigureImage")
    p.paragraph_format.line_spacing = 1.8
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(line)
    set_run_font(r, east="宋体", ascii_font="Times New Roman", size=14)

# ------------------------------------------------------------------ TOC (section 1)
p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.page_break_before = True
p.paragraph_format.space_after = Pt(18)
r = p.add_run("目　　录")
set_run_font(r, east="黑体", ascii_font="Times New Roman", size=16, bold=True)

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.line_spacing = 1.15
add_field(p, 'TOC \\o "1-2" \\h \\z \\u', "右键单击此处并选择“更新域”，即可生成或刷新目录")

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_before = Pt(12)
r = p.add_run("说明：本目录为 Word 动态目录域，收录正文 1～2 级标题；首次打开文档时如未自动更新，请全选后按 F9 更新域。")
set_run_font(r, east="宋体", ascii_font="Times New Roman", size=9, color=RGBColor(0x59, 0x59, 0x59))

# ------------------------------------------------------------------ section 2: body
sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
setup_section(sec2)
set_page_start(sec2, 1)
sec2.footer.is_linked_to_previous = False
fp = sec2.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fp.paragraph_format.line_spacing = 1.0
fp.paragraph_format.space_before = Pt(0)
fp.paragraph_format.space_after = Pt(0)
add_field(fp, "PAGE", "1")
for r in fp.runs:
    set_run_font(r, east="宋体", ascii_font="Times New Roman", size=9)

# Update fields (TOC + PAGE) when the document opens in Word.
settings = doc.settings.element
upd = OxmlElement("w:updateFields")
upd.set(qn("w:val"), "true")
compat = settings.find(qn("w:compat"))
if compat is not None:
    compat.addprevious(upd)
else:
    settings.append(upd)

# ------------------------------------------------------------------ title & abstracts
p = doc.add_paragraph(style="Title")
p.paragraph_format.space_after = Pt(6)
p.add_run("基于 Ultralytics YOLO 的车辆检测与双向越线计数系统")

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_after = Pt(2)
r = p.add_run("董铭政")
set_run_font(r, east="楷体", ascii_font="Times New Roman", size=12)

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_after = Pt(10)
r = p.add_run("（湖南工商大学 人工智能专业，长沙）")
set_run_font(r, east="宋体", ascii_font="Times New Roman", size=9)

p = doc.add_paragraph(style="AbstractCN")
r = p.add_run("摘　要：")
set_run_font(r, east="黑体", ascii_font="Times New Roman", size=9)
r = p.add_run(
    "针对道路监控视频中车流量统计依赖人工、单一计数方式难以区分方向与车型的问题，本文在开源项目 Ultralytics YOLO 的检测与跟踪能力之上，设计并实现了一个车辆检测与流量分析系统 TrafficLens。系统以 1280×720、25 帧/秒的高速公路视频为输入，过滤 COCO 车辆类别后使用 YOLO11n 与 ByteTrack 获取车辆轨迹；在上下行两幅车行道分别布设虚拟线圈，通过轨迹中心指数滑动平均、叉积符号变化和线段相交判定实现分方向越线计数，并以“同一轨迹对同一线圈只计数一次”的规则抑制抖动重复。系统进一步利用两条已知间距的平行虚拟线圈估算车速并标记超速，输出实时 HUD、越线闪光、逐事件 CSV、汇总 JSON 和 2×2 统计看板，并提供可在线调整线圈位置与阈值的 Streamlit 工作台。在 RTX 4060 Laptop GPU 上，系统处理 538 帧演示视频耗时 13.41 s，端到端吞吐率为 40.1 帧/秒，模型推理为 84.7 帧/秒；共统计 10 辆次，其中驶向镜头 7 辆、驶离镜头 3 辆，轿车 8 辆、卡车 2 辆，获得 6 个车速样本并检出超速 1 辆。该结果与逐秒人工核对、YOLO11s 复核及低置信度阈值复核一致，7 项单元测试全部通过。实验表明，该扩展在保留原项目检测能力的同时，实现了可配置、可解释、可复现的交通流量统计。"
)
set_run_font(r, east="仿宋", ascii_font="Times New Roman", size=9)

p = doc.add_paragraph(style="KeywordsCN")
r = p.add_run("关键词：")
set_run_font(r, east="黑体", ascii_font="Times New Roman", size=9)
r = p.add_run("YOLO11；ByteTrack；越线计数；双线圈测速；Streamlit")
set_run_font(r, east="仿宋", ascii_font="Times New Roman", size=9)

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_before = Pt(18)
p.paragraph_format.space_after = Pt(4)
r = p.add_run("Vehicle Detection and Bidirectional Virtual-Loop Counting Based on Ultralytics YOLO")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=14, bold=True)

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Mingzheng Dong")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=10.5)

p = doc.add_paragraph(style="FigureImage")
p.paragraph_format.space_after = Pt(8)
r = p.add_run("(School of Artificial Intelligence, Hunan University of Technology and Business, Changsha, China)")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=9)

p = doc.add_paragraph(style="AbstractEN")
r = p.add_run("Abstract: ")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=9, bold=True)
r = p.add_run(
    "To turn raw traffic surveillance video into interpretable flow statistics, this report builds TrafficLens, a small vehicle detection and analytics application on top of the open-source Ultralytics YOLO project. YOLO11n and ByteTrack first detect and track four COCO vehicle classes on a 1280×720 highway clip at 25 fps. Two virtual loops, one per carriageway, are monitored independently; an exponential moving average of each track center, a cross-product sign test and a segment-intersection test are combined to count line crossings with direction, while a per-track, per-line flag prevents double counting. A second pair of parallel loops with a configurable distance estimates vehicle speed from the crossing time difference and flags overspeeding. The system also renders an annotated H.264 video with a live HUD, exports per-event CSV and summary JSON files, draws a 2×2 analytics dashboard, and exposes an interactive Streamlit workbench. On an RTX 4060 Laptop GPU, the 538-frame clip is processed in 13.41 s at 40.1 pipeline frames per second (84.7 inference frames per second). Ten vehicle crossings are counted (7 toward and 3 away; 8 cars and 2 trucks), six speed samples are obtained, and one overspeeding event is flagged. The results agree with manual frame-by-frame inspection, a YOLO11s re-run and a lower confidence threshold re-run, and all seven unit tests pass."
)
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=9)

p = doc.add_paragraph(style="KeywordsEN")
r = p.add_run("Key words: ")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=9, bold=True)
r = p.add_run("YOLO11; ByteTrack; line-crossing counting; dual-loop speed estimation; Streamlit")
set_run_font(r, east="Times New Roman", ascii_font="Times New Roman", size=9)

# ------------------------------------------------------------------ 1 Introduction
heading("1　绪论", 1, page_break=True)
heading("1.1　研究背景", 2)
para("道路交叉口与高速路段的车辆流量、车型构成和行驶速度是交通调查、信号配时与安全评估的基础数据。传统调查依赖人工计数或地埋感应线圈：人工计数成本高且难以长时间连续工作，感应线圈需要破路施工，一旦损坏维护困难。视频监控已广泛覆盖城市道路与高速公路，利用计算机视觉从既有视频中自动提取车辆轨迹并统计越线事件，无需改动道路设施，适合作为交通流感知的补充手段。")
para("近年来，基于深度学习的实时目标检测模型显著降低了视频分析的门槛。YOLO 系列把检测视为单阶段回归问题，在保持较高精度的同时具备实时推理能力；Ultralytics 对训练、验证、推理和多目标跟踪接口进行了工程化封装，使开发者能够基于预训练权重快速构建上层应用[[1,2]]。然而，直接运行开源项目的示例只能得到检测框或跟踪编号，距离“可用的车辆计数系统”仍缺少计数逻辑、方向判别、数据导出与交互界面。本文选择 Ultralytics YOLO 作为基础项目，在其检测与跟踪结果之上完成一层完整的功能扩展。")
heading("1.2　开源项目选择", 2)
para("任务给出了目标检测、人体姿态估计、图像分割和图像生成四个方向的参考项目。综合课程要求“阅读文档、配置环境并成功运行，再完成具体功能扩展”，本文首先比较了四个方向的代表项目，如表1所示。")
table(
    "表1　可选开源项目对比",
    ["方向", "参考项目", "核心能力", "选用判断"],
    [
        ["目标检测", "Ultralytics YOLO", "检测、分割、姿态、跟踪统一 API，预训练权重丰富，文档完整", "选用：车辆计数可直接复用检测与 ByteTrack 跟踪"],
        ["人体姿态估计", "MediaPipe / YOLO Pose", "人体关键点检测，适合运动计数", "备选：与交通流量主题关联较弱"],
        ["图像分割", "rembg", "通用前景抠图与背景移除", "未选：与车辆流量统计需求不匹配"],
        ["图像生成", "Diffusers", "文生图、图生图扩散模型", "未选：下载与显存成本高，难以形成可量化实验"],
    ],
    widths=[2.0, 3.2, 5.6, 5.2],
    aligns=["center", "left", "left", "left"],
)
para("最终选用 Ultralytics YOLO（https://github.com/ultralytics/ultralytics）。项目文档给出了从安装、模型预测到多目标跟踪的完整示例，内置的 model.track() 接口可直接调用 ByteTrack，且 YOLO11 提供 n/s/m/l/x 多种规模权重，便于在精度与速度之间取舍[[1,2,3]]。")
heading("1.3　主要工作", 2)
para("本文完成的工作包括以下四个方面。")
para("（1）完成开源项目环境配置与原始示例验证。在 Windows 11、Python 3.13 环境中创建独立虚拟环境，安装 CUDA 12.8 版 PyTorch 2.11、Ultralytics 8.4.254 与 OpenCV 5.1；使用 YOLO11n 预训练权重对示例视频首帧执行推理并连续帧执行 ByteTrack 跟踪，确认原项目检测与跟踪接口均可正常工作。")
para("（2）设计并实现 TrafficLens 车辆计数与测速系统。系统支持多条虚拟线圈、双向计数、分车型统计、轨迹平滑、越线防抖与双线圈区间测速，并以独立的 LineCounter 状态机实现，便于单元测试。")
para("（3）实现可视化、导出与交互功能。输出带检测框、轨迹、虚拟线圈、越线闪光与实时 HUD 的 H.264 标注视频，同时生成逐事件 CSV、汇总 JSON 与 2×2 分析看板；提供命令行与 Streamlit 工作台两种使用方式。")
para("（4）完成实验评估。在 538 帧高速演示视频上统计车流、车速与运行性能，对 YOLO11n/YOLO11s、GPU/CPU 进行基准对比，并通过人工核对、阈值复核、模型复核与单元测试检验结果可靠性。")

# ------------------------------------------------------------------ 2 Related
heading("2　相关技术与开源项目分析", 1, page_break=True)
heading("2.1　Ultralytics YOLO 与 YOLO11", 2)
para("Ultralytics YOLO 是 YOLO 系列模型的开源实现与工程框架，提供检测、实例分割、姿态估计、分类与跟踪等任务接口。用户既可以通过命令行 yolo 工具调用，也可以在 Python 中创建 YOLO 对象并调用 predict、track、train 等方法；推理结果封装为 Results 对象，包含 boxes（xyxy、xywh、conf、cls、id）、masks、keypoints 等字段[[1,2]]。")
para("YOLO11 是 Ultralytics 在 2024 年发布的模型版本，其骨干与颈部网络引入 C3k2 模块和 C2PSA 注意力模块，在减少参数量的同时提升特征提取效率[[3]]。本文选用 YOLO11n 与 YOLO11s 两种规模：前者参数量约 2.62 M、权重约 5.6 MB，适合实时场景；后者参数量约 9.46 M、权重约 19.3 MB，用于结果一致性复核与速度对比。COCO 数据集包含 car、motorcycle、bus、truck 等常见交通类别[[5]]，因此无需重新训练即可在道路场景中直接使用。")
heading("2.2　ByteTrack 多目标跟踪", 2)
para("越线计数要求同一辆车在连续帧中保持稳定的身份标识。若仅依赖检测框逐帧匹配，车辆被短暂遮挡或检测置信度波动时容易被重复计数。ByteTrack 的核心思想是“关联每一个检测框”：除高分检测框外，低分检测框也参与匹配，并结合运动预测维持轨迹连续，从而在遮挡和模糊情况下保持 track_id 稳定[[4]]。Ultralytics 的 track() 接口已集成 ByteTrack，只需指定 tracker=\"bytetrack.yaml\" 与 persist=True，即可在 Results 的 boxes.id 中获得每条轨迹的 track_id[[2]]。本文把带 id 的检测框作为计数引擎的输入，检测与跟踪本身交给 Ultralytics 完成。")
heading("2.3　虚拟线圈计数与双线圈测速", 2)
para("地埋感应线圈是最常见的交通流检测器，车辆压过线圈即产生一次脉冲。计算机视觉中的“虚拟线圈”用图像上的一条线段或区域代替物理线圈：检测框中心从线段一侧运动到另一侧时记一次越线，由运动方向的正负即可区分行驶方向。虚拟线圈无需施工，位置和方向可在配置文件中随时修改，但透视投影会压缩远处车辆与道路的像素尺度，因此计数线的布设应尽量与车辆运动方向近似垂直。")
para("若在道路上平行布设两条相距 D 的虚拟线圈，车辆依次穿过两条线圈的时刻为 t1 与 t2，则在近似沿道路方向匀速行驶的假设下，车速可按式（3）估算。该方法不需要逐像素标定车辆尺寸，只需给定两条线圈之间的实际距离，适合作为低成本测速演示；其精度取决于标定距离和线圈间距是否准确。")
heading("2.4　与原始示例的差异", 2)
para("Ultralytics 官方示例主要演示单帧或视频推理、绘制检测框以及多目标跟踪的可视化，计数、方向判别、统计报表和交互界面需要使用者自行实现。本文在原项目之上扩展的功能对比如表2所示。")
table(
    "表2　原项目能力与本文扩展对比",
    ["功能", "原项目示例", "本文 TrafficLens 扩展"],
    [
        ["目标检测", "提供 YOLO11 预训练检测与 Results 字段", "限定四类车辆，按类别配色显示"],
        ["多目标跟踪", "提供 ByteTrack 接口与 track_id", "将 track_id 接入计数状态机，轨迹中心 EMA 平滑，失跟踪目标淡出"],
        ["越线计数", "无", "多线圈、分车道、双向计数，线段相交与叉积符号判定，一车一线只计一次"],
        ["测速", "无", "双虚拟线圈时间差测速，超速判定与红色高亮"],
        ["可视化", "检测框与轨迹基础绘制", "霓虹轨迹、线圈标签、越线闪光、HUD、事件滚动条、H.264 导出"],
        ["数据分析", "无", "events.csv、summary.json、matplotlib 2×2 深色看板"],
        ["交互与工程化", "Python 脚本与命令行", "YAML 配置、analyze/live CLI、Streamlit 工作台、pytest 单元测试、基准脚本"],
    ],
    widths=[2.6, 5.0, 8.4],
    aligns=["left", "left", "left"],
)

# ------------------------------------------------------------------ 3 Design
heading("3　系统需求与总体设计", 1, page_break=True)
heading("3.1　需求分析", 2)
para("TrafficLens 面向课程演示与轻量交通调查场景，核心需求包括：（1）支持视频文件与摄像头输入，按配置过滤 car、motorcycle、bus、truck 四类车辆；（2）能够在同一画面布设多条虚拟线圈，分别统计每条线圈两个方向的流量，并按车型累计；（3）支持车辆轨迹跟踪与防重复计数，避免因检测抖动在计数线附近多次触发；（4）支持双线圈测速与超速标记；（5）输出可直接观看的标注视频、机器可读的事件表与汇总报告；（6）提供参数可调的交互界面，线圈位置、标定距离、限速和置信度阈值无需修改代码即可调整。")
para("非功能需求包括：在主流笔记本 GPU 上处理 720p 视频达到实时（不低于 25 帧/秒）；核心计数逻辑不依赖深度学习框架，可独立单元测试；项目结构清晰，可在 Windows 与 Linux 上复现；默认配置与示例素材随仓库提供，便于他人快速运行。")
heading("3.2　总体架构", 2)
para("系统采用“配置层—检测跟踪层—计数引擎—可视化分析—交互层”的分层结构，总体架构如图1所示。输入视频与 YAML 配置进入流水线后，YOLO11 检测器与 ByteTrack 跟踪器对每帧输出带 track_id 的车辆检测框；计数引擎 LineCounter 读取检测框中心轨迹，在虚拟线圈上完成越线与测速判定，并维护事件列表与聚合统计；渲染器把当前帧、轨迹和计数状态合成为标注帧，分析模块根据事件生成图表；最终结果可由命令行或 Streamlit 工作台读取和下载。")
figure("architecture.png", "图1　TrafficLens 系统总体架构", 15.5)
heading("3.3　模块划分与数据流", 2)
para("项目代码按职责拆分为配置、计数、绘制、分析、流水线与交互六个部分，主要文件及其职责如表3所示。")
table(
    "表3　项目模块划分",
    ["文件或模块", "主要职责", "关键接口或输出"],
    [
        ["trafficlens/config.py", "加载 YAML 配置，校验线圈与测速区间；定义 LineSpec、SpeedZoneSpec", "Config、load_config"],
        ["trafficlens/counter.py", "纯 Python 计数状态机：EMA 平滑、越线判定、方向与车型统计、双线圈测速", "Detection、LineCounter.update、summary"],
        ["trafficlens/drawing.py", "OpenCV 渲染：轨迹、虚拟线圈、闪光、检测框、HUD、事件滚动条", "annotate_frame"],
        ["trafficlens/analytics.py", "matplotlib 深色看板：方向环图、车型条形图、累计曲线、车速分布", "make_charts、dashboard.png"],
        ["trafficlens/pipeline.py", "串联 YOLO11、ByteTrack、计数器与渲染；导出 CSV、JSON 与视频", "run_analysis"],
        ["trafficlens/cli.py", "命令行入口：analyze 与 live 子命令", "python -m trafficlens analyze"],
        ["app.py", "Streamlit 工作台：上传视频、参数调节、进度显示、结果展示与下载", "streamlit run app.py"],
        ["scripts/benchmark.py", "模型与设备基准测试", "benchmark.csv、benchmark.png"],
        ["tests/test_counter.py", "几何与状态机单元测试（7 项）", "pytest -q"],
    ],
    widths=[4.0, 7.2, 4.8],
    aligns=["left", "left", "left"],
)
para("数据流上，每个检测框被转换为包含 track_id、类别、置信度和边界框坐标的 Detection 对象；LineCounter 为每条轨迹维护 TrackState，包括平滑中心、历史轨迹点、对每条线圈的上一帧侧符号、已越线记录以及估算车速。每次越线生成一条事件字典，字段包括 event_id、frame、time_s、track_id、class_name、confidence、line_id、direction、speed_kmh、overspeed、zone_id、x、y；事件同时用于计数聚合、CSV 导出、视频 HUD 与图表绘制。")
heading("3.4　配置设计", 2)
para("系统使用 YAML 配置文件描述模型、推理参数、绘制开关、虚拟线圈与测速区间。线圈端点采用归一化坐标（x、y 取 0～1），与视频分辨率解耦；若更换视频分辨率，只要画面构图相近即可复用同一套配置。配置片段如下所示。")
code_block(
    """
lines:
  - id: left_gate
    start: [0.08, 0.60]
    end: [0.42, 0.60]
    count: true
    a2b_label: toward
    b2a_label: away
speed_zones:
  - id: left_speed
    first_line: left_far
    second_line: left_gate
    distance_m: 22.0
    limit_kmh: 100.0
"""
)
para("其中 count 区分计数线圈与仅用于测速的辅助线圈；a2b_label 与 b2a_label 分别定义叉积符号由负变正、由正变负时对应的方向名称；speed_zones 通过 first_line 与 second_line 指定车辆依次穿过的两条线圈，distance_m 为两条线圈之间的道路实际距离，limit_kmh 用于超速判定。")

# ------------------------------------------------------------------ 4 Implementation
heading("4　核心算法设计与实现", 1, page_break=True)
heading("4.1　车辆检测与轨迹输入", 2)
para("视频按配置缩放到 1280×720 后逐帧送入 YOLO11n，推理尺寸 imgsz=960，置信度阈值 conf=0.25，NMS 的 IoU 阈值 0.5，类别过滤为 COCO 的 car（2）、motorcycle（3）、bus（5）、truck（7）[[5]]。跟踪阶段调用 model.track(..., persist=True, tracker=\"bytetrack.yaml\")，返回的每个检测框除类别与置信度外还带有 track_id[[2,4]]。为排除模型首次加载与 CUDA 初始化的固定开销，流水线在开始计时前用首帧执行一次预热前向；随后逐帧记录推理耗时、流水线耗时与最近 30 帧的平滑帧率。未获得 track_id 的检测框（跟踪器尚未确认的新目标）不进入计数状态机，只参与渲染。")
heading("4.2　轨迹平滑与越线判定", 2)
para("设第 t 帧检测框中心为 c_t，轨迹平滑中心为 s_t，采用指数滑动平均抑制检测框抖动：")
equation(
    [
        ("s", "i"),
        ("t", "sub"),
        (" = ", "n"),
        ("s", "i"),
        ("t−1", "sub"),
        (" + ", "n"),
        ("α", "i"),
        ("(", "n"),
        ("c", "i"),
        ("t", "sub"),
        (" − ", "n"),
        ("s", "i"),
        ("t−1", "sub"),
        (")", "n"),
    ],
    1,
)
para("其中平滑系数 α 取 0.55。平滑后的轨迹中心用于越线判定，原始检测框仍用于显示，二者互不影响。对像素坐标系中的一条虚拟线圈 A→B，定义点 P 的侧符号为：")
equation(
    [
        ("f", "i"),
        ("(", "n"),
        ("P", "i"),
        (") = (", "n"),
        ("B", "i"),
        ("x", "sub"),
        (" − ", "n"),
        ("A", "i"),
        ("x", "sub"),
        (")( ", "n"),
        ("P", "i"),
        ("y", "sub"),
        (" − ", "n"),
        ("A", "i"),
        ("y", "sub"),
        (") − (", "n"),
        ("B", "i"),
        ("y", "sub"),
        (" − ", "n"),
        ("A", "i"),
        ("y", "sub"),
        (")( ", "n"),
        ("P", "i"),
        ("x", "sub"),
        (" − ", "n"),
        ("A", "i"),
        ("x", "sub"),
        (")", "n"),
    ],
    2,
)
para("当轨迹相邻两次平滑中心的侧符号异号时，只能说明轨迹跨过了线圈所在直线，还需要排除“在线圈延长线之外跨过”的情况。本文进一步检查线圈两端点 A、B 是否位于轨迹线段的两侧，即 sign(f_traj(A))≠sign(f_traj(B))（允许端点为 0）；只有两个条件同时满足才判定为有效越线。若上一帧 f<0、当前帧 f>0，记为 A→B 方向；反之记为 B→A 方向，再根据线圈配置映射为 toward 或 away。越线点由线性插值 t=f_{t−1}/(f_{t−1}−f_t) 计算，用于在视频中绘制闪光圆环与“+1 车型”提示。")
para("为防止同一轨迹重复计数，LineCounter 在 TrackState.crossed 中记录该轨迹已经越过的线圈 ID，一旦记录便不再对同一条线圈触发；当车辆在计数线附近来回抖动时也不会重复累加。若跟踪器因遮挡丢失目标超过 6 帧后重新出现，则重置该轨迹的侧符号而不做跨帧越线判断，避免“瞬移”造成误计。若轨迹中心恰好落在直线上（侧符号为 0），本帧不更新符号，等待下一帧出现明确侧别后再判定。")
heading("4.3　分车型统计与类别稳定", 2)
para("检测器在远距离或遮挡时可能在 car 与 truck 之间短暂跳变。为避免单帧误分类影响统计，TrackState 使用长度为 9 的类别历史队列，按多数投票确定轨迹类别，票数相同时取最近一帧的类别；越线事件使用投票后的类别。计数结果按三层聚合：全局（总数、分方向、分车型）、按线圈（各方向计数、各车型计数、方向×车型交叉计数）以及逐事件记录。方向标签由配置给出，默认左、右两条车行道分别监测驶向镜头（toward）与驶离镜头（away）的车辆。")
heading("4.4　双虚拟线圈测速与超速判定", 2)
para("对每条计数线圈，若配置中存在以它为第二条线圈的测速区间，则查询该轨迹越过第一条线圈的时刻 t1。设车辆越过计数线圈的时刻为 t2，两条线圈之间的标定距离为 D，则估算车速为：")
equation(
    [
        ("v", "i"),
        (" = 3.6 × ", "n"),
        ("D", "i"),
        (" / (", "n"),
        ("t", "i"),
        ("2", "sub"),
        (" − ", "n"),
        ("t", "i"),
        ("1", "sub"),
        (")", "n"),
    ],
    3,
)
para("其中 v 的单位为 km/h，D 的单位为 m，时间差 Δt=t2−t1 的单位为 s。仅当 0.05 s<Δt≤8 s 时计算车速，并设置 v≤2.5×限速的合理性上限，以过滤跟踪 ID 错配等异常。计算得到的车速写入事件字段 speed_kmh 与 overspeed；若超过 limit_kmh，则 overspeed 为 true，并在视频中以红色标签和红色事件条目提示。需要指出，演示视频并未实地测量两条线圈之间的真实距离，配置中的 22 m 是示例标定值，因此本文车速结果用于验证方法可行性，不能直接当作真实交通测速数据。")
heading("4.5　可视化与交互实现", 2)
para("渲染器基于 OpenCV 绘制每一帧[[7]]。轨迹采用加色混合生成霓虹效果，并按车型着色；检测框由细边矩形与四角加粗线段组成，标签显示轨迹 ID、车型、置信度与已测得的车速；计数线圈使用彩色发光线条并在线旁显示方向计数，测速辅助线圈使用黄色虚线并标注标定距离；发生越线时在越线点绘制扩散圆环与“+1 车型”浮动文字；左上角 HUD 实时显示总车流、双向计数、四类车型数量、帧率与处理进度，右上角事件滚动条显示最近四条越线记录。为避免已丢失轨迹留下“残影框”，渲染时仅绘制最近 12 帧内仍被跟踪器更新的轨迹，LineCounter 每 150 帧清理一次超过 450 帧未更新的状态。")
para("OpenCV 的 mp4v 编码在部分浏览器与播放器中兼容性差，因此流水线先写出临时 mp4v 文件，再调用 imageio-ffmpeg 提供的 FFmpeg 转为 H.264（yuv420p、faststart），保证标注视频可在浏览器与 Streamlit 页面内直接播放。统计看板由 matplotlib 生成：左上为方向环图，右上为车型横向条形图，左下为累计车流量阶梯曲线，右下在有车速样本时显示车速分布与限速线，否则显示每 2 秒流量分布。图表采用深色配色，中文标签通过选择系统已安装的微软雅黑字体渲染。")
para("Streamlit 工作台（app.py）提供视频来源选择（内置演示视频或上传本地视频）、模型选择、置信度与推理尺寸调节、两条计数线纵向位置滑块、双线圈标定距离与限速滑块、分析范围与视频导出开关[[8]]。点击“开始分析”后，程序在临时目录中运行同一套 run_analysis() 流水线，通过进度回调更新进度条，完成后以指标卡、视频播放器、图表、事件表和下载按钮展示结果。由于界面直接复用流水线函数，命令行与 Web 两种入口得到的结果保持一致。")
heading("4.6　关键实现问题与处理", 2)
para("开发过程中遇到的问题及处理方式如表4所示。")
table(
    "表4　关键实现问题与处理",
    ["问题现象", "原因分析", "处理方式"],
    [
        ["pip 安装的 torch 为 CPU 版，CUDA 不可用", "PyPI 默认提供 CPU 构建", "从 PyTorch 官方 cu128 索引安装 torch 2.11.0+cu128 与 torchvision 0.26.0+cu128，验证 CUDA 可用"],
        ["GitHub Raw 下载视频或权重时连接重置", "网络到 GitHub 重定向地址不稳定", "使用镜像地址与官方资源地址，并在下载脚本中配置多源回退"],
        ["YAML 配置文件解析失败", "文件开头误写入 Python 风格文档字符串", "改为 # 注释后通过 yaml.safe_load 加载"],
        ["视频中已离开画面的车辆检测框长期停留", "绘制函数遍历历史轨迹，未过滤失跟踪目标", "渲染时跳过 last_frame 超过 12 帧的轨迹，并定期清理过期 TrackState"],
        ["标注视频无法在 Streamlit 中播放", "OpenCV mp4v 编码不被浏览器支持", "写出临时 mp4v 后经 FFmpeg 转码为 H.264/yuv420p"],
        ["计数线附近车辆抖动导致重复触发", "检测框中心在直线两侧轻微震荡", "轨迹中心 EMA 平滑、一次性计数标记、侧符号为 0 时暂缓判定"],
    ],
    widths=[4.8, 4.5, 6.7],
    aligns=["left", "left", "left"],
)

# ------------------------------------------------------------------ 5 Experiments setup
heading("5　实验环境与方案", 1, page_break=True)
heading("5.1　实验环境", 2)
para("实验在本地 Windows 11 笔记本电脑上完成，硬件与软件版本如表5所示。项目使用独立 Python 虚拟环境（.venv），避免与系统环境中的其他包冲突。")
table(
    "表5　实验硬件与软件环境",
    ["类别", "配置"],
    [
        ["操作系统", "Windows 11 家庭版 中文版（10.0.26300）"],
        ["CPU", "Intel Core i7-14650HX（16 核 24 线程）"],
        ["内存", "31.8 GB"],
        ["GPU", "NVIDIA GeForce RTX 4060 Laptop GPU（8 GB 显存）"],
        ["Python", "3.13.3"],
        ["PyTorch / torchvision", "2.11.0+cu128 / 0.26.0+cu128"],
        ["Ultralytics", "8.4.254"],
        ["OpenCV", "opencv-python 5.1.0.95（cv2 5.1.0）"],
        ["NumPy / pandas / matplotlib", "2.5.5 / 3.1.2 / 3.11.2"],
        ["Streamlit / PyYAML", "1.69.0 / 6.0.5"],
        ["视频转码后端", "imageio-ffmpeg（FFmpeg）"],
    ],
    widths=[4.5, 11.5],
    aligns=["left", "left"],
)
heading("5.2　环境配置与运行流程", 2)
para("环境配置与复现命令如下。首先创建虚拟环境并按 PyTorch 官方索引安装 GPU 版本，再安装 requirements.txt 中的其余依赖；随后运行资源脚本下载 YOLO11 权重并将 4K 演示视频转码为 720p，最后运行命令行分析、Streamlit 工作台与单元测试。")
code_block(
    """
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install torch==2.11.0+cu128 torchvision==0.26.0+cu128 ^
  --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
python scripts/download_assets.py
python -m trafficlens analyze --source assets/vehicles_720p.mp4 ^
  --config configs/highway_demo.yaml --output outputs/demo
streamlit run app.py
python -m pytest -q
"""
)
para("原项目示例验证使用如下语句：YOLO(\"weights/yolo11n.pt\").predict(frame, imgsz=960, conf=0.25, classes=[2,3,5,7]) 在演示视频首帧检出 5 个车辆框（4 辆轿车、1 辆卡车），model.track(..., persist=True) 在连续帧中返回稳定的 track_id，说明原开源项目的检测与跟踪接口工作正常。在此基础上再运行 python -m trafficlens analyze 命令，即可得到扩展后的计数、测速与可视化结果。")
heading("5.3　测试视频与虚拟线圈布设", 2)
para("实验视频取自 Roboflow Supervision 开源文档提供的车辆越线计数示例素材 vehicles.mp4[[6]]，原始分辨率为 3840×2160、25 帧/秒、共 538 帧（21.52 s）。为降低显存占用与推理时间，使用 FFmpeg 按 Lanczos 插值缩放为 1280×720 H.264 视频（4.12 MB），场景为一段带有中央隔离带的双向高速公路：画面左侧车流驶向镜头（在画面中向下运动），右侧车流驶离镜头（向上运动）。虚拟线圈布设如表6所示，归一化坐标以画面左上角为原点。")
table(
    "表6　演示视频的虚拟线圈布设",
    ["线圈 ID", "名称", "起点 (x, y)", "终点 (x, y)", "是否计数", "方向标签", "作用"],
    [
        ["left_far", "SPEED REF L", "(0.29, 0.46)", "(0.425, 0.46)", "否（虚线）", "—", "左侧测速第一线圈"],
        ["left_gate", "LEFT GATE", "(0.08, 0.60)", "(0.42, 0.60)", "是", "A→B toward；B→A away", "左侧计数与测速第二线圈"],
        ["right_near", "SPEED REF R", "(0.545, 0.70)", "(0.99, 0.70)", "否（虚线）", "—", "右侧测速第一线圈"],
        ["right_gate", "RIGHT GATE", "(0.55, 0.58)", "(0.98, 0.58)", "是", "A→B toward；B→A away", "右侧计数与测速第二线圈"],
    ],
    widths=[1.8, 2.4, 2.2, 2.3, 1.9, 2.8, 2.6],
    aligns=["center", "left", "center", "center", "center", "left", "left"],
)
para("测速区间配置为 left_far→left_gate 与 right_near→right_gate，标定距离均设为 22.0 m，限速 100 km/h。图2为标注视频第 416 帧（16.64 s）的截图，可见左侧计数线与测速参考线、右侧计数线与测速参考线、实时 HUD 与事件滚动条。")
figure("frame_416.jpg", "图2　标注视频关键帧（第 416 帧，右侧白色轿车即将越过计数线）", 15.5)
heading("5.4　实验设计", 2)
para("实验分为四组：（1）计数准确性实验：在默认配置（YOLO11n、conf=0.25、imgsz=960）下处理完整视频，统计总量、方向、车型与分线结果，并以每秒 1 帧抽取的 22 帧关键画面进行人工核对；（2）测速与超速实验：分析 6 个双线圈测速样本的分布，并检查超速事件在视频与事件表中的标记；（3）一致性与性能实验：分别用 conf=0.15、YOLO11s 复跑完整视频，比较计数与测速结果；以前 150 帧为负载，对比 YOLO11n/YOLO11s 在 GPU 上以及 YOLO11n 在 CPU 上的流水线帧率、跟踪推理帧率与纯模型前向帧率；（4）软件测试：运行 pytest 单元测试，并在 Streamlit 工作台完成一次端到端分析。性能实验不写视频文件、关闭事件滚动条，仅保留检测、跟踪、计数与帧渲染，以隔离视频编码开销。")

# ------------------------------------------------------------------ 6 Results
heading("6　实验结果与分析", 1, page_break=True)
heading("6.1　原项目运行与功能验证", 2)
para("原项目环境与示例首先得到验证：CUDA 版 PyTorch 正常识别 RTX 4060 Laptop GPU，YOLO11n 首帧推理检出 4 辆轿车与 1 辆卡车，连续帧跟踪能够为每辆车分配 track_id。原示例仅输出检测框与跟踪编号，本文的 TrafficLens 在此基础上增加了计数线、方向统计、测速、HUD、导出与 Web 界面，后续结果均来自扩展后的完整流水线。")
heading("6.2　车辆计数结果", 2)
para("使用默认配置处理 538 帧视频，端到端耗时 13.41 s，流水线帧率 40.1 帧/秒，模型推理帧率 84.7 帧/秒。共统计 10 辆次：驶向镜头 7 辆、驶离镜头 3 辆；轿车 8 辆、卡车 2 辆、客车与摩托车为 0。分车道统计如表7所示，左侧计数线 left_gate 统计到 7 辆（轿车 5、卡车 2，均为 toward），右侧计数线 right_gate 统计到 3 辆（均为轿车、away）。所有 10 条越线事件的时间、轨迹 ID、车型、方向、置信度与估算车速如表8所示，对应的事件表与汇总文件分别保存在 outputs/demo/events.csv 与 summary.json 中。")
table(
    "表7　分车道、方向与车型统计结果",
    ["计数线", "toward", "away", "合计", "car", "truck", "bus", "motorcycle"],
    [
        ["left_gate", "7", "0", "7", "5", "2", "0", "0"],
        ["right_gate", "0", "3", "3", "3", "0", "0", "0"],
        ["合计", "7", "3", "10", "8", "2", "0", "0"],
    ],
    widths=[3.0, 1.8, 1.8, 1.6, 1.7, 1.8, 1.7, 1.6],
    aligns=["center"] * 8,
)
table(
    "表8　全部越线事件明细",
    ["序号", "时间/s", "轨迹 ID", "车型", "计数线", "方向", "置信度", "车速/(km/h)", "超速"],
    [
        ["1", "0.52", "1", "car", "right_gate", "away", "0.855", "—", "否"],
        ["2", "0.68", "3", "car", "left_gate", "toward", "0.664", "—", "否"],
        ["3", "1.04", "10", "car", "left_gate", "toward", "0.494", "—", "否"],
        ["4", "1.24", "2", "truck", "left_gate", "toward", "0.828", "—", "否"],
        ["5", "3.00", "20", "car", "right_gate", "away", "0.851", "99.0", "否"],
        ["6", "8.64", "17", "car", "left_gate", "toward", "0.827", "42.1", "否"],
        ["7", "14.16", "37", "car", "left_gate", "toward", "0.804", "40.4", "否"],
        ["8", "16.68", "67", "car", "right_gate", "away", "0.849", "116.5", "是"],
        ["9", "17.88", "34", "truck", "left_gate", "toward", "0.867", "35.4", "否"],
        ["10", "19.60", "66", "car", "left_gate", "toward", "0.765", "33.0", "否"],
    ],
    widths=[1.1, 1.5, 1.5, 1.4, 2.3, 1.7, 1.7, 2.3, 1.2],
    aligns=["center"] * 9,
)
para("图3为自动生成的车流分析看板，图4为第 495 帧截图，可见总车流已达 10 辆次，右侧白色轿车 #67 因估算车速 116.5 km/h 超过 100 km/h 限速而以红色标签与红色事件条目显示。为核对计数结果，按每秒 1 帧抽取原视频的 22 个关键画面进行人工计数：左侧车道在 1.24 s 前有 3 辆车越线，其后在 8.64 s、14.16 s、17.88 s 与 19.60 s 各有一辆车越线，共 7 辆次（含 2 辆卡车）；右侧车道在 0.52 s、3.00 s 与 16.68 s 各有一辆车越线，共 3 辆次。人工核对与系统输出在总量、方向、车道和车型上均一致，未发现重复计数或漏计。")
figure("dashboard.png", "图3　车流分析看板（方向分布、车型分布、累计车流量曲线与车速分布）", 15.5)
figure("frame_495.jpg", "图4　超速事件标注截图（第 495 帧，右侧轿车 #67 估算车速 116.5 km/h）", 15.5)
heading("6.3　车速估算结果", 2)
para("在 10 辆次中，有 6 辆次同时穿过各自行车道的两条线圈，获得有效车速样本（表8中车速列非“—”的 6 条）：最大 116.5 km/h，最小 33.0 km/h，均值 61.1 km/h，中位数 41.3 km/h，95 分位数 112.1 km/h；超过 100 km/h 限速的样本 1 个（事件 #8，白色轿车，116.5 km/h）。从方向看，右侧驶离镜头的两辆轿车估算车速为 99.0 km/h 与 116.5 km/h，左侧驶向镜头的四辆车为 42.1、40.4、35.4 与 33.0 km/h。左侧结果整体偏低，一方面与货车限速和跟车减速有关，另一方面也受到固定标定距离 22 m 与透视压缩的影响：视频未提供经过测量的道路标尺，22 m 仅是配置文件中的假设值，若实际距离更大，估算车速会按比例增大。因此本实验能够证明双线圈时间差测速流程与超速标记可以正常工作，但车速绝对值只具有方法演示意义；后续可通过在路面上选取已知长度的车道虚线或实地测量两点距离进行标定，并结合单应性变换把像素坐标映射到道路平面后再计算速度。")
heading("6.4　性能与模型对比", 2)
para("在相同输入（前 150 帧、1280×720、imgsz=960，不写视频）下，三种配置的基准结果如表9所示，图5为对应的柱状对比图。YOLO11n 在 GPU 上的流水线帧率为 49.7 帧/秒，跟踪推理帧率为 92.3 帧/秒，纯模型前向帧率为 119.8 帧/秒；YOLO11s 参数量约为 YOLO11n 的 3.6 倍，纯前向帧率降至 105.5 帧/秒，但流水线帧率仍有 46.7 帧/秒，仅比 YOLO11n 低约 6%。这说明在该规模输入下，流水线瓶颈主要来自 Python 层的跟踪关联、绘制与结果转换，而不是 GPU 上的网络前向计算；因此对实时性要求不苛刻时，使用精度更高的 YOLO11s 增加的时延有限。YOLO11n 在 CPU 上的流水线帧率仅为 16.0 帧/秒，约为 GPU 的三分之一，难以满足 25 帧/秒源视频的实时处理；这也说明在条件允许时配置 CUDA 版 PyTorch 是值得的。三种配置在 150 帧内均统计到 5 辆次（3 辆 toward、2 辆 away），结果一致。")
table(
    "表9　模型与设备性能对比（前 150 帧，imgsz=960）",
    ["配置", "参数量/M", "权重/MB", "流水线 FPS", "跟踪推理 FPS", "纯前向 FPS", "耗时/s", "150 帧事件数"],
    [
        ["YOLO11n · GPU", "2.62", "5.61", "49.7", "92.3", "119.8", "3.016", "5"],
        ["YOLO11s · GPU", "9.46", "19.31", "46.7", "83.7", "105.5", "3.212", "5"],
        ["YOLO11n · CPU", "2.62", "5.61", "16.0", "19.9", "18.5", "9.368", "5"],
    ],
    widths=[2.9, 1.7, 1.7, 2.0, 2.1, 1.9, 1.6, 2.1],
    aligns=["left", "center", "center", "center", "center", "center", "center", "center"],
)
para("需要说明，以上每项配置仅运行一次，帧率受 GPU 功耗、系统负载与预热影响存在约 ±5% 的波动；CPU 的“纯前向 FPS”略低于“跟踪推理 FPS”也属于单次测量波动。完整 538 帧演示（含标注视频写入与 H.264 转码）的端到端帧率为 40.1 帧/秒，高于 25 帧/秒源帧率，说明系统对 720p 视频具备实时处理能力。")
figure("benchmark.png", "图5　模型与设备性能对比（前 150 帧，imgsz=960）", 15.5)
heading("6.5　一致性复核、软件测试与 Web 实测", 2)
para("为检验结果稳定性，分别降低置信度阈值与更换更大模型对完整视频复跑，结果如表10所示。YOLO11n 在 conf=0.15 时统计结果与默认配置完全相同（10 辆次，7/3，轿车 8、卡车 2，测速样本 6 个，均值 61.1 km/h）；YOLO11s 在 conf=0.25 时同样统计到 10 辆次、7/3、轿车 8、卡车 2、测速样本 6 个，均值 60.9 km/h，95 分位数 112.1 km/h。三种配置在总量、方向、车型和超速数量上均一致，说明结果不依赖于特定阈值或单一模型规模。")
table(
    "表10　不同模型与阈值下的一致性复核",
    ["配置", "总车次", "toward", "away", "car", "truck", "测速样本", "均值/(km/h)", "超速"],
    [
        ["YOLO11n, conf=0.25（默认）", "10", "7", "3", "8", "2", "6", "61.1", "1"],
        ["YOLO11n, conf=0.15", "10", "7", "3", "8", "2", "6", "61.1", "1"],
        ["YOLO11s, conf=0.25", "10", "7", "3", "8", "2", "6", "60.9", "1"],
    ],
    widths=[4.2, 1.4, 1.4, 1.3, 1.2, 1.2, 1.6, 2.0, 1.3],
    aligns=["left", "center", "center", "center", "center", "center", "center", "center", "center"],
)
para("单元测试 tests/test_counter.py 共 7 项，覆盖向下越线单次计数与回抖抑制、向上越线方向判定、线圈延长线之外越线忽略、长间隔瞬移忽略、缺失 track_id 跳过、双线圈测速与超速判定、类别多数投票，全部通过（pytest 输出 7 passed，耗时约 0.15 s）。在 Streamlit 工作台中进行端到端实测：使用内置演示视频与默认参数点击“开始分析”，总耗时 15.1 s，页面显示总车流量 10 辆、toward 7 辆、away 3 辆、平均估算车速 61.1 km/h、超速 1 辆、处理帧率 39.6 FPS，标注视频在页面播放器中正常加载（时长 21.52 s），事件表与下载按钮均可用，Web 端结果与命令行一致。")
heading("6.6　讨论与局限", 2)
para("本系统仍存在以下局限。第一，虚拟线圈的布设依赖人工按画面选取，场景更换或摄像机移动后需要重新配置；后续可以结合车道线检测自动生成线圈位置。第二，测速使用固定标定距离与平面像素近似，未进行透视校正，只适合作为方法演示；可通过逆透视变换与实地标定提高精度。第三，ByteTrack 在严重遮挡或目标合并时可能发生 ID 切换，导致漏计或重复计数；单元测试仅覆盖几何与状态逻辑，尚未在带标注的公开数据集上计算多目标跟踪指标与计数误差。第四，实验视频为白天、天气良好的高速公路场景，夜间、雨雾和拥挤交叉口的表现需要更多数据验证。第五，系统当前以单路视频离线处理为主，live 模式仅提供本机窗口预览，尚未支持多路视频流并发与远程告警推送。")

# ------------------------------------------------------------------ 7 Conclusion
heading("7　总结与展望", 1, page_break=True)
para("本文以 Ultralytics YOLO 开源项目为基础，完成了环境配置、原始示例验证与一层完整的车辆流量分析扩展。TrafficLens 将 YOLO11 检测、ByteTrack 跟踪、虚拟线圈计数、双线圈测速、可视化、数据导出与 Streamlit 交互工作台组合为一个可复现的工程：在 538 帧 720p 高速视频上，系统以 40.1 帧/秒完成端到端处理并统计到 10 辆次，计数结果与人工核对、不同置信度阈值及 YOLO11s 复跑一致，7 项单元测试全部通过；性能实验量化了 GPU 加速与模型规模对吞吐率的影响。")
para("后续工作可以从三个方向推进：一是引入单应性标定与车道线自动识别，使线圈位置、标定距离和速度估计更加自动化、精确；二是引入更强的重识别跟踪或跨帧关联策略，并在 UA-DETRAC 等带标注交通数据集上评估计数准确率与 ID 切换；三是将模型导出为 ONNX 或 TensorRT 并部署到边缘设备，结合阈值告警、历史数据存储和多路视频流，形成可实际部署的道路流量监测原型。")

# ------------------------------------------------------------------ References
heading("参考文献", 1, page_break=True)
refs = [
    "[1] Ultralytics. Ultralytics YOLO: State-of-the-art object detection and tracking[EB/OL]. [2026-12-23]. https://github.com/ultralytics/ultralytics.",
    "[2] Ultralytics. Ultralytics YOLO Documentation[EB/OL]. [2026-12-23]. https://docs.ultralytics.com/.",
    "[3] KHANAM R, HUSSAIN M. YOLOv11: An overview of the key architectural enhancements[EB/OL]. arXiv:2410.17725, 2024[2026-12-23]. https://arxiv.org/abs/2410.17725.",
    "[4] ZHANG Y, SUN P, JIANG Y, et al. ByteTrack: Multi-object tracking by associating every detection box[C]//Proceedings of the European Conference on Computer Vision (ECCV). Cham: Springer, 2022: 1-21.",
    "[5] LIN T Y, MAIRE M, BELONGIE S, et al. Microsoft COCO: Common objects in context[C]//Computer Vision – ECCV 2014. Cham: Springer, 2014: 740-755.",
    "[6] Roboflow. Supervision documentation: Count objects crossing the line[EB/OL]. [2026-12-23]. https://supervision.roboflow.com/develop/notebooks/count-objects-crossing-the-line/. 示例视频: https://media.roboflow.com/supervision/video-examples/vehicles.mp4.",
    "[7] OpenCV. OpenCV Documentation[EB/OL]. [2026-12-23]. https://docs.opencv.org/.",
    "[8] Streamlit. Streamlit Documentation[EB/OL]. [2026-12-23]. https://docs.streamlit.io/.",
]
for ref in refs:
    p = doc.add_paragraph(style="ReferenceEntry")
    p.add_run(ref)

# ------------------------------------------------------------------ Appendix A
heading("附录A　项目目录结构与运行命令", 1, page_break=True)
para("TrafficLens 项目的目录结构如下所示（省略 .venv 等本地环境目录）。")
code_block(
    """
TrafficLens/
├── app.py                     # Streamlit 工作台
├── configs/highway_demo.yaml  # 演示视频的线圈与测速配置
├── trafficlens/
│   ├── config.py              # 配置对象与 YAML 加载
│   ├── counter.py             # 多线双向计数与双线圈测速状态机
│   ├── drawing.py             # OpenCV 渲染与 HUD
│   ├── analytics.py           # matplotlib 统计看板
│   ├── pipeline.py            # 检测/跟踪/计数/导出流水线
│   └── cli.py                 # analyze / live 命令行
├── scripts/
│   ├── download_assets.py     # 下载演示视频与权重，生成 720p 素材
│   ├── benchmark.py           # 模型与设备基准测试
│   ├── make_diagrams.py       # 生成系统架构图
│   └── build_report.py        # 生成本实验报告
├── tests/test_counter.py      # 7 项几何/状态机单元测试
├── weights/                   # yolo11n.pt / yolo11s.pt
├── assets/                    # 演示视频（720p）等素材
├── outputs/                   # demo 与 benchmark 运行结果
├── docs/                      # 实验报告与图片
├── requirements.txt
└── README.md
"""
)
para("常用运行命令如下：")
code_block(
    """
python -m trafficlens analyze --source assets/vehicles_720p.mp4 ^
  --config configs/highway_demo.yaml --output outputs/demo
python -m trafficlens analyze --source assets/vehicles_720p.mp4 ^
  --model yolo11s.pt --conf 0.25 --no-video --output outputs/check_s
python scripts/benchmark.py --frames 150 --models yolo11n.pt yolo11s.pt --cpu
python -m pytest -q
streamlit run app.py
"""
)

# ------------------------------------------------------------------ Appendix B
heading("附录B　提交材料清单与 GitHub 上传步骤", 1, page_break=True)
para("本任务要求的最终提交物包括 GitHub 项目地址、代码、运行演示与实验报告。课程提交前需由作者本人将 TrafficLens 目录推送至自己的 GitHub 账号，仓库地址格式为 https://github.com/<用户名>/TrafficLens；上传后请将 README.md 与本附录中的占位地址替换为实际仓库地址。提交材料清单如下：")
para("（1）代码：TrafficLens 目录下的全部源码、配置文件、脚本与单元测试；")
para("（2）运行演示：outputs/demo/annotated.mp4（21.52 s 标注视频）、outputs/demo/charts/dashboard.png、outputs/demo/events.csv、outputs/demo/summary.json，以及 outputs/benchmark/benchmark.png 与 benchmark.csv；")
para("（3）实验报告：docs/实验报告.docx（本文件）；")
para("（4）项目说明：README.md（含项目简介、功能特性、环境配置、运行命令、结果摘要与致谢）。")
para("创建本地 Git 仓库并推送到 GitHub 的命令如下（在 TrafficLens 目录下执行）：")
code_block(
    """
cd TrafficLens
git init -b main
git add .
git commit -m "feat: TrafficLens vehicle counting and speed analytics v1.0"
git remote add origin https://github.com/<你的用户名>/TrafficLens.git
git push -u origin main
"""
)
para("注意：仓库中的 .gitignore 已排除 .venv、缓存和临时文件；如网络访问 GitHub 较慢，可先配置代理或使用 SSH 地址。推送完成后，在 GitHub 仓库页面确认代码、演示视频、图表与 docs/实验报告.docx 均已上传，再将仓库链接填写到课程提交平台。")

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(str(OUT))
print(f"Saved: {OUT}")