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
            ("Modell 1 (Adsorption)", "Adsorptionskaelteanlage_Silicagel.ame – 2-Adsorber-System, Silicagel / Wasser (R718), ~11 kW, 7 Superkomponenten inkl. SC_Zustandsdiagramme"),
            ("Modell 2 (Absorption)", "Absorptionskaelteanlage_LiBr.ame – Einstufige H₂O/LiBr-Anlage mit LWÜ (ASHRAE/McNeely-Stoffdaten), ~92–100 kW, 4 Superkomponenten inkl. SC_Zustandsdiagramme"),
            ("Stoffdaten-Basis", "ASHRAE Handbook / McNeely (1979) für H₂O/LiBr, IAPWS-95 / CoolProp & TFFD3_PURE_WATER für R718, Kap. 10 & Sakoda/Chua für Silicagel"),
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
            ("1. Gemeinsame Modellierungsarchitektur, Stoffwert-Quellen & Zustandsdiagramme",
             " – Multidomänen-Kopplung (libthh, libth, libsig), vollständiger Herkunftsnachweis, Gültigkeitsbereiche und Validierung aller Stoffwerte (H₂O/LiBr, R718, Silicagel) sowie das gemeinsame Diagramm-Modul SC_Zustandsdiagramme."),
            ("2. Adsorptionskältemaschine (Silicagel / Wasser R718)",
             " – Funktionsweise, Schaltbild, 7 Superkomponenten, Isotherme, LDF-Kinetik, Dampfklappen, Energiebilanzen, Ergebnisse, Zykluszeitstudie und Zustandsdiagramme (log p,h · T,s · log p,log v)."),
            ("3. Absorptionskältemaschine (H₂O / LiBr-Lösung)",
             " – Funktionsweise, Kühlwasser-Reihenschaltung, Schaltbild, 4 Superkomponenten, ASHRAE-Dühring- & Enthalpiepolynome, LWÜ, Kristallisation, Parameterstudie und Zustandsdiagramme."),
            ("4. Systemvergleich, Praxisleitfaden für Simcenter Amesim & Literaturverzeichnis",
             " – Direktvergleich beider Verfahren, Schritt-für-Schritt-Bedienung inkl. X-Y-Plot-Rezepten für Zustandsdiagramme, Skript-Workflow sowie vollständiges Stoffwert- und Literaturverzeichnis."),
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
    # KAPITEL 1: GEMEINSAME ARCHITEKTUR, STOFFWERTE & ZUSTANDSDIAGRAMME
    # =========================================================================
    d.h1("1. Gemeinsame Modellierungsarchitektur, Stoffwerte & Zustandsdiagramme")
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
            ("libsig", "CLOC / INT0 / LAG1 / MOD00 / SIGCOMP0 / SIGMOVAVG0", "Simulationsuhr (Zyklus- und Diagramm-Sweep-Taktung), begrenzte Integratoren (Beladung X, Konzentrationen ξ_r, ξ_a), Ventil-Verzögerungsglieder (PT1), Modulo-Zykluszeitgeber, Komparatoren und gleitende Zyklusmittelwerte."),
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

    d.h2("1.2 Herkunft, Gültigkeitsbereiche und Validierung der verwendeten Stoffwerte")
    d.p(
        "Für die physikalische Belastbarkeit eines Simulationsmodells ist die eindeutige Rückverfolgbarkeit aller "
        "hinterlegten Stoffdaten unerlässlich. Beide Simcenter-Amesim-Modelle verwenden ausschließlich dokumentierte, "
        "gegen internationale Referenzformulierungen (ASHRAE/McNeely, IAPWS-95/CoolProp) sowie konsistent zu den "
        "Tabellen und Rechenbeispielen in Kapitel 8 bis 10 und Anhang B des Lehrbuchs „Kältetechnik“ [9] "
        "validierte Korrelationen. Tabelle 2 fasst sämtliche Stoffwert-Quellen, ihre Gültigkeitsgrenzen, "
        "Bezugszustände und nachgewiesenen Genauigkeiten zusammen."
    )
    d.table(
        "Vollständiger Herkunftsnachweis, Gültigkeitsbereiche und Genauigkeit aller verwendeten Stoffdaten.",
        ["Stoffsystem / Größe", "Primärquelle & Referenz", "Gültigkeitsbereich & Bezugszustand", "Einsatz im Modell & verifizierte Genauigkeit"],
        [
            ("H₂O/LiBr-Lösung:\nDühring-Gleichgewicht\nϑ_Lsg(ξ, ϑ_ref)",
             "ASHRAE Handbook – Fundamentals [1]; Originalkorrelation L. A. McNeely (1979) [2]; identisch zu Lehrbuch librlib.py & Anhang B [9]",
             "45 % < ξ < 70 % (Salz-Massenanteil),\n5 °C < ϑ_ref < 110 °C",
             "SC_LiBr_Gleichgewicht (kubische Polynome A(ξ), B(ξ)); 0,0000 % Abweichung zu den Dampftafeln in Anhang B."),
            ("H₂O/LiBr-Lösung:\nSpezifische Enthalpie\nh(ξ, ϑ)",
             "ASHRAE Handbook – Fundamentals [1] / McNeely (1979) [2]; identisch zu librlib.py & Anhang B [9]",
             "40 % < ξ < 70 %,\n15 °C < ϑ < 165 °C;\nBezug: h'(0 °C) = 0 kJ/kg (fl. Wasser)",
             "SC_LiBr_Prozess_LWU (Polynom 4. Grades in ξ, 2. Grades in ϑ); exakte Übereinstimmung mit Anhang B und Bsp. 9.2–9.3."),
            ("H₂O/LiBr-Lösung:\nKristallisationsgrenze\nϑ_krist(ξ_a)",
             "Kubischer Fit an die 6 Löslichkeits-Richtwerte aus Lehrbuch Kap. 8 (fig_ch08.py [9], nach ASHRAE / Herold et al. [7])",
             "ξ_cr = 58,8 … 70,9 % bei ϑ = 0 … 100 °C\n(Stützpunkte: 58,8 / 61,5 / 63,6 / 65,5 / 67,7 / 70,9 %)",
             "SC_LiBr_Prozess_LWU (Warnfunktion ΔT_Krist); Fit-Residuum ≤ 0,36 K über alle 6 Stützpunkte (glatte C^∞-Kurve)."),
            ("H₂O/LiBr-Lösung:\nDichte ρ_Lsg",
             "Konstanter Betriebs-Mittelwert nach ASHRAE / Herold et al. [7]",
             "ρ_Lsg = 1600 kg/m³\n(typisch für ξ ≈ 55–60 % bei 35–40 °C)",
             "SC_LiBr_Prozess_LWU (nur Lösungspumpe P_P ≈ 4,15 W; reale Spanne 1580–1680 kg/m³ ändert P_P um < 0,2 W)."),
            ("Externe Wasserkreisläufe\n(Heiß-, Kühl-, Kaltwasser)",
             "Simcenter Amesim 2404 eingebautes Fluidmodell TFFD3_PURE_WATER (libthh) [10]",
             "Flüssiges Reinstwasser bei 2 barA,\n0 °C < ϑ < 120 °C",
             "Alle TFPHE00-Wärmeübertrager und Rohrleitungen: exakte ρ(T,p), c_p(T,p), μ(T,p), λ(T,p)."),
            ("Kältemittel Wasser (R718)\nim Tiefvakuum:\np_s, h', h'', s', s'', v', v''",
             "Analytische Antoine- & Dampfkorrelationen, kalibriert gegen IAPWS-95 (Wagner & Pruß 2002 [3]) via CoolProp Water (Bell et al. 2014 [4])",
             "0 °C ≤ ϑ ≤ 100 °C;\nBezug: h'(0 °C) = 0 kJ/kg,\ns'(0 °C) = 0 kJ/(kg·K) (IAPWS-95)",
             "Beide Modelle & SC_Zustandsdiagramme; im Sorptionsbereich 4–50 °C: p_s < 0,22 %, h'' & s'' < 0,10 %, v'' < 0,43 % (Details Tab. 3)."),
            ("Silicagel / Wasser:\nModellisotherme & Bettmasse",
             "Lehrbuch Kältetechnik Kap. 10 (Gl. 10.2, Bsp. 10.1 & 10.2) [9]; typische Richtwerte nach Wang et al. [8]",
             "X*(φ) = 0,45·φ^0,9 (0 ≤ φ ≤ 1),\nΔh_Ads = 2800 kJ/kg,\n40 kg Silicagel + 25 kg Al-WÜ",
             "SC_Sorption_Ads1/2 und THC100 (C_Bett = 59,3 kJ/K); direkte Vergleichbarkeit mit Handrechnung Kap. 10."),
            ("Silicagel / Wasser:\nArrhenius-LDF-Kinetik",
             "Sakoda & Suzuki (1984) [5] sowie Chua, Ng, Malek, Kashiwagi, Akisawa & Saha (1999) [6] für Typ-RD-Silicagel",
             "k_0 = 2,0·10^5 s⁻¹, E_a/R = 5051,7 K\n(E_a = 42,0 kJ/mol; 20–90 °C)",
             "SC_Sorption_Ads1/2 (LDF-Stoffübergang): τ_LDF ≈ 86 s bei 30 °C bzw. ≈ 10 s bei 75 °C."),
        ],
        col_widths=[3.2, 4.3, 4.0, 5.3],
        alignments=["l", "l", "l", "l"],
    )

    d.h3("1.2.1 Kalibrierung und Validierung der Wasser-Stoffdaten (R718) gegen IAPWS-95")
    d.p(
        "Da beide Sorptionskältemaschinen Wasser (R718) als Kältemittel im Temperaturbereich 0 bis 100 °C unter "
        "Tiefvakuum einsetzen, verwenden beide Modelle dieselben glatt differenzierbaren, direkt gegen die "
        "internationale Referenz-Zustandsgleichung IAPWS-95 [3] (über CoolProp Water [4]) kalibrierten Beziehungen "
        "für Dampfdruck p_s(ϑ), spezifische Enthalpie h, spezifische Entropie s und spezifisches Volumen v:"
    )
    d.eq(
        r"p_s(\vartheta) = \exp\!\left(18{,}89578 - \frac{3999{,}26}{234{,}0437 + \vartheta}\right) \quad [\text{mbar}], \quad \vartheta \text{ in °C}",
        "Antoine-Dampfdruckgleichung für reines Wasser (R718); max. relativer Fehler 0,21 % über 0,01–100 °C."
    )
    d.eq(
        r"h'(\vartheta) = 4{,}186\,\vartheta, \qquad h''(\vartheta) = 2501{,}0 + 1{,}86\,\vartheta, \qquad h_{\text{ü}}(\vartheta, \vartheta_s) = h''(\vartheta_s) + c_{p,v}\,(\vartheta - \vartheta_s) \;\; [\text{kJ/kg}]",
        "Spezifische Enthalpien von siedendem Wasser h', Sattdampf h'' und überhitztem Dampf (c_p,v = 1,86–1,90 kJ/(kg·K))."
    )
    d.eq(
        r"s'(\vartheta_s) = 4{,}186\,\ln\!\left(\frac{T_s}{273{,}15\,\text{K}}\right), \qquad s''(\vartheta_s) = s'(\vartheta_s) + \frac{h''(\vartheta_s) - h'(\vartheta_s)}{T_s}, \qquad s = s'(\vartheta_s) + x\,\frac{h'' - h'}{T_s} + 1{,}86\,\ln\!\left(\frac{T}{T_s}\right)",
        "Spezifische Entropie s in kJ/(kg·K) entlang Siede-, Nassdampf- und Überhitzungsbereich (mit T = ϑ + 273,15 K)."
    )
    d.eq(
        r"v' \approx 0{,}001005\;\frac{\text{m}^3}{\text{kg}}, \qquad v_{\text{Dampf}}(p, T) = \frac{R_{\text{H}_2\text{O}}\,T}{p} = \frac{461{,}52\,\text{J/(kg}\cdot\text{K)}\cdot T}{100\,\text{Pa/mbar}\cdot p_{\text{mbar}}}, \qquad v = v' + x\,(v_{\text{Dampf}} - v')",
        "Spezifisches Volumen v in m³/kg (im Tiefvakuum p < 100 mbar verhält sich Wasserdampf mit Z > 0,997 nahezu exakt wie ein ideales Gas)."
    )
    d.p(
        "Zur quantitativen Absicherung dokumentiert Tabelle 3 den direkten Zahlenvergleich zwischen den in Simcenter "
        "Amesim hinterlegten Gleichungen und der exakten IAPWS-95-Referenz (CoolProp Water) sowohl entlang der "
        "Sättigungslinie (0,01 bis 100 °C) als auch an den realen überhitzten Austrittspunkten (Punkt 2) beider "
        "Sorptionsanlagen."
    )
    d.table(
        "Validierung der R718-Stoffkorrelationen in Simcenter Amesim gegen IAPWS-95 (CoolProp Water).",
        ["Zustand / Temperatur", "p_s [mbar]\nAmesim / IAPWS (Δ%)", "h' [kJ/kg]\nAmesim / IAPWS", "h'' bzw. h [kJ/kg]\nAmesim / IAPWS (Δ%)", "s'' bzw. s [kJ/(kg·K)]\nAmesim / IAPWS (Δ%)", "v'' bzw. v [m³/kg]\nAmesim / IAPWS (Δ%)"],
        [
            ("Sätt. 0,01 °C (Tripelpkt.)", "6,10 / 6,12 (−0,21 %)", "0,04 / 0,00", "2501,0 / 2500,9 (+0,00 %)", "9,1559 / 9,1555 (+0,00 %)", "206,56 / 205,99 (+0,27 %)"),
            ("Sätt. 5,0 °C (Verdampfer)", "8,72 / 8,73 (−0,07 %)", "20,93 / 21,02", "2510,3 / 2510,1 (+0,01 %)", "9,0257 / 9,0248 (+0,01 %)", "147,23 / 147,01 (+0,15 %)"),
            ("Sätt. 30,0 °C (Verfl. Ads.)", "42,50 / 42,47 (+0,08 %)", "125,58 / 125,73", "2556,8 / 2555,6 (+0,05 %)", "8,4561 / 8,4520 (+0,05 %)", "32,92 / 32,88 (+0,12 %)"),
            ("Sätt. 40,0 °C (Verfl. LiBr)", "73,87 / 73,85 (+0,02 %)", "167,44 / 167,53", "2575,4 / 2573,5 (+0,07 %)", "8,2615 / 8,2555 (+0,07 %)", "19,57 / 19,52 (+0,26 %)"),
            ("Sätt. 60,0 °C", "199,31 / 199,46 (−0,08 %)", "251,16 / 251,18", "2612,6 / 2608,8 (+0,14 %)", "7,9194 / 7,9081 (+0,14 %)", "7,714 / 7,667 (+0,61 %)"),
            ("Sätt. 85,0 °C", "578,61 / 578,67 (−0,01 %)", "355,81 / 356,01", "2659,1 / 2651,3 (+0,29 %)", "7,5652 / 7,5434 (+0,29 %)", "2,857 / 2,826 (+1,09 %)"),
            ("Sätt. 100,0 °C (1 bar)", "1015,9 / 1014,2 (+0,17 %)", "418,60 / 419,17", "2687,0 / 2675,6 (+0,43 %)", "7,3849 / 7,3541 (+0,42 %)", "1,695 / 1,672 (+1,40 %)"),
            ("**Überh. Pkt. 2 (Ads.)**\n42,64 mbar · 80,14 °C", "42,64 mbar (vorgeg.)", "–", "**2652,1 / 2650,5 (+0,06 %)**", "**8,7393 / 8,7402 (−0,01 %)**", "**38,24 / 38,21 (+0,08 %)**"),
            ("**Überh. Pkt. 2 (LiBr)**\n70,69 mbar · 84,76 °C", "70,69 mbar (vorgeg.)", "–", "**2660,5 / 2658,9 (+0,06 %)**", "**8,5303 / 8,5305 (−0,00 %)**", "**23,37 / 23,34 (+0,13 %)**"),
        ],
        col_widths=[3.1, 3.1, 2.2, 2.9, 2.8, 2.7],
        alignments=["l", "c", "c", "c", "c", "c"],
    )
    d.p(
        "Im tatsächlichen Arbeitsbereich beider Sorptionskältemaschinen (4 bis 45 °C Sättigung sowie überhitzter "
        "Austreiber-/Desorberdampf bis 85 °C bei p < 80 mbar) liegen sämtliche Abweichungen unter 0,26 % – an den "
        "überhitzten Austrittspunkten sogar unter 0,13 %. Erst nahe Atmosphärendruck (100 °C) macht sich bei v'' "
        "der beginnende Realgasfaktor von Wasserdampf (Z ≈ 0,986) mit +1,4 % Abweichung bemerkbar."
    )

    d.callout(
        "Wichtiger Hinweis zum Enthalpie- und Entropie-Bezugszustand (IAPWS-95 vs. IIR)",
        "Im Lehrbuch „Kältetechnik“ (Anhang B) verwenden klassische Kältemittel wie R134a, R32 oder R290 die "
        "IIR-Konvention (h'(0 °C) = 200 kJ/kg, s'(0 °C) = 1 kJ/(kg·K)). Für Wasser (R718) und wässrige "
        "LiBr-Lösungen gilt jedoch international – sowohl in IAPWS-95 / CoolProp Water als auch in den ASHRAE-"
        "Polynomen nach McNeely (1979) – der Bezugszustand h'(0 °C) = 0 kJ/kg und s'(0 °C) = 0 kJ/(kg·K) für "
        "siedendes flüssiges Wasser am Tripelpunkt (0,01 °C). Beide Simcenter-Amesim-Modelle halten diesen "
        "einheitlichen Bezugszustand streng ein, sodass Dampf- und Lösungsenthalpien in allen Bilanzen direkt "
        "kompatibel sind.",
        bg=HEX_WARN_BG, ec=HEX_WARN_EC,
    )

    d.h3("1.2.2 Herkunft und fachliche Einordnung der H₂O/LiBr- und Silicagel-Stoffdaten")
    d.p(
        "Lithiumbromid-Lösung (H₂O/LiBr): Die in SC_LiBr_Gleichgewicht und SC_LiBr_Prozess_LWU implementierten "
        "Polynome A(ξ), B(ξ) sowie H_A(ξ), H_B(ξ), H_C(ξ) (vollständige Koeffiziententabelle in Abschnitt 3.3) "
        "stammen unmittelbar aus dem ASHRAE Handbook – Fundamentals [1] und gehen auf die wegweisende experimentelle "
        "Aufbereitung von L. A. McNeely (1979) [2] zurück. Dieselben Koeffizienten werden im Lehrbuch-Skript "
        "scripts/librlib.py zur Erzeugung der Stoffwerttabellen in Anhang B und aller Beispiele in Kapitel 8 und 9 "
        "verwendet [9]. Für moderne zweistufige Hochtemperatur-Absorptionsmaschinen existieren in der Fachliteratur "
        "zwar erweiterte Zustandsgleichungen bis 227 °C (z. B. Pátek & Klomfar 2006), für einstufige Anlagen im "
        "Standardbereich 45 < ξ < 70 % und 15 < ϑ < 165 °C bleibt die ASHRAE/McNeely-Korrelation jedoch der weltweit "
        "anerkannte Auslegungsstandard. Die Kristallisationsgrenze ϑ_krist(ξ_a) ist als glattes kubisches "
        "Ausgleichspolynom an die sechs Löslichkeits-Stützpunkte aus Kapitel 8 (0 bis 100 °C) angepasst (maximaler "
        "Fehler 0,36 K bei 60 °C). Sie bildet die reale, aus einzelnen Hydrat-Ästen (LiBr·3H₂O, LiBr·2H₂O, "
        "LiBr·H₂O; vgl. [7]) zusammengesetzte Löslichkeitskurve bewusst als C^∞-glatte Sicherheits-Warnfunktion ab."
    )
    d.p(
        "Silicagel / Wasser: Die Gleichgewichtsisotherme X*(φ) = 0,45·φ^0,9, die isostere Adsorptionsenthalpie "
        "Δh_Ads = 2800 kJ/kg sowie die Adsorber-Auslegung (40 kg Silicagel mit c = 0,92 kJ/(kg·K) auf einem 25-kg-"
        "Aluminium-Wärmeübertrager mit c = 0,90 kJ/(kg·K)) entsprechen exakt Kapitel 10 (Beispiele 10.1 und 10.2) [9]. "
        "In der Forschungsliteratur werden für spezifische Silicagel-Sorten (z. B. Fuji Davison Typ RD oder Typ A) "
        "häufig dreiparametrige Tóth- oder Dubinin-Astakhov-Isothermen angepasst [8]; die zweiparametrige Potenz-"
        "Modellisotherme bildet Typ-RD-Silicagel im relevanten Relativdruckbereich φ = 0,05 bis 0,35 jedoch mit "
        "hoher Anschaulichkeit und analytischer Invertierbarkeit ab. Für die dynamische Stoffübergangsgeschwindigkeit "
        "zwischen Dampfraum und Silicagel-Korn wird das klassische Linear-Driving-Force-Modell (LDF) mit der "
        "Arrhenius-Diffusionskonstanten nach Sakoda & Suzuki (1984) [5] und Chua et al. (1999) [6] verwendet "
        "(k_0 = 15·D_s0/R_p² = 2,0·10^5 s⁻¹, Aktivierungsenergie E_a = 42,0 kJ/mol ⇒ E_a/R = 5051,7 K)."
    )

    d.h2("1.3 Gemeinsames Diagramm-Modul SC_Zustandsdiagramme (log p,h · T,s · log p,log v)")
    d.p(
        "Standardmäßig stellt Simcenter Amesim einen eingebauten Thermodynamic Plotter (Menü Plots → Thermodynamic) "
        "für Zweiphasen-Rohrnetzmodelle (libtpf mit TPFGS010) sowie ausgewählte libthh-/libpn-Fluidmodelle bereit [10]. "
        "Da beide Sorptionskälteanlagen auf der Kältemittelseite bewusst ohne numerisch steife libtpf-Vakuumkomponenten "
        "arbeiten, wurde das wiederverwendbare Superkomponenten-Modul SC_Zustandsdiagramme (Skript diag_module.py) "
        "entwickelt und in beide .ame-Modelle integriert."
    )
    d.p(
        "Das Modul ist rein algebraisch aufgebaut (0 zusätzliche Zustandsgrößen, 0 algebraische Schleifen) und "
        "beeinflusst die Anlagenphysik in keiner Weise. Aus den jeweils momentanen Betriebstemperaturen – Verdampfer "
        "ϑ_0, Verflüssiger ϑ_c sowie Desorber- bzw. Austreibertemperatur ϑ_Des (= max(ϑ_Ads1, ϑ_Ads2) bzw. ϑ_4) – "
        "durchfährt ein interner Taktgeber (CLOC → MOD00 mit Periode T_sweep = 60 s) kontinuierlich den vollständigen "
        "geschlossenen Kältemittel-Kreisprozess (4 → 1 → 2 → 2' → 3 → 4) über fünf monotone, normierte Rampenfunktionen "
        "r_1(u) bis r_5(u) mit u = (t mod 60 s) / 60 s ∈ [0, 1):"
    )
    d.eq(
        r"\ln p(u) = \ln p_0 + (\ln p_c - \ln p_0)\,(r_2 - r_5), \qquad h(u) = h_3 + (h_1 - h_3)\,r_1 + (h_2 - h_1)\,r_2 + (h_{2'} - h_2)\,r_3 + (h_3 - h_{2'})\,r_4",
        "Geschlossene Parametrisierung von Druck p(u) und Enthalpie h(u) mit exakten ganzzahligen Eck-Sekunden t_mod = 0, 15, 30, 36, 48, 60 s."
    )
    d.eq(
        r"\vartheta(u) = \vartheta_s\!\left(p(u)\right) + (\vartheta_{\text{Des}} - \vartheta_c)\,(r_2 - r_3), \qquad x(p, h) = \operatorname{clamp}_{[0,1]}\!\left(\frac{h - h'(\vartheta_s)}{h''(\vartheta_s) - h'(\vartheta_s)}\right)",
        "Temperaturprofil (isotherm im Nassdampfgebiet, linear überhitzt im Abschnitt 1 → 2 → 2') und Dampfgehalt x."
    )
    d.p(
        "Ein nachgeschalteter DYNFUNC00-Block berechnet daraus die exakten Entropie- und Volumenwerte nach Gl. (3) "
        "und (4) und stellt alle fünf Zustandsgrößen als klar benannte Monitore direkt auf dem Haupt-Schaltbild "
        "bereit: Diag_p_mbar, Diag_h_kJ_kg, Diag_T_degC, Diag_s_kJ_kgK und Diag_v_m3_kg. Damit lassen sich direkt "
        "in Simcenter Amesim per X-Y-Plot (oder in 300-dpi-Qualität mit IAPWS-95-Nassdampfglocke via "
        "plot_zustandsdiagramme.py) alle drei klassischen Kältetechnik-Diagramme (log p,h · T,s · log p,log v) "
        "jederzeit für beliebige Betriebspunkte erzeugen."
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
        "Simcenter-Amesim-Schaltbild von Adsorptionskaelteanlage_Silicagel.ame mit originalen Amesim-2404-Bibliothekssymbolen (86 Top-Level-Komponenten, 110 Leitungen, 7 Superkomponenten inkl. SC_Zustandsdiagramme; orange: libthh, braun: libth, rot strichpunktiert: libsig).",
        width_cm=16.6,
    )

    d.h2("2.2 Aufbau der 7 Superkomponenten und physikalischen Apparate")
    d.table(
        "Struktur der 7 Superkomponenten in Adsorptionskaelteanlage_Silicagel.ame.",
        ["Superkomponente", "Eingangsports", "Ausgangsports", "Interne Funktion & Bausteine"],
        [
            ("SC_Zyklussteuerung", "T_w1_out, T_w2_out", "T_w1_in, m_w1,\nT_w2_in, m_w2, mode", "CLOC → 2× MOD00 (2·t_half, t_half) → 2× SIGCOMP0 (Halbzyklus h1, WRG-Phase hr) → DYNFUNC00 → 2× LAG1 (τ_valve = 3 s) für glatte Ventilumschaltung und WRG-Rückführung."),
            ("SC_Sorption_Ads1 /\nSC_Sorption_Ads2", "T_bed, p_evap,\np_cond, T_evap", "X_i, p_Ads_i,\nm_ads_i, m_des_i,\nH_des_i, Q_sorp_i", "Zustandsintegrator INT0 für Beladung X_i [kg/kg] + DYNFUNC00 mit Modellisotherme, Arrhenius-LDF-Kinetik, selbsttätiger Dampfklappen-Logik, Kammerdruck-Klemmung und Sorptionswärme."),
            ("SC_Verfluessiger_Physik", "T_c, m_des_1, m_des_2,\nH_des_1, H_des_2", "p_cond [mbar],\nm_des_ges, Q_cond_W", "Zwei entkoppelte DYNFUNC00-Blöcke (trennt p_c(T_c) von Q_cond → 0 algebraische Schleifen!): berechnet Hochdruck p_c und Kondensationswärme inkl. Dampfüberhitzung."),
            ("SC_Verdampfer_Physik", "T_0, T_c,\nm_ads_1, m_ads_2", "p_evap [mbar],\nm_ads_ges, Q_evap_W", "Zwei entkoppelte DYNFUNC00-Blöcke: berechnet Tiefvakuumdruck p_0(T_0) und Verdampfungskälte Q_evap = −(m_ads,1 + m_ads,2)·[h''(T_0) − h'(T_c)]."),
            ("SC_Kennzahlen_KPI", "Q_w1_W, Q_w2_W,\nQ_0_W, Q_c_W, mode", "Q0_inst, QH_inst,\nQ0_avg, QH_avg,\nCOP, SCP, Q_rk_avg, E_bal", "Trennt über exakte Schaltpolynome für mode ∈ {−1, 0, +1} externe Heiz- und Kühlleistungen, mittelt über 4× SIGMOVAVG0 (Fenster 2·t_half) und berechnet COP, SCP und Energiebilanzfehler."),
            ("SC_Zustandsdiagramme", "T_0, T_c,\nT_ads1, T_ads2", "Diag_p_mbar, Diag_h_kJ_kg,\nDiag_T_degC, Diag_s_kJ_kgK,\nDiag_v_m3_kg", "Rein algebraischer 60-s-Sweep (CLOC → MOD00 → 2× DYNFUNC00) über den geschlossenen R718-Kreisprozess (4 → 1 → 2 → 2' → 3 → 4) für direkte log p,h-, T,s- und log p,log v-Plots in Amesim."),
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

    d.h2("2.5 Thermodynamische Zustandsdiagramme des Kältemittels R718 (Adsorption)")
    d.p(
        "Abbildung 4 zeigt den direkt aus den fünf Signalen von SC_Zustandsdiagramme (letzter 60-s-Sweep am "
        "Simulationsende t = 3300–3360 s) ausgelesenen Kältemittel-Kreisprozess der Adsorptionskältemaschine über "
        "der exakten IAPWS-95-Nassdampfglocke (CoolProp Water) im log p,h-, T,s- und log p,log v-Diagramm. "
        "Die zugehörigen fünf Eckzustände sind in Tabelle 6 zusammengestellt."
    )
    d.figure(
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Zustandsdiagramme.png"),
        "Thermodynamische Zustandsdiagramme des Kältemittelkreislaufs (R718) der Adsorptionskältemaschine direkt aus SC_Zustandsdiagramme: (a) log p,h-Diagramm, (b) T,s-Diagramm mit Desorber-Überhitzung & Drosselung, (c) log p,log v-Diagramm.",
        width_cm=16.6,
    )
    d.table(
        "Eckzustände des R718-Kreisprozesses aus SC_Zustandsdiagramme in Adsorptionskaelteanlage_Silicagel.ame (t = 3300–3360 s).",
        ["Punkt", "Prozesszustand", "p [mbar]", "ϑ [°C]", "h [kJ/kg]", "s [kJ/(kg·K)]", "v [m³/kg]"],
        [
            ("4", "Verdampfereintritt nach Drossel (x_4 ≈ 4,2 %)*", "9,22", "5,80", "127,4", "0,4575", "5,786"),
            ("1", "Verdampferaustritt (Sattdampf x = 1)", "9,30", "5,93", "2512,0", "9,0021", "138,46"),
            ("2", "Desorberaustritt (überhitzter Wasserdampf)", "42,64", "80,14", "2652,1", "8,7393", "38,24"),
            ("2'", "Taupunkt im Verflüssiger (x = 1)", "42,46", "29,98", "2556,8", "8,4564", "32,95"),
            ("3", "Verflüssigeraustritt (Kondensat x = 0)", "42,12", "29,84", "124,9", "0,4341", "0,001005"),
        ],
        col_widths=[1.2, 6.2, 1.8, 1.7, 2.0, 2.1, 1.8],
        alignments=["c", "l", "r", "r", "r", "r", "r"],
    )
    d.p(
        "*Hinweis zur Periodik: Da die Adsorptionskältemaschine dynamisch im 7-Minuten-Takt arbeitet, driften "
        "Verdampfer- und Verflüssigertemperatur während des 60-s-Diagramm-Sweeps geringfügig (≈ 0,2–0,6 K), sodass "
        "h_4 (bei t = 3300 s) und h_3 (bei t = 3348 s) leicht voneinander abweichen. Besonders eindrucksvoll zeigt "
        "das log p,log v-Diagramm (Abbildung 4c) den physikalischen Grund für die großen Dampfquerschnitte von "
        "Wasser-Sorptionsanlagen: Das spezifische Dampfvolumen steigt im Verdampfer (Punkt 1) auf 138,5 m³/kg – "
        "mehr als das 137.000-Fache des flüssigen Kondensats (Punkt 3, v' = 0,0010 m³/kg)."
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
        "Simcenter-Amesim-Schaltbild von Absorptionskaelteanlage_LiBr.ame mit originalen Amesim-2404-Bibliothekssymbolen (85 Komponenten, 98 Leitungen, 4 Superkomponenten inkl. SC_Zustandsdiagramme; man beachte die orangefarbene libthh-Kühlwasser-Reihenleitung vom Absorber zum Verflüssiger).",
        width_cm=16.6,
    )

    d.h2("3.2 Aufbau der 4 Superkomponenten und 4 Apparate")
    d.table(
        "Struktur der 4 Superkomponenten in Absorptionskaelteanlage_LiBr.ame.",
        ["Superkomponente", "Eingangsports", "Ausgangsports", "Interne Funktion & Bausteine"],
        [
            ("SC_LiBr_Gleichgewicht", "T_1 (Abs), T_4 (Gen),\nT_0 (Vdp), T_c (Vfl)", "xi_r [%], xi_a [%],\np_0_mbar, p_c_mbar", "Löst die kubische ASHRAE-Dühring-Beziehung exakt über 2 dynamische Konzentrations-Integratoren (INT0, τ_sol = 20 s) ohne algebraische Schleife und berechnet p_0(T_0), p_c(T_c)."),
            ("SC_LiBr_Prozess_LWU", "T_1, T_4, T_0, T_c,\nxi_r, xi_a", "Q_gen_W, Q_abs_W,\nQ_cond_W, Q_evap_W,\nm_D, f, T_5, Q_LWU,\ndT_Krist, P_Pumpe", "Massen- und Salzbilanz, Lösungswärmeübertrager (eps_LWU), exakte biquadratische ASHRAE-Enthalpien h(ξ, ϑ), 4 energieerhaltende Prozesswärmeströme, Kristallisationsabstand und Lösungspumpe."),
            ("SC_LiBr_Kennzahlen", "Q_0_W, Q_H_W,\nQ_A_W, Q_c_W", "Q0_kW, QH_kW, QA_kW,\nQc_kW, Qrk_kW,\nCOP, COP_WP, E_bal", "Wandelt alle 4 THPOT0-Sensoren in kW um und berechnet Rückkühlleistung, Kälte-COP ζ, Wärmepumpen-Heizzahl (1 + ζ) sowie das momentane Energiebilanz-Residuum."),
            ("SC_Zustandsdiagramme", "T_0 (Vdp), T_c (Vfl),\nT_4 (Gen)", "Diag_p_mbar, Diag_h_kJ_kg,\nDiag_T_degC, Diag_s_kJ_kgK,\nDiag_v_m3_kg", "Rein algebraischer 60-s-Sweep (CLOC → MOD00 → 2× DYNFUNC00) über den stationären R718-Kreisprozess (4 → 1 → 2 → 2' → 3 → 4) für direkte log p,h-, T,s- und log p,log v-Plots in Amesim."),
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
        "Abbildung 7d bestätigt quantitativ die Faustregel aus Kapitel 9: Eine Absenkung der Kühlwasser-Vorlauftemperatur "
        "um 7 K (von 31,0 °C auf 24,0 °C bei 95 °C Heißwasser) steigert die Kälteleistung von 77,3 kW auf 107,5 kW (+39 %) "
        "und den COP von 0,719 auf 0,748 – dies entspricht dem Effekt von rund +15 K höherer Antriebstemperatur. "
        "Gleichzeitig zeigt die Amesim-Studie klar die Kristallisationsgrenze: Bei gleichzeitig heißem Antriebswasser "
        "(110 °C) und kaltem Kühlwasser (24 °C) sinkt der Sicherheitsabstand ΔT_Krist von +41 K auf nur noch +7,5 K ab."
    )

    d.h2("3.5 Thermodynamische Zustandsdiagramme des Kältemittels R718 (H₂O/LiBr)")
    d.p(
        "Ergänzend zum Lösungs-Kreisprozess im Dühring-Diagramm (Abbildung 7c) zeigt Abbildung 8 den stationären "
        "Kältemittel-Kreisprozess (Wasser R718) der H₂O/LiBr-Absorptionskältemaschine direkt aus den Ausgangssignalen "
        "von SC_Zustandsdiagramme im log p,h-, T,s- und log p,log v-Diagramm (Eckpunkte in Tabelle 10)."
    )
    d.figure(
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Zustandsdiagramme.png"),
        "Thermodynamische Zustandsdiagramme des Kältemittelkreislaufs (R718) der H₂O/LiBr-Absorptionskältemaschine direkt aus SC_Zustandsdiagramme: (a) log p,h-Diagramm, (b) T,s-Diagramm, (c) log p,log v-Diagramm.",
        width_cm=16.6,
    )
    d.table(
        "Stationäre Eckzustände des R718-Kreisprozesses aus SC_Zustandsdiagramme in Absorptionskaelteanlage_LiBr.ame.",
        ["Punkt", "Prozesszustand", "p [mbar]", "ϑ [°C]", "h [kJ/kg]", "s [kJ/(kg·K)]", "v [m³/kg]"],
        [
            ("4", "Verdampfereintritt nach Drossel (x_4 = 5,78 %)", "8,58", "4,77", "164,0", "0,5907", "8,648"),
            ("1", "Verdampferaustritt (Sattdampf x = 1)", "8,58", "4,77", "2509,9", "9,0315", "149,48"),
            ("2", "Austreiberaustritt (überhitzter Wasserdampf)", "70,69", "84,76", "2660,5", "8,5303", "23,37"),
            ("2'", "Taupunkt im Verflüssiger (x = 1)", "70,69", "39,18", "2573,9", "8,2769", "20,39"),
            ("3", "Verflüssigeraustritt (Kondensat x = 0)", "70,69", "39,18", "164,0", "0,5611", "0,001005"),
        ],
        col_widths=[1.2, 6.2, 1.8, 1.7, 2.0, 2.1, 1.8],
        alignments=["c", "l", "r", "r", "r", "r", "r"],
    )
    d.p(
        "Im stationären Betrieb der LiBr-Anlage schließt die isenthalpe Kondensatdrosselung (3 → 4) exakt senkrecht "
        "bei h_3 = h_4 = 164,0 kJ/kg (Dampfgehalt nach Entspannung x_4 = 5,78 %; irreversible Drossel-Entropieproduktion "
        "Δs_34 = +0,0296 kJ/(kg·K) im T,s-Diagramm sichtbar). Die spezifische Kälteleistung q_0 = h_1 − h_4 = 2345,9 kJ/kg "
        "multipliziert mit dem ausgetriebenen Dampfstrom ṁ_D = 39,37 g/s ergibt exakt die ausgewiesene Kälteleistung "
        "Q̇_0 = 92,36 kW."
    )

    # =========================================================================
    # KAPITEL 4: DIREKTVERGLEICH, PRAXISLEITFADEN & LITERATURVERZEICHNIS
    # =========================================================================
    d.page_break()
    d.h1("4. Systemvergleich, Praxisleitfaden & Literaturverzeichnis")

    d.h2("4.1 Direkter Vergleich der beiden Amesim-Modelle")
    d.table(
        "Vergleich der beiden entwickelten Simcenter-Amesim-Sorptionsmodelle.",
        ["Merkmal", "Adsorptionskältemaschine\n(Silicagel / H₂O)", "Absorptionskältemaschine\n(H₂O / LiBr-Lösung)"],
        [
            ("Modell-Datei (.ame)", "Adsorptionskaelteanlage_Silicagel.ame", "Absorptionskaelteanlage_LiBr.ame"),
            ("Top-Level-Aufbau", "86 Komponenten, 110 Leitungen, 7 Superkomponenten", "85 Komponenten, 98 Leitungen, 4 Superkomponenten"),
            ("Stoffdaten-Basis", "Modellisotherme Kap. 10, Sakoda/Chua LDF, IAPWS-95 R718", "ASHRAE/McNeely (1979) Dühring & h(ξ,ϑ), IAPWS-95 R718"),
            ("Betriebsweise", "Periodisch (2 Adsorber im 180°-Gegentakt, 4-Wege-Ventile)", "Kontinuierlich (Lösungskreislauf mit Pumpe & LWÜ)"),
            ("Antriebstemperatur (Standard / Min.)", "85 °C (ab ca. 55 °C nutzbar)", "95 °C (ab ca. 75 °C nutzbar)"),
            ("Nenn-Kälteleistung im Modell", "10,94 kW (Mittelwert über Vollzyklus)", "92,36 kW (stationär kontinuierlich)"),
            ("Wärmeverhältnis ζ (COP)", "0,540 (ohne WRG) / 0,610 (mit 35 s WRG)", "0,735 (mit LWÜ) / 0,568 (ohne LWÜ)"),
            ("Interne Wärmerückgewinnung", "Periodische WRG über t_HR (Standard 0 → 35 s)", "Kontinuierlicher LWÜ über eps_LWU (Standard 0,70)"),
            ("Kristallisationsrisiko", "Keines (festes Silicagel-Granulat)", "Vorhanden – aktiv überwacht über dT_Kristallisation_K"),
            ("Integrierte Zustandsdiagramme", "SC_Zustandsdiagramme (log p,h · T,s · log p,log v)", "SC_Zustandsdiagramme (log p,h · T,s · log p,log v)"),
            ("Zustandsgrößen / Implizite Zustände", "22 explizite Zustände / 0 implizite", "16 explizite Zustände / 0 implizite"),
            ("Kompilier- / Rechenzeit (ame_gcc64)", "2,3 s Kompilierung / 3,1 s (für 3360 s Betriebszeit)", "2,6 s Kompilierung / 3,0 s (für 1800 s Betriebszeit)"),
            ("Globale Energiebilanzabweichung", "+0,022 % (Zyklusmittel)", "0,0000 % (stationär)"),
        ],
        col_widths=[4.6, 6.1, 6.1],
        alignments=["l", "l", "l"],
    )

    d.h2("4.2 Schritt-für-Schritt-Bedienung & Zustandsdiagramme in Simcenter Amesim 2404")
    d.bullets([
        ("1. Modell öffnen: ", "Öffnen Sie Adsorptionskaelteanlage_Silicagel.ame oder Absorptionskaelteanlage_LiBr.ame direkt in Simcenter Amesim 2404 (in einem Dateipfad ohne Umlaute). Alle Referenzergebnisse und die eingebetteten Superkomponenten-Icons sind bereits im Archiv gespeichert."),
        ("2. Direktes Plotten im Modus Simulation: ", "Alle zentralen Kenngrößen liegen als sprechend benannte Signal-Monitore direkt am rechten Rand bzw. an den Apparaten an (z. B. COP_zeta, Q0_mittel_kW, T_Kaltwasser_Aus, dT_Kristallisation_K) und lassen sich per Drag-and-Drop in Plots ziehen."),
        ("3. log p,h-, T,s- und log p,log v-Diagramme direkt in Amesim erzeugen: ", "Legen Sie im Modus Simulation einen X-Y-Plot an und schränken Sie den Zeitbereich auf die letzten 60 s (einen geschlossenen Sweep von SC_Zustandsdiagramme) ein:\n"
         "• log p,h-Diagramm: X = sink@Diag_h_kJ_kg, Y = sink@Diag_p_mbar (Y-Achse logarithmisch).\n"
         "• T,s-Diagramm: X = sink@Diag_s_kJ_kgK, Y = sink@Diag_T_degC.\n"
         "• log p,log v-Diagramm: X = sink@Diag_v_m3_kg (X logarithmisch), Y = sink@Diag_p_mbar (Y logarithmisch)."),
        ("4. Isosterendiagramm (Adsorption) plotten: ", "Legen Sie in Amesim einen X-Y-Plot an mit X = t1@Adsorber1_Masse und Y = sink@p_Adsorber1_mbar (Y-Achse logarithmisch skalieren) und blenden Sie die letzten 840 s (1 Vollzyklus) ein."),
        ("5. Wärmerückgewinnung bzw. LWÜ variieren: ", "Öffnen Sie Global Parameters: Bei der Adsorptionsmaschine aktiviert t_HR = 35 s die interne Wärmerückgewinnung; bei der LiBr-Anlage schaltet eps_LWU = 0 den Lösungswärmeübertrager ab (Beispiel 9.3). Danach einfach Run Simulation klicken."),
        ("6. Automatisierte Studien & Grafiken per Python-Skript: ", "Mit build_adsorptionskaelteanlage_silicagel.py, build_absorptionskaelteanlage_libr.py und diag_module.py lassen sich beide Modelle reproduzierbar neu aufbauen. Die Auswertung erfolgt über plot_ergebnisse_silicagel.py, plot_ergebnisse_libr.py und plot_zustandsdiagramme.py (300-dpi-Diagramme inkl. IAPWS-95-Glocke); sc_icons.py, render_amesim_sketches.py und create_word_doc.py erzeugen die Icons, nativen Schaltbilder und diese Dokumentation."),
    ])

    d.callout(
        "Hinweis zum eingebauten Thermodynamic Plotter in Simcenter Amesim (Plots → Thermodynamic)",
        "Für klassische Kompressionskälte- oder Wärmepumpenmodelle aus der Zweiphasen-Bibliothek (libtpf mit "
        "Fluiddefinition TPFGS010) stellt Simcenter Amesim unter Plots → Thermodynamic direkt vorgefertigte "
        "log[P]-H-, T-S-, log[P]-log[V]- und log[P]-T-Diagramme inkl. automatischer Nassdampfglocke bereit "
        "(für libthh/TFPROP3 und libpn zudem P-V- und P-T-Diagramme [10]). In den beiden Sorptionsmodellen "
        "schließt die Superkomponente SC_Zustandsdiagramme genau diese Lücke für das Tiefvakuum-Kältemittel R718, "
        "ohne numerisch steife libtpf-Rohrelemente einführen zu müssen.",
        bg=HEX_CALLOUT_BG, ec=HEX_CALLOUT_EC,
    )

    d.callout(
        "Tipp für Lehre und Parameterstudien (Design Exploration / Batch Runs)",
        "Da alle physikalischen Stellgrößen (Temperaturen, Massenströme, Halbzykluszeit t_half, WRG-Dauer t_HR, "
        "Lösungsumlauf m_sol_r, LWÜ-Wirkungsgrad eps_LWU, Wärmedurchgangswerte UA) sauber als Global Parameters "
        "gruppiert sind, eignen sich beide Modelle unmittelbar für Batch-Runs und Sensitivitätsanalysen in "
        "Simcenter Amesim – beispielsweise zur Untersuchung der optimalen Zykluszeit, der Mindestantriebstemperatur "
        "oder der Kristallisationsgrenzen bei schwankenden Rückkühltemperaturen.",
        bg=HEX_OK_BG, ec=HEX_OK_EC,
    )

    d.h2("4.3 Stoffwert- und Literaturverzeichnis")
    refs = [
        ("[1] ", "ASHRAE: ASHRAE Handbook – Fundamentals. Kapitel „Thermophysical Properties of Refrigerants“ (wässrige Lithiumbromid-Lösung). American Society of Heating, Refrigerating and Air-Conditioning Engineers, Atlanta."),
        ("[2] ", "McNeely, L. A.: Thermodynamic Properties of Aqueous Solutions of Lithium Bromide. ASHRAE Transactions 85 (1979), Part 1, S. 413–434 (Ursprungskorrelation der Dühring- und Enthalpiepolynome A(ξ), B(ξ), H_A, H_B, H_C)."),
        ("[3] ", "Wagner, W.; Pruß, A.: The IAPWS Formulation 1995 for the Thermodynamic Properties of Ordinary Water Substance for General and Scientific Use. Journal of Physical and Chemical Reference Data 31 (2002), Nr. 2, S. 387–535."),
        ("[4] ", "Bell, I. H.; Wronski, J.; Quoilin, S.; Lemort, V.: Pure and Pseudo-pure Fluid Thermophysical Property Evaluation and the Open-Source Thermophysical Property Library CoolProp. Industrial & Engineering Chemistry Research 53 (2014), Nr. 6, S. 2498–2508."),
        ("[5] ", "Sakoda, A.; Suzuki, M.: Fundamental Study on Solar Powered Adsorption Cooling System. Journal of Chemical Engineering of Japan 17 (1984), Nr. 1, S. 52–57 (LDF-Stoffübergangskinetik Silicagel/Wasser)."),
        ("[6] ", "Chua, H. T.; Ng, K. C.; Malek, A.; Kashiwagi, T.; Akisawa, A.; Saha, B. B.: Modeling the Performance of Two-Bed, Silica Gel–Water Adsorption Chillers. International Journal of Refrigeration 22 (1999), Nr. 3, S. 194–204 (Arrhenius-LDF-Parameter für Typ-RD-Silicagel)."),
        ("[7] ", "Herold, K. E.; Radermacher, R.; Klein, S. A.: Absorption Chillers and Heat Pumps. 2. Auflage, CRC Press, Boca Raton 2016 (Thermodynamik, Dichte und Kristallisationsäste wässriger LiBr-Lösungen)."),
        ("[8] ", "Wang, R. Z.; Wang, L. W.; Wu, J. Y.: Adsorption Refrigeration Technology: Theory and Application. John Wiley & Sons, Singapore 2014."),
        ("[9] ", "Rückert, F. U.: Kältetechnik – Grundlagen der Kälteerzeugung: Wärmepumpen, Kompressionskälteanlagen und Sorptionstechnik. BoD – Books on Demand, ISBN 978-3-6957-3674-4 (Kapitel 8–10, Anhang B sowie Begleitskripte librlib.py und fig_ch08.py)."),
        ("[10] ", "Siemens Digital Industries Software: Simcenter Amesim 2404 Documentation – Thermal Hydraulic Library (libthh, TFFD3_PURE_WATER), Thermal Library (libth), Signal Library (libsig) & Plotting Facilities (Thermodynamic Plotter)."),
    ]
    for pref, txt in refs:
        d.p(txt, bold_prefix=pref, space_after=3.2)

    d.save(DOCX_PATH)


if __name__ == "__main__":
    build_word_document()
