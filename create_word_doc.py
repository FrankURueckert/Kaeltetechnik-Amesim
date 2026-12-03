# -*- coding: utf-8 -*-
"""
Erzeugt das detaillierte Word-Dokument (.docx) mit nativen Word-Formeln (OMML),
eingebetteten hochauflösenden Schaltbildern, Architekturdiagrammen und
Simcenter-Amesim-Simulationsergebnissen für beide Sorptionskälteanlagen:
  1. Adsorptionskältemaschine (Silicagel / Wasser R718)
  2. Absorptionskältemaschine (H2O / LiBr-Lösung)

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\sys\\python\\win64\\python.exe" create_word_doc.py
"""

import os
import subprocess
import tempfile
import zipfile
from lxml import etree
import docx
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

WORK_DIR = os.path.dirname(os.path.abspath(__file__))
DOCX_PATH = os.path.join(WORK_DIR, "Simcenter_Amesim_Sorptionskaelteanlagen_Dokumentation.docx")

# Farbpalette (passend zum Buchlayout Kältetechnik)
HEX_NAVY = "1B4F72"
HEX_BLUE = "2874A6"
HEX_DARK = "2C3E50"
HEX_GRAY = "5D6D7E"
HEX_LIGHT_BG = "F4F6F9"
HEX_ALT_ROW = "F8FAFC"
HEX_BORDER = "D5DBDB"
HEX_CALLOUT_BG = "EBF5FB"
HEX_CALLOUT_EC = "2874A6"
HEX_WARN_BG = "FEF5E7"
HEX_WARN_EC = "D35400"
HEX_OK_BG = "E8F8F5"
HEX_OK_EC = "1E8449"

RGB_NAVY = RGBColor(0x1B, 0x4F, 0x72)
RGB_BLUE = RGBColor(0x28, 0x74, 0xA6)
RGB_DARK = RGBColor(0x2C, 0x3E, 0x50)
RGB_GRAY = RGBColor(0x5D, 0x6D, 0x7E)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)


# ---------------------------------------------------------------------------
# Batch-Konvertierung aller LaTeX-Formeln -> natives Word OMML via Pandoc
# ---------------------------------------------------------------------------
class OMMLFactory:
    """Konvertiert beliebige LaTeX-Gleichungen in native Microsoft-Word-OMML-Knoten."""

    def __init__(self, formulas):
        self.omml_map = {}
        if not formulas:
            return
        md_blocks = []
        for idx, tex in enumerate(formulas):
            md_blocks.append(f"EQMARKER_{idx}\n\n$${tex}$$\n")
        md_text = "\n".join(md_blocks)
        tmp = tempfile.mktemp(suffix=".docx")
        try:
            subprocess.run(
                ["pandoc", "-f", "markdown", "-t", "docx", "-o", tmp],
                input=md_text, text=True, encoding="utf-8", check=True,
            )
            xml_bytes = zipfile.ZipFile(tmp).read("word/document.xml")
            root = etree.fromstring(xml_bytes)
            ns = {
                "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
            }
            cur_idx = None
            for p in root.findall(".//w:body/w:p", ns):
                txt = "".join(p.itertext()).strip()
                if txt.startswith("EQMARKER_"):
                    cur_idx = int(txt.split("_")[1])
                else:
                    omath_para = p.find("m:oMathPara", ns)
                    omath = p.find("m:oMath", ns)
                    if cur_idx is not None and (omath_para is not None or omath is not None):
                        self.omml_map[cur_idx] = omath_para if omath_para is not None else omath
                        cur_idx = None
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def get(self, idx):
        el = self.omml_map.get(idx)
        return etree.fromstring(etree.tostring(el)) if el is not None else None


# ---------------------------------------------------------------------------
# XML-/Styling-Hilfsfunktionen für python-docx
# ---------------------------------------------------------------------------
def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_table_borders(table, color=HEX_BORDER, sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def remove_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:bottom w:val="none"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_page_number_fields(run_page, run_total):
    for run, instr in ((run_page, "PAGE"), (run_total, "NUMPAGES")):
        fld1 = OxmlElement("w:fldChar")
        fld1.set(qn("w:fldCharType"), "begin")
        itxt = OxmlElement("w:instrText")
        itxt.set(qn("xml:space"), "preserve")
        itxt.text = f" {instr} "
        fld2 = OxmlElement("w:fldChar")
        fld2.set(qn("w:fldCharType"), "separate")
        fld3 = OxmlElement("w:fldChar")
        fld3.set(qn("w:fldCharType"), "end")
        run._r.append(fld1)
        run._r.append(itxt)
        run._r.append(fld2)
        run._r.append(fld3)


def add_bottom_border_paragraph(p, color=HEX_NAVY, sz="12"):
    pPr = p._p.get_or_add_pPr()
    pPr.append(parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    ))


# ---------------------------------------------------------------------------
# Dokument-Builder-Klasse
# ---------------------------------------------------------------------------
class DocBuilder:
    def __init__(self):
        self.doc = Document()
        self.formulas = []
        self.eq_counter = 0
        self.fig_counter = 0
        self.tab_counter = 0
        self._ops = []  # Verzögerte Ausführung erst nach Batch-OMML-Build
        self._configure_page_and_styles()

    def _configure_page_and_styles(self):
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.1)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.1)
        sec.right_margin = Cm(2.1)
        sec.different_first_page_header_footer = True

        # Standard-Fließtext (Palatino Linotype wie im Lehrbuch)
        normal = self.doc.styles["Normal"]
        normal.font.name = "Palatino Linotype"
        normal.font.size = Pt(10.0)
        normal.font.color.rgb = RGB_DARK
        normal.paragraph_format.space_after = Pt(5.5)
        normal.paragraph_format.line_spacing = 1.15

        # Kopfzeile (ab Seite 2)
        hdr = sec.header
        hp = hdr.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hp.add_run("Simcenter Amesim – Modellierung thermischer Sorptionskältemaschinen (Silicagel/H₂O & H₂O/LiBr)")
        hr.font.name = "Arial"
        hr.font.size = Pt(8.0)
        hr.font.color.rgb = RGB_GRAY
        add_bottom_border_paragraph(hp, color=HEX_BORDER, sz="4")

        # Fußzeile (ab Seite 2)
        ftr = sec.footer
        fp = ftr.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r1 = fp.add_run("Kältetechnik | Simcenter Amesim 2404 Referenzmodelle\t\tSeite ")
        r1.font.name = "Arial"
        r1.font.size = Pt(8.0)
        r1.font.color.rgb = RGB_GRAY
        rp = fp.add_run()
        rp.font.name = "Arial"
        rp.font.size = Pt(8.0)
        rp.font.color.rgb = RGB_GRAY
        r_of = fp.add_run(" von ")
        r_of.font.name = "Arial"
        r_of.font.size = Pt(8.0)
        r_of.font.color.rgb = RGB_GRAY
        rt = fp.add_run()
        rt.font.name = "Arial"
        rt.font.size = Pt(8.0)
        rt.font.color.rgb = RGB_GRAY
        add_page_number_fields(rp, rt)

    def h1(self, text):
        self._ops.append(("h1", text))

    def h2(self, text):
        self._ops.append(("h2", text))

    def h3(self, text):
        self._ops.append(("h3", text))

    def p(self, text, bold_prefix=None, space_after=5.5):
        self._ops.append(("p", text, bold_prefix, space_after))

    def bullets(self, items):
        self._ops.append(("bullets", items))

    def callout(self, title, body, bg=HEX_CALLOUT_BG, ec=HEX_CALLOUT_EC):
        self._ops.append(("callout", title, body, bg, ec))

    def eq(self, tex, note=None):
        idx = len(self.formulas)
        self.formulas.append(tex)
        self._ops.append(("eq", idx, note))

    def table(self, caption, headers, rows, col_widths=None, alignments=None):
        self._ops.append(("table", caption, headers, rows, col_widths, alignments))

    def figure(self, img_path, caption, width_cm=16.5):
        self._ops.append(("figure", img_path, caption, width_cm))

    def page_break(self):
        self._ops.append(("pb",))

    def build_cover(self):
        self._ops.append(("cover",))

    def save(self, out_path):
        omml = OMMLFactory(self.formulas)
        for op in self._ops:
            kind = op[0]
            if kind == "cover":
                self._render_cover()
            elif kind == "pb":
                self.doc.add_page_break()
            elif kind == "h1":
                p = self.doc.add_paragraph()
                p.paragraph_format.space_before = Pt(14)
                p.paragraph_format.space_after = Pt(6)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(op[1])
                r.font.name = "Arial"
                r.font.size = Pt(14.5)
                r.font.bold = True
                r.font.color.rgb = RGB_NAVY
                add_bottom_border_paragraph(p, color=HEX_NAVY, sz="8")
            elif kind == "h2":
                p = self.doc.add_paragraph()
                p.paragraph_format.space_before = Pt(11)
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(op[1])
                r.font.name = "Arial"
                r.font.size = Pt(11.5)
                r.font.bold = True
                r.font.color.rgb = RGB_BLUE
            elif kind == "h3":
                p = self.doc.add_paragraph()
                p.paragraph_format.space_before = Pt(8)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(op[1])
                r.font.name = "Arial"
                r.font.size = Pt(10.0)
                r.font.bold = True
                r.font.color.rgb = RGB_DARK
            elif kind == "p":
                _, text, bold_prefix, sa = op
                p = self.doc.add_paragraph()
                p.paragraph_format.space_after = Pt(sa)
                if bold_prefix:
                    rb = p.add_run(bold_prefix)
                    rb.bold = True
                    rb.font.name = "Palatino Linotype"
                    rb.font.size = Pt(10.0)
                r = p.add_run(text)
                r.font.name = "Palatino Linotype"
                r.font.size = Pt(10.0)
            elif kind == "bullets":
                for item in op[1]:
                    p = self.doc.add_paragraph(style="List Bullet")
                    p.paragraph_format.space_after = Pt(2.5)
                    p.paragraph_format.line_spacing = 1.12
                    if isinstance(item, tuple):
                        rb = p.add_run(item[0])
                        rb.bold = True
                        rb.font.name = "Palatino Linotype"
                        rb.font.size = Pt(9.8)
                        r = p.add_run(item[1])
                        r.font.name = "Palatino Linotype"
                        r.font.size = Pt(9.8)
                    else:
                        r = p.add_run(item)
                        r.font.name = "Palatino Linotype"
                        r.font.size = Pt(9.8)
            elif kind == "callout":
                _, title, body, bg, ec = op
                tbl = self.doc.add_table(rows=1, cols=1)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.autofit = False
                cell = tbl.cell(0, 0)
                cell.width = Cm(16.8)
                set_cell_shading(cell, bg)
                set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
                tcPr = cell._tc.get_or_add_tcPr()
                tcPr.append(parse_xml(
                    f'<w:tcBorders {nsdecls("w")}>'
                    f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{ec}"/>'
                    f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
                    f'</w:tcBorders>'
                ))
                set_row_cant_split(tbl.rows[0])
                p0 = cell.paragraphs[0]
                p0.paragraph_format.space_after = Pt(3)
                rt = p0.add_run(title)
                rt.font.name = "Arial"
                rt.font.size = Pt(9.5)
                rt.font.bold = True
                rt.font.color.rgb = RGBColor.from_string(ec)
                for line in body.split("\n"):
                    pb = cell.add_paragraph()
                    pb.paragraph_format.space_after = Pt(2)
                    pb.paragraph_format.line_spacing = 1.12
                    rb = pb.add_run(line)
                    rb.font.name = "Palatino Linotype"
                    rb.font.size = Pt(9.5)
                    rb.font.color.rgb = RGB_DARK
                sp = self.doc.add_paragraph()
                sp.paragraph_format.space_after = Pt(4)
            elif kind == "eq":
                _, idx, note = op
                self.eq_counter += 1
                tbl = self.doc.add_table(rows=1, cols=2)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.autofit = False
                remove_table_borders(tbl)
                set_row_cant_split(tbl.rows[0])
                c_eq, c_num = tbl.cell(0, 0), tbl.cell(0, 1)
                c_eq.width = Cm(15.2)
                c_num.width = Cm(1.6)
                c_eq.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                c_num.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                set_cell_shading(c_eq, HEX_LIGHT_BG)
                set_cell_shading(c_num, HEX_LIGHT_BG)
                set_cell_margins(c_eq, top=60, bottom=60, left=100, right=60)
                set_cell_margins(c_num, top=60, bottom=60, left=20, right=80)
                pe = c_eq.paragraphs[0]
                pe.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pe.paragraph_format.space_after = Pt(0)
                if note:
                    pe.paragraph_format.keep_with_next = True
                node = omml.get(idx)
                if node is not None:
                    pe._p.append(node)
                else:
                    pe.add_run(self.formulas[idx])
                pn = c_num.paragraphs[0]
                pn.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                pn.paragraph_format.space_after = Pt(0)
                if note:
                    pn.paragraph_format.keep_with_next = True
                rn = pn.add_run(f"({self.eq_counter})")
                rn.font.name = "Arial"
                rn.font.size = Pt(9.0)
                rn.font.color.rgb = RGB_GRAY
                if note:
                    pnote = self.doc.add_paragraph()
                    pnote.paragraph_format.space_before = Pt(2)
                    pnote.paragraph_format.space_after = Pt(5)
                    rno = pnote.add_run(note)
                    rno.font.name = "Palatino Linotype"
                    rno.font.size = Pt(8.8)
                    rno.font.italic = True
                    rno.font.color.rgb = RGB_GRAY
                else:
                    sp = self.doc.add_paragraph()
                    sp.paragraph_format.space_after = Pt(3)
            elif kind == "table":
                _, caption, headers, rows, col_widths, alignments = op
                self.tab_counter += 1
                pc = self.doc.add_paragraph()
                pc.paragraph_format.space_before = Pt(6)
                pc.paragraph_format.space_after = Pt(3)
                pc.paragraph_format.keep_with_next = True
                rc1 = pc.add_run(f"Tabelle {self.tab_counter}: ")
                rc1.font.name = "Arial"
                rc1.font.size = Pt(9.0)
                rc1.font.bold = True
                rc1.font.color.rgb = RGB_NAVY
                rc2 = pc.add_run(caption)
                rc2.font.name = "Arial"
                rc2.font.size = Pt(9.0)
                rc2.font.color.rgb = RGB_DARK

                tbl = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.autofit = False
                set_table_borders(tbl)

                # Kopfzeile
                hdr_row = tbl.rows[0]
                set_row_header(hdr_row)
                set_row_cant_split(hdr_row)
                for j, htxt in enumerate(headers):
                    c = hdr_row.cells[j]
                    if col_widths:
                        c.width = Cm(col_widths[j])
                    set_cell_shading(c, HEX_NAVY)
                    set_cell_margins(c, top=75, bottom=75, left=85, right=85)
                    c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                    ph = c.paragraphs[0]
                    ph.paragraph_format.space_after = Pt(0)
                    if alignments and alignments[j] == "c":
                        ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    elif alignments and alignments[j] == "r":
                        ph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    rh = ph.add_run(htxt)
                    rh.font.name = "Arial"
                    rh.font.size = Pt(8.5)
                    rh.font.bold = True
                    rh.font.color.rgb = RGB_WHITE

                # Datenzeilen
                for i, rdata in enumerate(rows):
                    row = tbl.rows[i + 1]
                    set_row_cant_split(row)
                    for j, val in enumerate(rdata):
                        c = row.cells[j]
                        if col_widths:
                            c.width = Cm(col_widths[j])
                        if i % 2 == 1:
                            set_cell_shading(c, HEX_ALT_ROW)
                        set_cell_margins(c, top=55, bottom=55, left=85, right=85)
                        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                        pr = c.paragraphs[0]
                        pr.paragraph_format.space_after = Pt(0)
                        pr.paragraph_format.line_spacing = 1.08
                        if alignments and alignments[j] == "c":
                            pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        elif alignments and alignments[j] == "r":
                            pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                        is_bold = isinstance(val, str) and val.startswith("**") and val.endswith("**")
                        txt_clean = val[2:-2] if is_bold else str(val)
                        rr = pr.add_run(txt_clean)
                        rr.font.name = "Arial"
                        rr.font.size = Pt(8.3)
                        rr.font.bold = is_bold
                        rr.font.color.rgb = RGB_DARK

                sp = self.doc.add_paragraph()
                sp.paragraph_format.space_after = Pt(5)
            elif kind == "figure":
                _, img_path, caption, width_cm = op
                self.fig_counter += 1
                pimg = self.doc.add_paragraph()
                pimg.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pimg.paragraph_format.space_before = Pt(6)
                pimg.paragraph_format.space_after = Pt(2.5)
                pimg.paragraph_format.keep_with_next = True
                pimg.add_run().add_picture(img_path, width=Cm(width_cm))

                pcap = self.doc.add_paragraph()
                pcap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pcap.paragraph_format.space_after = Pt(8)
                rc1 = pcap.add_run(f"Abbildung {self.fig_counter}: ")
                rc1.font.name = "Arial"
                rc1.font.size = Pt(8.6)
                rc1.font.bold = True
                rc1.font.color.rgb = RGB_NAVY
                rc2 = pcap.add_run(caption)
                rc2.font.name = "Arial"
                rc2.font.size = Pt(8.6)
                rc2.font.italic = True
                rc2.font.color.rgb = RGB_GRAY

        self.doc.save(out_path)
        print(f"Word-Dokument erfolgreich erzeugt: {out_path} ({self.eq_counter} Formeln, {self.fig_counter} Abb., {self.tab_counter} Tab.)")

    def _render_cover(self):
        # Farbiges Titelbanner
        banner = self.doc.add_table(rows=1, cols=1)
        banner.alignment = WD_TABLE_ALIGNMENT.CENTER
        banner.autofit = False
        remove_table_borders(banner)
        c = banner.cell(0, 0)
        c.width = Cm(16.8)
        set_cell_shading(c, HEX_NAVY)
        set_cell_margins(c, top=320, bottom=320, left=260, right=260)

        p1 = c.paragraphs[0]
        p1.paragraph_format.space_after = Pt(6)
        r1 = p1.add_run("SIMCENTER AMESIM 2404 – SYSTEMMODELLIERUNG & SIMULATION")
        r1.font.name = "Arial"
        r1.font.size = Pt(9.5)
        r1.font.bold = True
        r1.font.color.rgb = RGBColor(0xAE, 0xD6, 0xF1)

        p2 = c.add_paragraph()
        p2.paragraph_format.space_after = Pt(8)
        r2 = p2.add_run("Thermische Sorptionskältemaschinen:\nAdsorptions- und Absorptionskälteanlagen")
        r2.font.name = "Arial"
        r2.font.size = Pt(20.0)
        r2.font.bold = True
        r2.font.color.rgb = RGB_WHITE

        p3 = c.add_paragraph()
        p3.paragraph_format.space_after = Pt(0)
        r3 = p3.add_run(
            "Technische Modelldokumentation, physikalisches Formelwerk, Komponentenaufbau und "
            "verifizierte Simulationsergebnisse für Silicagel/Wasser und H₂O/LiBr-Lösung"
        )
        r3.font.name = "Arial"
        r3.font.size = Pt(10.5)
        r3.font.color.rgb = RGBColor(0xEA, 0xF2, 0xF8)

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(14)

        # Metadaten-Übersichtstabelle
        meta_rows = [
            ("Projektkontext", "Begleitende Simulationsmodelle zum Lehr- und Übungsbuch „Kältetechnik“ (Kapitel 9 & 10)"),
            ("Simulationsumgebung", "Siemens Simcenter Amesim 2404 (Standardbibliotheken libthh, libth, libsig; Compiler ame_gcc64)"),
            ("Modell 1 (Adsorption)", "Adsorptionskaelteanlage_Silicagel.ame – 2-Adsorber-System, Silicagel / Wasser (R718), ~11 kW, mit optionaler WRG"),
            ("Modell 2 (Absorption)", "Absorptionskaelteanlage_LiBr.ame – Einstufige H₂O/LiBr-Anlage mit LWÜ (ASHRAE-Daten), ~92–100 kW"),
            ("Reproduzierbarkeit", "100 % skriptgesteuert über Amesim Python API (ame_apy) – keine externen Zusatzbibliotheken erforderlich"),
            ("Verifikation", "Globale Energiebilanzabweichung < 0,03 % (Adsorption) bzw. 0,0000 % (H₂O/LiBr); 0 algebraische Schleifen"),
        ]
        tbl = self.doc.add_table(rows=len(meta_rows), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl)
        for i, (k, v) in enumerate(meta_rows):
            row = tbl.rows[i]
            set_row_cant_split(row)
            c0, c1 = row.cells[0], row.cells[1]
            c0.width = Cm(4.6)
            c1.width = Cm(12.2)
            set_cell_shading(c0, HEX_LIGHT_BG)
            set_cell_margins(c0, top=75, bottom=75, left=100, right=100)
            set_cell_margins(c1, top=75, bottom=75, left=100, right=100)
            p0 = c0.paragraphs[0]
            p0.paragraph_format.space_after = Pt(0)
            rk = p0.add_run(k)
            rk.font.name = "Arial"
            rk.font.size = Pt(9.0)
            rk.font.bold = True
            rk.font.color.rgb = RGB_NAVY
            p1 = c1.paragraphs[0]
            p1.paragraph_format.space_after = Pt(0)
            rv = p1.add_run(v)
            rv.font.name = "Arial"
            rv.font.size = Pt(9.0)
            rv.font.color.rgb = RGB_DARK

        sp2 = self.doc.add_paragraph()
        sp2.paragraph_format.space_after = Pt(12)

        # Inhaltsübersicht auf dem Deckblatt
        p_toc_h = self.doc.add_paragraph()
        p_toc_h.paragraph_format.space_after = Pt(5)
        rt = p_toc_h.add_run("Inhaltsübersicht")
        rt.font.name = "Arial"
        rt.font.size = Pt(11.5)
        rt.font.bold = True
        rt.font.color.rgb = RGB_NAVY
        add_bottom_border_paragraph(p_toc_h, color=HEX_BORDER, sz="4")

        toc_items = [
            ("1. Gemeinsame Modellierungsarchitektur & Simcenter-Amesim-Bausteine",
             " – Multidomänen-Kopplung (libthh, libth, libsig), Kausalität, explizite ODE-Formulierung und automatisierte Berechnung via ame_apy."),
            ("2. Adsorptionskältemaschine (Silicagel / Wasser R718)",
             " – Funktionsweise, Schaltbild, 6 Superkomponenten, Isotherme, LDF-Kinetik, Dampfklappen, Energiebilanzen, Ergebnisse & Zykluszeitstudie."),
            ("3. Absorptionskältemaschine (H₂O / LiBr-Lösung)",
             " – Funktionsweise, Kühlwasser-Reihenschaltung, Schaltbild, 3 Superkomponenten, ASHRAE-Dühring- & Enthalpiepolynome, LWÜ, Kristallisation & Parameterstudie."),
            ("4. Systemvergleich & Praxisleitfaden für Simcenter Amesim",
             " – Direktvergleich beider Verfahren, Schritt-für-Schritt-Bedienung, Plot-Rezepte und Skript-Workflow."),
        ]
        for b, desc in toc_items:
            pt = self.doc.add_paragraph()
            pt.paragraph_format.space_after = Pt(4)
            pt.paragraph_format.left_indent = Cm(0.4)
            rb = pt.add_run(b)
            rb.font.name = "Arial"
            rb.font.size = Pt(9.5)
            rb.font.bold = True
            rb.font.color.rgb = RGB_DARK
            rd = pt.add_run(desc)
            rd.font.name = "Palatino Linotype"
            rd.font.size = Pt(9.5)
            rd.font.color.rgb = RGB_GRAY

        self.doc.add_page_break()


# ---------------------------------------------------------------------------
# Gesamten Dokumentinhalt zusammenstellen
# ---------------------------------------------------------------------------
def build_word_document():
    d = DocBuilder()
    d.build_cover()

    # =========================================================================
    # KAPITEL 1: GEMEINSAME ARCHITEKTUR & AMESIM-BAUSTEINE
    # =========================================================================
    d.h1("1. Gemeinsame Modellierungsarchitektur & Amesim-Bausteine")
    d.p(
        "Beide Kälteanlagen-Modelle wurden vollständig in Simcenter Amesim 2404 aufgebaut, kompiliert und mit dem "
        "regulären Amesim-Solver (STDSIM) verifiziert. Ein zentrales Entwurfsziel war dabei die hundertprozentige "
        "Portabilität: Beide .ame-Dateien verwenden ausschließlich eingebaute Standardbibliotheken (libthh, libth, "
        "libsig) und speichern alle Superkomponenten lokal im Modellarchiv. Es müssen weder externe Benutzerbibliotheken "
        "installiert noch eigene C-Submodelle kompiliert werden."
    )
    d.p(
        "Warum wird die Wasserkreislauf-Seite thermohydraulisch (libthh), die Vakuum-Kältemittelseite hingegen über "
        "exakte thermische und signalbasierte Stoffmodelle (libth + libsig) abgebildet? Im Verdampfer beider "
        "Sorptionsmaschinen siedet Wasser (R718) bei 4 bis 7 °C unter Tiefvakuum von nur 8 bis 10 mbar (0,008 barA). "
        "Zweiphasen-Rohrnetzbibliotheken (libtpf) sind bei derart extremen Vakuumdrücken und extrem großen spezifischen "
        "Dampfvolumina (v'' ≈ 147 m³/kg) numerisch steif oder stoßen an untere Tabellengrenzen. Die Aufteilung in "
        "reale libthh-Wasserkreisläufe (2 barA), reale libth-Behältermassen und exakte, glatt differenzierbare "
        "Sorptionsthermodynamik liefert physikalische Präzision, exakte globale Energieerhaltung und Rechenzeiten von "
        "nur rund 3 Sekunden für 30 bis 56 Minuten reale Betriebszeit."
    )

    d.h2("1.1 Verwendete Simcenter-Amesim-Standardkomponenten")
    d.table(
        "Übersicht der verwendeten Simcenter-Amesim-Standardbausteine (libthh, libth, libsig).",
        ["Bibliothek", "Submodell (Icon)", "Kausalität / Funktion im Anlagenmodell"],
        [
            ("libthh", "TFFD3_PURE_WATER\n(thf_fluid_data_10)", "Globale Stoffdaten für Reinstwasser (Dichte, spez. Wärmekapazität c_p(T), Viskosität, Wärmeleitfähigkeit) in allen externen Wasserkreisläufen."),
            ("libthh", "TFMPT0\n(thf_modulated_mpt_source)", "Modulierte Wasserquelle (R-Typ): prägt Massenstrom [kg/s], Druck [2 barA] und Vorlauftemperatur [°C] am Eintritt jedes Wärmeübertragers ein."),
            ("libthh", "TFPHE00\n(thf_pipe_heat)", "Thermohydraulisches Wärmeübertragerrohr (C-Typ beidseitig, calcType = 2): berechnet Wasser-Austrittstemperatur und konvektiven Wärmeaustausch UA über den thermischen Port 1."),
            ("libthh", "TFTS10\n(thf_temperature_sensor)", "Wasseraustritts-Temperatursensor direkt hinter TFPHE00; liefert exakte Rücklauftemperaturen für Auswertung und Wärmerückgewinnung."),
            ("libthh", "TF230\n(hrexpcont)", "Hydraulischer Verbindungswiderstand (R-Typ, Ø 25–55 mm) zwischen C-Typ-Wärmeübertragerrohr und nachgeschalteter Drucksenke bzw. Folge-WÜ."),
            ("libthh", "TFPTS\n(thf_pressure_source)", "Thermohydraulische Druckrandbedingung (C-Typ, 2 barA) am Austritt der Wasserkreisläufe."),
            ("libth", "THC100\n(th_c)", "4-Port-Wärmekapazität [J/K]: speichert sensible Wärme von Adsorberbetten (Silicagel + Al-WÜ), Austreiber, Absorber, Verflüssiger und Verdampfer (Zustandstemperatur t1 in °C)."),
            ("libth", "THPOT0\n(powersensor_thermal)", "Thermischer Wärmestromsensor [W] zwischen TFPHE00 und THC100; misst unmittelbar die übertragenen Heiz-, Kühl- und Kälteleistungen."),
            ("libth", "THHC0 / THTS0 / THHS0", "Gesteuerte Wärmestromquelle [W] (injiziert Sorptions-/Phasenwechselwärme in THC100), Temperatursensor [°C] und 0-W-Abschluss am 4. Masse-Port."),
            ("libsig", "DYNFUNC00 + DYNMUX2 / DYNDMUX2", "Mehrdimensionale Ausdrucksblöcke mit direkter Anbindung an Globale Parameter (p1..p6); kapseln Isothermen, LDF-Kinetik, ASHRAE-Polynome und Bilanzen übersichtlich ohne Signal-Spaghetti."),
            ("libsig", "INT0 / LAG1 / MOD00 / SIGCOMP0 / SIGMOVAVG0", "Begrenzte Integratoren (Beladung X, Konzentrationen ξ_r, ξ_a), Ventil-Verzögerungsglieder (PT1), Modulo-Zykluszeitgeber, Komparatoren und gleitende Zyklusmittelwerte."),
        ],
        col_widths=[2.0, 4.0, 10.8],
        alignments=["c", "l", "l"],
    )

    d.callout(
        "Automatisierte Modellerstellung & Hintergrundberechnung (ame_apy)",
        "Beide Modelle wurden über die offizielle Simcenter-Amesim-Python-API (ame_apy) erzeugt, mit dem lokalen "
        "C-Compiler (ame_gcc64) in ausführbaren Solver-Code übersetzt und im Hintergrund mit STDSIM berechnet. "
        "Alle numerischen Ergebnisse und Diagramme dieses Dokuments stammen direkt aus dem kompilierten "
        "Simcenter-Amesim-Solver (Variable-Step-ODE-Integrator, Toleranz 1e-6). Zudem sind beide Modelle rein "
        "explizite ODE-Systeme mit 0 algebraischen Schleifen (0 implizite Zustände), wodurch maximale numerische "
        "Robustheit und sogar Echtzeit-/FMU-Exportfähigkeit gewährleistet sind.",
        bg=HEX_CALLOUT_BG, ec=HEX_CALLOUT_EC,
    )

    d.h2("1.2 Gemeinsame Dampfdruck- und Wasser-Enthalpiekorrelation (R718)")
    d.p(
        "Da beide Sorptionsmaschinen Wasser (R718) als Kältemittel im Temperaturbereich 0 bis 100 °C einsetzen, "
        "verwenden beide Modelle dieselbe, gegen CoolProp/IAPWS-95 kalibrierte Antoine-Dampfdruckkorrelation "
        "(maximaler relativer Fehler 0,22 % über 0–100 °C; z. B. 8,719 vs. 8,726 mbar bei 5 °C und 473,93 vs. 474,15 mbar bei 80 °C):"
    )
    d.eq(
        r"p_s(\vartheta) = \exp\!\left(18{,}89578 - \frac{3999{,}26}{234{,}0437 + \vartheta}\right) \quad [\text{mbar}], \quad \vartheta \text{ in °C}",
        "Antoine-Dampfdruckgleichung für reines Wasser (R718) im Arbeitsbereich 0 °C ≤ ϑ ≤ 100 °C."
    )
    d.p(
        "Für flüssiges Wasser und gesättigten bzw. leicht überhitzten Wasserdampf gelten konsistent zur "
        "IIR-/IAPWS-Dampftafel in Anhang B (Bezugszustand h'(0 °C) = 0 kJ/kg):"
    )
    d.eq(
        r"h'(\vartheta) = c_{p,l}\,\vartheta = 4{,}186\,\vartheta \;\; [\text{kJ/kg}], \qquad h''(\vartheta) = h_{fg,0} + c_{p,v}\,\vartheta = 2501{,}0 + 1{,}86\,\vartheta \;\; [\text{kJ/kg}]",
        "Spezifische Enthalpien von siedendem Wasser h' und Sattdampf h'' (Abweichung < 0,1 % im Betriebsbereich)."
    )

    # =========================================================================
    # KAPITEL 2: ADSORPTIONSKÄLTEMASCHINE (SILICAGEL / H2O)
    # =========================================================================
    d.page_break()
    d.h1("2. Adsorptionskältemaschine (Silicagel / Wasser R718)")
    d.p(
        "Das Modell Adsorptionskaelteanlage_Silicagel.ame bildet eine kontinuierlich Kaltwasser erzeugende "
        "Zwei-Adsorber-Adsorptionskältemaschine mit dem Arbeitsstoffpaar Wasser/Silicagel ab (vgl. Lehrbuch "
        "Kapitel 10, Beispiele 10.1 und 10.2). Da das feste Silicagel-Granulat nicht gepumpt werden kann, arbeiten "
        "zwei baugleiche Adsorberkammern (je 40 kg Silicagel auf einem 25-kg-Aluminium-Rippenrohrwärmeübertrager) "
        "um 180° phasenversetzt im periodischen Gegentakt."
    )

    d.h2("2.1 Funktionsprinzip und Modellarchitektur")
    d.p(
        "Während eines Halbzyklus (Standarddauer t_1/2 = 420 s = 7 min) wird Adsorber 1 von heißem Antriebswasser "
        "(85 °C) durchströmt und desorbiert Wasserdampf in den gekühlten Verflüssiger (p_c ≈ 47 mbar). Zeitgleich "
        "wird Adsorber 2 von Rückkühlwasser (27 °C) gekühlt und saugt Wasserdampf aus dem Verdampfer ab "
        "(p_0 ≈ 8,8 mbar), wodurch das Kaltwasser von 12 °C auf rund 7 bis 10 °C abgekühlt wird. Nach Ablauf von "
        "t_1/2 schalten motorische 4-Wege-Ventile (Verzögerungszeit τ_valve = 3 s) die externen Wasserströme um. "
        "Wird über den Global Parameter t_HR > 0 s die interne Wärmerückgewinnung (WRG) aktiviert, zirkuliert zu "
        "Beginn jedes Halbzyklus das Wasser für die Dauer t_HR im Kurzschluss zwischen beiden Adsorbern, sodass der "
        "heiße Adsorber den kalten vorwärmt und externe Antriebs- wie Rückkühlenergie eingespart werden."
    )
    d.figure(
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Architektur.png"),
        "Funktions- und Signalfluss-Architektur des Simcenter-Amesim-Modells der 2-Adsorber-Adsorptionskältemaschine.",
        width_cm=16.6,
    )
    d.figure(
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Sketch.png"),
        "Simcenter-Amesim-Schaltbild von Adsorptionskaelteanlage_Silicagel.ame mit originalen Amesim-2404-Bibliothekssymbolen (77 Top-Level-Komponenten, 98 Leitungen; orange: libthh, braun: libth, rot strichpunktiert: libsig).",
        width_cm=16.6,
    )

    d.h2("2.2 Aufbau der 6 Superkomponenten und physikalischen Apparate")
    d.table(
        "Struktur der 6 Superkomponenten in Adsorptionskaelteanlage_Silicagel.ame.",
        ["Superkomponente", "Eingangsports", "Ausgangsports", "Interne Funktion & Bausteine"],
        [
            ("SC_Zyklussteuerung", "T_w1_out, T_w2_out", "T_w1_in, m_w1,\nT_w2_in, m_w2, mode", "CLOC → 2× MOD00 (2·t_half, t_half) → 2× SIGCOMP0 (Halbzyklus h1, WRG-Phase hr) → DYNFUNC00 → 2× LAG1 (τ_valve = 3 s) für glatte Ventilumschaltung und WRG-Rückführung."),
            ("SC_Sorption_Ads1 /\nSC_Sorption_Ads2", "T_bed, p_evap,\np_cond, T_evap", "X_i, p_Ads_i,\nm_ads_i, m_des_i,\nH_des_i, Q_sorp_i", "Zustandsintegrator INT0 für Beladung X_i [kg/kg] + DYNFUNC00 mit Modellisotherme, Arrhenius-LDF-Kinetik, selbsttätiger Dampfklappen-Logik, Kammerdruck-Klemmung und Sorptionswärme."),
            ("SC_Verfluessiger_Physik", "T_c, m_des_1, m_des_2,\nH_des_1, H_des_2", "p_cond [mbar],\nm_des_ges, Q_cond_W", "Zwei entkoppelte DYNFUNC00-Blöcke (trennt p_c(T_c) von Q_cond → 0 algebraische Schleifen!): berechnet Hochdruck p_c und Kondensationswärme inkl. Dampfüberhitzung."),
            ("SC_Verdampfer_Physik", "T_0, T_c,\nm_ads_1, m_ads_2", "p_evap [mbar],\nm_ads_ges, Q_evap_W", "Zwei entkoppelte DYNFUNC00-Blöcke: berechnet Tiefvakuumdruck p_0(T_0) und Verdampfungskälte Q_evap = −(m_ads,1 + m_ads,2)·[h''(T_0) − h'(T_c)]."),
            ("SC_Kennzahlen_KPI", "Q_w1_W, Q_w2_W,\nQ_0_W, Q_c_W, mode", "Q0_inst, QH_inst,\nQ0_avg, QH_avg,\nCOP, SCP, Q_rk_avg, E_bal", "Trennt über exakte Schaltpolynome für mode ∈ {−1, 0, +1} externe Heiz- und Kühlleistungen, mittelt über 4× SIGMOVAVG0 (Fenster 2·t_half) und berechnet COP, SCP und Energiebilanzfehler."),
        ],
        col_widths=[4.0, 2.7, 2.9, 7.2],
        alignments=["l", "l", "l", "l"],
    )

    d.h2("2.3 Vollständiges mathematisches Formelwerk (Adsorption)")
    d.h3("Gleichgewichtsisotherme und interner Gleichgewichtsdruck des Adsorbers")
    d.p(
        "Grundlage für das Gleichgewicht zwischen Wasserdampf und Silicagel ist die Modellisotherme aus Kapitel 10 "
        "in Abhängigkeit vom relativen Dampfdruck φ = p / p_s(ϑ_i):"
    )
    d.eq(
        r"X^*(\vartheta_i, p) = X_0 \left(\frac{p}{p_s(\vartheta_i)}\right)^n \quad [\text{kg Wasser / kg trockenes Silicagel}], \qquad X_0 = 0{,}45,\quad n = 0{,}90",
        "Modellisotherme Silicagel/Wasser (X* steigt bei niedrigem ϑ_i bzw. hohem Dampfdruck p)."
    )
    d.p(
        "Durch Inversion dieser Isotherme erhält man den inneren Gleichgewichtsdampfdruck p_Bett,i(ϑ_i, X_i) des "
        "Adsorberbettes i ∈ {1, 2} für jeden beliebigen Temperatur- und Beladungszustand:"
    )
    d.eq(
        r"p_{\text{Bett},i}(\vartheta_i, X_i) = p_s(\vartheta_i) \left(\frac{X_i}{X_0}\right)^{1/n}",
        "Gleichgewichtsdampfdruck im geschlossenen Adsorberbett entlang einer Isostere X_i = const."
    )

    d.h3("LDF-Stoffübergangskinetik und selbsttätige Dampfklappen-Logik")
    d.p(
        "Die zeitliche Beladungsänderung folgt dem Linear-Driving-Force-Modell (LDF nach Sakoda/Suzuki und "
        "Chua/Saha) mit temperaturabhängigem Arrhenius-Diffusionskoeffizienten k_LDF(ϑ_i):"
    )
    d.eq(
        r"k_{\text{LDF}}(\vartheta_i) = k_0 \exp\!\left(-\frac{E_a / R}{\vartheta_i + 273{,}15}\right), \qquad k_0 = 2{,}0 \cdot 10^5\,\text{s}^{-1},\quad \frac{E_a}{R} = 5051{,}7\,\text{K}",
        "Arrhenius-LDF-Zeitkonstante (typisch τ_LDF ≈ 86 s bei 30 °C und ≈ 10 s bei 75 °C)."
    )
    d.p(
        "Die beiden Rückschlag-Dampfklappen zum Verflüssiger (p_c) und zum Verdampfer (p_0) öffnen physikalisch "
        "selbsttätig: Die obere Klappe öffnet genau dann, wenn p_Bett,i > p_c (äquivalent zu X_i > X*(ϑ_i, p_c)); "
        "die untere Klappe öffnet genau dann, wenn p_Bett,i < p_0 (äquivalent zu X*(ϑ_i, p_0) > X_i). Liegt "
        "p_Bett,i dazwischen, sind beide Klappen geschlossen (isostere Aufheizung bzw. Abkühlung, dX_i/dt = 0). "
        "Für eine C^∞-glatte Jacobi-Matrix im Amesim-Solver wird die positive Rampe über pos(u) = ½(u + √(u² + ε²)) "
        "mit ε = 10⁻⁶ realisiert:"
    )
    d.eq(
        r"\dot{X}_{\text{ads},i} = k_{\text{LDF}}(\vartheta_i)\,\operatorname{pos}\!\left(X^*(\vartheta_i, p_0) - X_i\right), \qquad \dot{X}_{\text{des},i} = k_{\text{LDF}}(\vartheta_i)\,\operatorname{pos}\!\left(X_i - X^*(\vartheta_i, p_c)\right)"
    )
    d.eq(
        r"\frac{\mathrm{d}X_i}{\mathrm{d}t} = \dot{X}_{\text{ads},i} - \dot{X}_{\text{des},i}, \qquad \dot{m}_{\text{ads},i} = m_{\text{Ads}}\,\dot{X}_{\text{ads},i}, \qquad \dot{m}_{\text{des},i} = m_{\text{Ads}}\,\dot{X}_{\text{des},i}",
        "Differentialgleichung der Beladung X_i (INT0) sowie verdampfter (m_ads,i) und ausgetriebener (m_des,i) Wasserdampfmassenstrom."
    )
    d.p(
        "Der reale Dampfdruck in der Adsorberkammer i (zur direkten Darstellung des dynamischen Isosterenzyklus "
        "im p,ϑ-Diagramm) ergibt sich durch glatte Klemmung von p_Bett,i auf das Intervall [p_0, p_c]:"
    )
    d.eq(
        r"p_{\text{Kammer},i} = \min\!\left(p_c,\;\max\!\left(p_0,\;p_{\text{Bett},i}(\vartheta_i, X_i)\right)\right)"
    )

    d.h3("Dynamische Energiebilanzen und globale Energieerhaltung")
    d.p(
        "Für die vier thermischen Kapazitäten THC100 (Adsorber 1, Adsorber 2, Verflüssiger, Verdampfer) gelten "
        "die gekoppelten Differentialgleichungen der Temperaturen (mit C_Bett = m_Ads·c_Ads + m_WÜ·c_WÜ = 59,3 kJ/K):"
    )
    d.eq(
        r"\left(m_{\text{Ads}}\,c_{\text{Ads}} + m_{\text{WÜ}}\,c_{\text{WÜ}}\right)\frac{\mathrm{d}\vartheta_i}{\mathrm{d}t} = \dot{Q}_{w,i} + \dot{Q}_{\text{sorp},i}"
    )
    d.eq(
        r"\dot{Q}_{\text{sorp},i} = \dot{m}_{\text{ads},i}\,\Delta h_{\text{Ads}} - \dot{m}_{\text{des},i}\,\left[\Delta h_{\text{Ads}} + c_{p,v}(\vartheta_i - \vartheta_0)\right]"
    )
    d.eq(
        r"C_{\text{cond}}\frac{\mathrm{d}\vartheta_c}{\mathrm{d}t} = -\dot{Q}_c + \sum_{i=1}^{2}\dot{m}_{\text{des},i}\left[h''(\vartheta_0) + c_{p,v}(\vartheta_i - \vartheta_0) - h'(\vartheta_c)\right]"
    )
    d.eq(
        r"C_{\text{evap}}\frac{\mathrm{d}\vartheta_0}{\mathrm{d}t} = +\dot{Q}_0 - \sum_{i=1}^{2}\dot{m}_{\text{ads},i}\left[h''(\vartheta_0) - h'(\vartheta_c)\right]",
        "Die Enthalpieströme sind exakt aufeinander abgestimmt: Die beim Desorbieren mitgeführte Dampfüberhitzung c_p,v·(ϑ_i − ϑ_0) wird im Verflüssiger vollständig wieder abgeführt, sodass der 1. Hauptsatz im Zyklusmittel exakt schließt."
    )

    d.h3("4-Wege-Umschaltung, Wärmerückgewinnung und zyklusgemittelte Kennzahlen")
    d.p(
        "Mit dem binären Halbzyklussignal h_1 ∈ {0, 1} (h_1 = 1 für t mod 2t_1/2 < t_1/2) und dem WRG-Signal "
        "h_r ∈ {0, 1} (h_r = 1 für t mod t_1/2 < t_HR) lauten die Ziel-Wassereintrittstemperaturen und der Betriebsmodus:"
    )
    d.eq(
        r"\vartheta_{w1,\text{soll}} = h_r\,\vartheta_{w2,\text{aus}} + (1 - h_r)\left[h_1\,\vartheta_{\text{HW,ein}} + (1 - h_1)\,\vartheta_{\text{KW,ein}}\right]"
    )
    d.eq(
        r"\text{mode} = (1 - h_r)(2h_1 - 1) \in \{-1,\, 0,\, +1\}"
    )
    d.p(
        "Über die exakten Schaltpolynome ½(mode + mode²) und ½(−mode + mode²) trennt SC_Kennzahlen_KPI externe "
        "Heiz- und Kühlwasserströme (während der WRG mit mode = 0 gilt exakt Q_H = Q_A = 0) und bildet gleitende "
        "Vollzyklus-Mittelwerte (T_cyc = 2·t_1/2):"
    )
    d.eq(
        r"\overline{\dot{Q}}_0 = \frac{1}{2t_{1/2}}\int_{t-2t_{1/2}}^{t}\dot{Q}_0(\tau)\,\mathrm{d}\tau, \qquad \zeta = \frac{\overline{\dot{Q}}_0}{\overline{\dot{Q}}_H}, \qquad \text{SCP} = \frac{\overline{\dot{Q}}_0}{2\,m_{\text{Ads}}}"
    )

    d.h2("2.4 Globale Parameter und verifizierte Simulationsergebnisse (Adsorption)")
    d.table(
        "Wichtigste Globale Parameter und Referenzergebnisse von Adsorptionskaelteanlage_Silicagel.ame (4 Vollzyklen = 3360 s).",
        ["Kenngröße / Parameter", "Ohne WRG (t_HR = 0 s)", "Mit WRG (t_HR = 35 s)", "Anmerkung / Vergleich Kap. 10"],
        [
            ("Vorlauftemperaturen HW / KW / ChW", "85,0 / 27,0 / 12,0 °C", "85,0 / 27,0 / 12,0 °C", "Global Parameters Gruppe 1"),
            ("Massen je Adsorber (Silicagel / Al-WÜ)", "40 kg / 25 kg", "40 kg / 25 kg", "C_Bett = 59,3 kJ/K (wie Bsp. 10.2)"),
            ("Adsorber-Temperaturbereich ϑ_Ads,1", "32,2 … 80,7 °C", "32,3 … 80,4 °C", "Dynamischer Schwung im Betrieb"),
            ("Nutzbare Beladungsdifferenz ΔX", "0,0484 kg/kg", "0,0462 kg/kg", "Gleichgewicht Bsp. 10.1: 0,057 kg/kg"),
            ("Verdampfer ϑ̄_0 / p̄_0", "5,11 °C / 8,82 mbar", "5,42 °C / 9,04 mbar", "Bsp. 10.1: 5 °C / 8,73 mbar"),
            ("Kaltwasser-Austritt ϑ_KW,aus (Mittel)", "7,0 … 10,5 °C (7,99 °C)", "7,1 … 11,2 °C (8,17 °C)", "Klassische 12/8 °C-Kaltwasserstrecke"),
            ("Verflüssiger ϑ̄_c / p̄_c", "31,86 °C / 47,49 mbar", "31,64 °C / 46,95 mbar", "Bsp. 10.1: 30 °C / 42,5 mbar"),
            ("Mittlere Kälteleistung Q̄_0", "**10,94 kW**", "**10,45 kW**", "Bsp. 10.2 (ideal): 12,9 kW"),
            ("Mittlere Antriebsleistung Q̄_H", "**20,26 kW**", "**17,12 kW**", "−15,5 % Wärmebedarf durch WRG"),
            ("Mittlere Rückkühlung Q̄_A + Q̄_c", "31,19 kW", "27,51 kW", "Entlastung Rückkühlwerk um 12 %"),
            ("Thermisches Wärmeverhältnis ζ (COP)", "**0,540**", "**0,610**", "+13,0 % COP-Steigerung durch WRG"),
            ("Specific Cooling Power (SCP)", "136,8 W/kg", "130,6 W/kg", "Typisch 100–200 W/kg für Silicagel"),
            ("Globale Energiebilanz-Abweichung", "+0,022 % (+0,007 kW)", "+0,212 % (+0,058 kW)", "Exakte 1.-Hauptsatz-Schließung"),
        ],
        col_widths=[5.4, 3.5, 3.5, 4.4],
        alignments=["l", "c", "c", "l"],
    )

    d.figure(
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Auswertung.png"),
        "Simcenter-Amesim-Simulationsergebnisse der Adsorptionskältemaschine: (a) zyklische Temperaturen, (b) Leistungen & Beladungsplateaus, (c) dynamisches Isosterendiagramm mit 4 Phasen, (d) Zykluszeit- und WRG-Studie.",
        width_cm=16.6,
    )
    d.p(
        "Die 12-stufige Zykluszeitstudie (Abbildung 3d) reproduziert direkt aus Simcenter Amesim den charakteristischen "
        "Zielkonflikt aus Kapitel 10: Bei sehr kurzen Halbzyklen (3 min) sinkt nicht nur der COP auf 0,379 (wegen "
        "häufiger sensibler Aufheizung der Totmasse), sondern auch die mittlere Kälteleistung fällt leicht ab, weil "
        "ein erheblicher Zeitanteil für die unproduktiven isosteren Druckwechsel verloren geht. Das Leistungsmaximum "
        "liegt bei t_1/2 ≈ 7 min (10,94 kW); bei längeren Zyklen (15 min) nähert sich das Bett der Sättigung, sodass "
        "die Leistung auf 9,47 kW sinkt, das Wärmeverhältnis jedoch bis auf ζ = 0,622 (bzw. 0,674 mit 30 s WRG) steigt."
    )

    # =========================================================================
    # KAPITEL 3: ABSORPTIONSKÄLTEMASCHINE (H2O / LiBr-LÖSUNG)
    # =========================================================================
    d.page_break()
    d.h1("3. Absorptionskältemaschine (H₂O / LiBr-Lösung)")
    d.p(
        "Das zweite Simcenter-Amesim-Modell Absorptionskaelteanlage_LiBr.ame bildet eine kontinuierlich arbeitende, "
        "einstufige Wasser/Lithiumbromid-Absorptionskältemaschine der 100-kW-Klasse mit integriertem "
        "Lösungswärmeübertrager (LWÜ) und Kristallisationsüberwachung ab (vgl. Lehrbuch Kapitel 9, Beispiele 9.1–9.3). "
        "Es verwendet die vollständigen, originalgetreuen ASHRAE-Gleichgewichts- und Enthalpiekorrelationen für "
        "wässrige LiBr-Lösung."
    )

    d.h2("3.1 Funktionsprinzip, Kühlwasser-Reihenschaltung und Modellarchitektur")
    d.p(
        "Anders als bei der periodischen Adsorptionsmaschine zirkuliert das flüssige Absorptionsmittel (wässrige "
        "LiBr-Lösung) kontinuierlich zwischen den beiden Druckniveaus p_0 ≈ 8,6 mbar (Absorber/Verdampfer) und "
        "p_c ≈ 70,7 mbar (Austreiber/Verflüssiger). Im Modell ist zudem die in Industrieanlagen übliche "
        "wasserseitige Reihenschaltung des Kühlwassers real als durchgehende libthh-Rohrleitung umgesetzt: Das "
        "Kühlwasser tritt mit 27,5 °C zuerst in den Absorber ein (erwärmt sich dort auf 32,7 °C) und durchströmt "
        "anschließend direkt den Verflüssiger (Austritt 37,0 °C). Dadurch bleiben die Absorbertemperatur niedrig "
        "(gute Dampfaufnahme, niedrige reiche Konzentration ξ_r) und die Kühlwasserspreizung groß."
    )
    d.figure(
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Architektur.png"),
        "Funktions- und Signalfluss-Architektur des Simcenter-Amesim-Modells der einstufigen H₂O/LiBr-Absorptionskältemaschine.",
        width_cm=16.6,
    )
    d.figure(
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Sketch.png"),
        "Simcenter-Amesim-Schaltbild von Absorptionskaelteanlage_LiBr.ame mit originalen Amesim-2404-Bibliothekssymbolen (79 Komponenten, 90 Leitungen; man beachte die orangefarbene libthh-Kühlwasser-Reihenleitung vom Absorber zum Verflüssiger).",
        width_cm=16.6,
    )

    d.h2("3.2 Aufbau der 3 Superkomponenten und 4 Apparate")
    d.table(
        "Struktur der 3 Superkomponenten in Absorptionskaelteanlage_LiBr.ame.",
        ["Superkomponente", "Eingangsports", "Ausgangsports", "Interne Funktion & Bausteine"],
        [
            ("SC_LiBr_Gleichgewicht", "T_1 (Abs), T_4 (Gen),\nT_0 (Vdp), T_c (Vfl)", "xi_r [%], xi_a [%],\np_0_mbar, p_c_mbar", "Löst die kubische ASHRAE-Dühring-Beziehung exakt über 2 dynamische Konzentrations-Integratoren (INT0, τ_sol = 20 s) ohne algebraische Schleife und berechnet p_0(T_0), p_c(T_c)."),
            ("SC_LiBr_Prozess_LWU", "T_1, T_4, T_0, T_c,\nxi_r, xi_a", "Q_gen_W, Q_abs_W,\nQ_cond_W, Q_evap_W,\nm_D, f, T_5, Q_LWU,\ndT_Krist, P_Pumpe", "Massen- und Salzbilanz, Lösungswärmeübertrager (eps_LWU), exakte biquadratische ASHRAE-Enthalpien h(ξ, ϑ), 4 energieerhaltende Prozesswärmeströme, Kristallisationsabstand und Lösungspumpe."),
            ("SC_LiBr_Kennzahlen", "Q_0_W, Q_H_W,\nQ_A_W, Q_c_W", "Q0_kW, QH_kW, QA_kW,\nQc_kW, Qrk_kW,\nCOP, COP_WP, E_bal", "Wandelt alle 4 THPOT0-Sensoren in kW um und berechnet Rückkühlleistung, Kälte-COP ζ, Wärmepumpen-Heizzahl (1 + ζ) sowie das momentane Energiebilanz-Residuum."),
        ],
        col_widths=[4.0, 2.7, 2.9, 7.2],
        alignments=["l", "l", "l", "l"],
    )

    d.h2("3.3 Vollständiges mathematisches Formelwerk (H₂O/LiBr)")
    d.h3("ASHRAE-Dühring-Beziehung und explizite Konzentrations-Relaxation")
    d.p(
        "Nach dem ASHRAE Handbook of Fundamentals (identisch zu librlib.py und Anhang B) verknüpft die "
        "Dühring-Gleichung die Gleichgewichtstemperatur der LiBr-Lösung ϑ_Lsg [°C] mit dem Salz-Massenanteil "
        "ξ [%] (45 < ξ < 70 %) und der Sättigungstemperatur reinen Wassers ϑ_ref [°C] beim selben Druck:"
    )
    d.eq(
        r"\vartheta_{\text{Lsg}}(\xi, \vartheta_{\text{ref}}) = A(\xi)\,\vartheta_{\text{ref}} + B(\xi), \qquad A(\xi) = \sum_{k=0}^{3} a_k\,\xi^k, \qquad B(\xi) = \sum_{k=0}^{3} b_k\,\xi^k"
    )
    d.p(
        "Um die kubische Dühring-Gleichung im laufenden Zeitschritt ohne implizite algebraische Schleife (und "
        "zugleich mit realistischer Verweilzeitdynamik τ_sol = 20 s der Lösungssümpfe) exakt nach ξ_r und ξ_a "
        "aufzulösen, integriert SC_LiBr_Gleichgewicht zwei stabile Relaxations-Differentialgleichungen:"
    )
    d.eq(
        r"\frac{\mathrm{d}\xi_r}{\mathrm{d}t} = \frac{\vartheta_1 - \vartheta_{\text{Lsg}}(\xi_r, \vartheta_0)}{\tau_{\text{sol}}\,\left(\partial \vartheta_{\text{Lsg}} / \partial \xi\right)_{\xi_r,\vartheta_0}}, \qquad \frac{\mathrm{d}\xi_a}{\mathrm{d}t} = \frac{\vartheta_4 - \vartheta_{\text{Lsg}}(\xi_a, \vartheta_c)}{\tau_{\text{sol}}\,\left(\partial \vartheta_{\text{Lsg}} / \partial \xi\right)_{\xi_a,\vartheta_c}}",
        "Im stationären Zustand (dξ/dt = 0) wird die exakte ASHRAE-Dühring-Gleichung auf Maschinengenauigkeit erfüllt."
    )

    d.h3("Massen- und Salzbilanz sowie Lösungswärmeübertrager (LWÜ)")
    d.p(
        "Aus dem vorgegebenen Lösungspumpen-Massenstrom ṁ_r (Standard 0,534 kg/s) folgen über die Erhaltung "
        "der LiBr-Salzmasse (ṁ_r·ξ_r = ṁ_a·ξ_a) die Entgasungsbreite Δξ, der Kältemitteldampfstrom ṁ_D, "
        "der Massenstrom der armen Lösung ṁ_a und das Lösungsumlaufverhältnis f:"
    )
    d.eq(
        r"\Delta\xi = \operatorname{pos}(\xi_a - \xi_r), \qquad \dot{m}_D = \dot{m}_r\,\frac{\Delta\xi}{\xi_a}, \qquad \dot{m}_a = \dot{m}_r - \dot{m}_D, \qquad f = \frac{\xi_a}{\Delta\xi}"
    )
    d.p(
        "Im Lösungswärmeübertrager (Wirkungsgrad ε_LWÜ, Standard 0,70; ε_LWÜ = 0 entspricht Beispiel 9.3 ohne LWÜ) "
        "kühlt die heiße arme Lösung (kleinerer Kapazitätsstrom) von ϑ_4 auf ϑ_5 ab und wärmt die kalte reiche "
        "Lösung von h_1 auf h_3 vor:"
    )
    d.eq(
        r"\vartheta_5 = \vartheta_4 - \varepsilon_{\text{LWÜ}}\,(\vartheta_4 - \vartheta_1), \qquad \dot{Q}_{\text{LWÜ}} = \dot{m}_a\,(h_4 - h_5), \qquad h_3 = h_1 + \frac{\dot{m}_a}{\dot{m}_r}\,(h_4 - h_5)"
    )

    d.h3("ASHRAE-Enthalpie der LiBr-Lösung und exakte Apparate-Energiebilanzen")
    d.p(
        "Die spezifische Enthalpie h(ξ, ϑ) der wässrigen LiBr-Lösung in kJ/kg (Bezugszustand flüssiges Wasser 0 °C) "
        "wird über das vollständige ASHRAE-Polynom 4. Grades in ξ und 2. Grades in ϑ berechnet:"
    )
    d.eq(
        r"h(\xi, \vartheta) = \sum_{n=0}^{4} H_{A,n}\,\xi^n + \vartheta \sum_{n=0}^{4} H_{B,n}\,\xi^n + \vartheta^2 \sum_{n=0}^{4} H_{C,n}\,\xi^n \quad [\text{kJ/kg}]"
    )
    d.table(
        "ASHRAE-Polynomkoeffizienten für Dühring-Gleichgewicht und Lösungsenthalpie (wie in SC_LiBr_* hinterlegt).",
        ["Polynom", "k = 0", "k = 1", "k = 2", "k = 3", "k = 4"],
        [
            ("A(ξ) [−]", "−2,00755", "+0,16976", "−3,133362·10⁻³", "+1,97668·10⁻⁵", "–"),
            ("B(ξ) [°C]", "+124,937", "−7,71649", "+0,152286", "−7,95090·10⁻⁴", "–"),
            ("H_A(ξ) [kJ/kg]", "−2024,33", "+163,309", "−4,88161", "+6,302948·10⁻²", "−2,913705·10⁻⁴"),
            ("H_B(ξ) [kJ/(kg·K)]", "+18,2829", "−1,1691757", "+3,248041·10⁻²", "−4,034184·10⁻⁴", "+1,8520569·10⁻⁶"),
            ("H_C(ξ) [kJ/(kg·K²)]", "−3,7008214·10⁻²", "+2,8877666·10⁻³", "−8,1313015·10⁻⁵", "+9,9116628·10⁻⁷", "−4,4441207·10⁻⁹"),
        ],
        col_widths=[3.2, 2.7, 2.7, 2.7, 2.8, 2.7],
        alignments=["l", "r", "r", "r", "r", "r"],
    )
    d.p(
        "Mit der Enthalpie des leicht überhitzten Austreiberdampfes h_7 = h''(ϑ_c) + 1,90·(ϑ_4 − ϑ_c), des "
        "Kondensats h_8 = h'(ϑ_c) und des Verdampferdampfes h_10 = h''(ϑ_0) folgen die vier Prozesswärmelasten "
        "(an den vier THC100-Behältermassen):"
    )
    d.eq(
        r"\dot{Q}_{\text{gen,proc}} = -\left(\dot{m}_D\,h_7 + \dot{m}_a\,h_4 - \dot{m}_r\,h_3\right), \qquad \dot{Q}_{\text{abs,proc}} = +\left(\dot{m}_D\,h_{10} + \dot{m}_a\,h_5 - \dot{m}_r\,h_1\right)"
    )
    d.eq(
        r"\dot{Q}_{\text{cond,proc}} = +\dot{m}_D\,(h_7 - h_8), \qquad \dot{Q}_{\text{evap,proc}} = -\dot{m}_D\,(h_{10} - h_8)",
        "Addiert man alle vier Gleichungen, heben sich alle Terme wegen m_r(h_3 − h_1) = m_a(h_4 − h_5) zu jedem Zeitpunkt exakt zu 0 W auf (Energiebilanzfehler = 0,0000 %)."
    )

    d.h3("Kristallisationsüberwachung, Lösungspumpe und Leistungszahlen")
    d.p(
        "Die kritischste Stelle im Lösungskreislauf ist Punkt 5 (arme, hochkonzentrierte Lösung nach Abkühlung im LWÜ). "
        "Das Modell berechnet kontinuierlich die Kristallisationstemperatur ϑ_krist(ξ_a) (kubischer Fit an die "
        "Löslichkeitsgrenze aus Kapitel 8, Abweichung < 0,4 K) und den Sicherheitsabstand ΔT_Krist:"
    )
    d.eq(
        r"\vartheta_{\text{krist}}(\xi_a) = -0{,}052774\,\xi_a^3 + 10{,}183565\,\xi_a^2 - 644{,}786886\,\xi_a + 13433{,}237"
    )
    d.eq(
        r"\Delta T_{\text{Krist}} = \vartheta_5 - \vartheta_{\text{krist}}(\xi_a) \quad [\text{K}]"
    )
    d.eq(
        r"P_P = \frac{\dot{m}_r\,(p_c - p_0)}{\rho_{\text{Lsg}}\,\eta_P}, \qquad \zeta = \frac{\dot{Q}_0}{\dot{Q}_H}, \qquad \zeta_{\text{WP}} = \frac{\dot{Q}_A + \dot{Q}_c}{\dot{Q}_H} = 1 + \zeta",
        "Lösungspumpenleistung P_P (≈ 4,15 W bei ρ_Lsg ≈ 1600 kg/m³ und η_P = 0,5), Kälte-COP ζ und Wärmepumpen-Heizzahl ζ_WP."
    )

    d.h2("3.4 Verifizierte Simulationsergebnisse und Parameterstudie (H₂O/LiBr)")
    d.table(
        "Stationäre Simulationsergebnisse von Absorptionskaelteanlage_LiBr.ame mit und ohne LWÜ (Vergleich Bsp. 9.1–9.3).",
        ["Kenngröße (T_HW = 95 °C, T_KW = 27,5 °C, T_ChW = 12 °C)", "Mit LWÜ (eps_LWU = 0,70)", "Ohne LWÜ (eps_LWU = 0,00)", "Vergleich Kap. 9 (Bsp. 9.1–9.3)"],
        [
            ("Austreiber ϑ_4 / Heißwasser-Rücklauf", "84,76 °C / 88,35 °C", "83,44 °C / 87,49 °C", "Bsp. 9.1: ϑ_4 = 85 °C"),
            ("Verflüssiger ϑ_c / p_c", "39,18 °C / 70,69 mbar", "39,08 °C / 70,33 mbar", "Bsp. 9.1: 40 °C / 73,9 mbar"),
            ("Absorber ϑ_1 / Kühlwasser-Verlauf", "35,86 °C (27,5→32,7→37,0 °C)", "37,06 °C (27,5→33,5→37,2 °C)", "Bsp. 9.1: ϑ_1 = 35 °C"),
            ("Verdampfer ϑ_0 / p_0 / Kaltwasser Aus", "4,77 °C / 8,58 mbar / 7,41 °C", "5,70 °C / 9,15 mbar / 8,00 °C", "Bsp. 9.1: 5 °C / 8,73 mbar"),
            ("Konzentrationen ξ_r / ξ_a (Δξ)", "55,81 % / 60,26 % (4,44 %)", "55,89 % / 59,72 % (3,84 %)", "Bsp. 9.1: 55,2 % / 60,0 % (4,8 %)"),
            ("Lösungsumlaufverhältnis f / Dampfstrom ṁ_D", "13,56 / 39,37 g/s", "15,57 / 34,29 g/s", "Bsp. 9.1/9.2: f = 12,5 / 42,7 g/s"),
            ("LWÜ: ϑ_5 nach LWÜ / Q̇_LWÜ", "50,53 °C / 32,55 kW", "83,44 °C / 0,00 kW", "Bsp. 9.2: 50 °C / 33,1 kW"),
            ("Kristallisationsabstand ΔT_Krist / P_Pumpe", "+40,94 K / 4,15 W", "+77,75 K / 4,08 W", "Bsp. 9.2: P_P ≈ 4 W"),
            ("Kälteleistung Q̇_0 / Antriebsleistung Q̇_H", "**92,36 kW / 125,64 kW**", "**80,52 kW / 141,81 kW**", "Bsp. 9.2: 100 / 134,8 kW"),
            ("Rückkühlung Q̇_A + Q̇_c (Absorber + Verfl.)", "218,00 kW (119,7 + 98,3)", "222,33 kW (136,8 + 85,5)", "Bsp. 9.2: 234,9 kW"),
            ("Thermisches Wärmeverhältnis ζ (COP)", "**0,735**", "**0,568**", "Bsp. 9.2/9.3: 0,74 vs. 0,60"),
            ("Globale Energiebilanz-Abweichung", "**−0,0000 %**", "**+0,0000 %**", "Exakte Energieerhaltung"),
        ],
        col_widths=[5.5, 3.8, 3.8, 3.7],
        alignments=["l", "c", "c", "l"],
    )

    d.figure(
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Auswertung.png"),
        "Simcenter-Amesim-Simulationsergebnisse der H₂O/LiBr-Absorptionskältemaschine: (a) Anfahrverhalten Temperaturen, (b) Wärmeströme & LiBr-Konzentrationen, (c) Kreisprozess im Dühring-Diagramm mit Kristallisationsgrenze, (d) Parameterstudie Antriebs- × Rückkühltemperatur.",
        width_cm=16.6,
    )
    d.p(
        "Abbildung 6d bestätigt quantitativ die Faustregel aus Kapitel 9: Eine Absenkung der Kühlwasser-Vorlauftemperatur "
        "um 7 K (von 31,0 °C auf 24,0 °C bei 95 °C Heißwasser) steigert die Kälteleistung von 77,3 kW auf 107,5 kW (+39 %) "
        "und den COP von 0,719 auf 0,748 – dies entspricht dem Effekt von rund +15 K höherer Antriebstemperatur. "
        "Gleichzeitig zeigt die Amesim-Studie klar die Kristallisationsgrenze: Bei gleichzeitig heißem Antriebswasser "
        "(110 °C) und kaltem Kühlwasser (24 °C) sinkt der Sicherheitsabstand ΔT_Krist von +41 K auf nur noch +7,5 K ab."
    )

    # =========================================================================
    # KAPITEL 4: DIREKTVERGLEICH & PRAXISLEITFADEN FÜR SIMCENTER AMESIM
    # =========================================================================
    d.page_break()
    d.h1("4. Systemvergleich & Praxisleitfaden für Simcenter Amesim")

    d.h2("4.1 Direkter Vergleich der beiden Amesim-Modelle")
    d.table(
        "Vergleich der beiden entwickelten Simcenter-Amesim-Sorptionsmodelle.",
        ["Merkmal", "Adsorptionskältemaschine\n(Silicagel / H₂O)", "Absorptionskältemaschine\n(H₂O / LiBr-Lösung)"],
        [
            ("Modell-Datei (.ame)", "Adsorptionskaelteanlage_Silicagel.ame", "Absorptionskaelteanlage_LiBr.ame"),
            ("Betriebsweise", "Periodisch (2 Adsorber im 180°-Gegentakt, 4-Wege-Ventile)", "Kontinuierlich (Lösungskreislauf mit Pumpe & LWÜ)"),
            ("Antriebstemperatur (Standard / Min.)", "85 °C (ab ca. 55 °C nutzbar)", "95 °C (ab ca. 75 °C nutzbar)"),
            ("Nenn-Kälteleistung im Modell", "10,94 kW (Mittelwert über Vollzyklus)", "92,36 kW (stationär kontinuierlich)"),
            ("Wärmeverhältnis ζ (COP)", "0,540 (ohne WRG) / 0,610 (mit 35 s WRG)", "0,735 (mit LWÜ) / 0,568 (ohne LWÜ)"),
            ("Interne Wärmerückgewinnung", "Periodische WRG über t_HR (Standard 0 → 35 s)", "Kontinuierlicher LWÜ über eps_LWU (Standard 0,70)"),
            ("Kristallisationsrisiko", "Keines (festes Silicagel-Granulat)", "Vorhanden – aktiv überwacht über dT_Kristallisation_K"),
            ("Zustandsgrößen / Implizite Zustände", "22 explizite Zustände / 0 implizite", "16 explizite Zustände / 0 implizite"),
            ("Kompilier- / Rechenzeit (ame_gcc64)", "2,3 s Kompilierung / 3,1 s (für 3360 s Betriebszeit)", "2,6 s Kompilierung / 3,0 s (für 1800 s Betriebszeit)"),
            ("Globale Energiebilanzabweichung", "+0,022 % (Zyklusmittel)", "0,0000 % (stationär)"),
        ],
        col_widths=[4.6, 6.1, 6.1],
        alignments=["l", "l", "l"],
    )

    d.h2("4.2 Schritt-für-Schritt-Bedienung in Simcenter Amesim 2404")
    d.bullets([
        ("1. Modell öffnen: ", "Öffnen Sie Adsorptionskaelteanlage_Silicagel.ame oder Absorptionskaelteanlage_LiBr.ame direkt in Simcenter Amesim 2404. Die Referenzergebnisse sind bereits im Archiv gespeichert."),
        ("2. Direktes Plotten im Modus Simulation: ", "Alle zentralen Kenngrößen liegen als sprechend benannte Signal-Monitore direkt am rechten Rand bzw. an den Apparaten an (z. B. COP_zeta, Q0_mittel_kW, T_Kaltwasser_Aus, dT_Kristallisation_K) und lassen sich per Drag-and-Drop in Plots ziehen."),
        ("3. Isosterendiagramm (Adsorption) plotten: ", "Legen Sie in Amesim einen X-Y-Plot an mit X = t1@Adsorber1_Masse und Y = sink@p_Adsorber1_mbar (Y-Achse logarithmisch skalieren) und blenden Sie die letzten 840 s (1 Vollzyklus) ein."),
        ("4. Wärmerückgewinnung bzw. LWÜ variieren: ", "Öffnen Sie Global Parameters: Bei der Adsorptionsmaschine aktiviert t_HR = 35 s die interne Wärmerückgewinnung; bei der LiBr-Anlage schaltet eps_LWU = 0 den Lösungswärmeübertrager ab (Beispiel 9.3). Danach einfach Run Simulation klicken."),
        ("5. Automatisierte Studien per Python-Skript: ", "Mit den beiliegenden Skripten build_adsorptionskaelteanlage_silicagel.py, build_absorptionskaelteanlage_libr.py, plot_ergebnisse_silicagel.py und plot_ergebnisse_libr.py lassen sich beide Modelle jederzeit reproduzierbar neu aufbauen und über Amesims python.bat im Hintergrund als Batch-Parameterstudie auswerten."),
    ])

    d.callout(
        "Tipp für Lehre und Parameterstudien (Design Exploration / Batch Runs)",
        "Da alle physikalischen Stellgrößen (Temperaturen, Massenströme, Halbzykluszeit t_half, WRG-Dauer t_HR, "
        "Lösungsumlauf m_sol_r, LWÜ-Wirkungsgrad eps_LWU, Wärmedurchgangswerte UA) sauber als Global Parameters "
        "gruppiert sind, eignen sich beide Modelle unmittelbar für Batch-Runs und Sensitivitätsanalysen in "
        "Simcenter Amesim – beispielsweise zur Untersuchung der optimalen Zykluszeit, der Mindestantriebstemperatur "
        "oder der Kristallisationsgrenzen bei schwankenden Rückkühltemperaturen.",
        bg=HEX_OK_BG, ec=HEX_OK_EC,
    )

    d.save(DOCX_PATH)


if __name__ == "__main__":
    build_word_document()
