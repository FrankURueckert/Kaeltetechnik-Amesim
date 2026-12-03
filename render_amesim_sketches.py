# -*- coding: utf-8 -*-
"""
Erzeugt hochauflösende (300 dpi) Visualisierungen beider Simcenter-Amesim-Modelle:
  1. Adsorptionskaelteanlage_Silicagel_Sketch.png       – Natives Simcenter-Amesim-Schaltbild (Original-SVG-Bibliothekssymbole + Qt6)
  2. Absorptionskaelteanlage_LiBr_Sketch.png            – Natives Simcenter-Amesim-Schaltbild (Original-SVG-Bibliothekssymbole + Qt6)
  3. Adsorptionskaelteanlage_Silicagel_Architektur.png  – Klare Funktions- & Signalfluss-Architektur (Adsorption)
  4. Absorptionskaelteanlage_LiBr_Architektur.png       – Klare Funktions- & Signalfluss-Architektur (H2O/LiBr)

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" render_amesim_sketches.py
"""

import os
import glob
import re
import xml.etree.ElementTree as ET
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, FancyArrowPatch

WORK_DIR = os.path.dirname(os.path.abspath(__file__))
AME_ROOT = os.environ.get("AME", r"C:\Program Files\Simcenter\2404\Amesim")

# Offizielle Simcenter-Amesim-2404-Domänenfarben
AME_COLORS = {
    "tf":      "#F08300",  # Thermal-Hydraulic (libthh) – Amesim-Orange
    "tfr":     "#F08300",  # Thermal-Hydraulic Resistance – Amesim-Orange
    "hflow":   "#F08300",  # Thermohydraulik-Leitung / Port
    "th":      "#8B4513",  # Thermal (libth) – Amesim-Braun
    "thermal": "#8B4513",  # Thermische Leitung / Port
    "sig":     "#E60000",  # Signal, Control (libsig) – Amesim-Rot
    "signal":  "#E60000",  # Signalleitung / Port
    "default": "#2C3E50",
}

_QT_APP = None
_SVG_INDEX = None
_SVG_RENDERER_CACHE = {}


def _ensure_qt_app():
    global _QT_APP
    if _QT_APP is None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QGuiApplication, QFontDatabase
        _QT_APP = QGuiApplication.instance() or QGuiApplication([])
        # Windows-Systemschriften für Qt-Offscreen explizit registrieren (verhindert fehlende Glyphen)
        for fn in ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf", "segoeui.ttf", "segoeuib.ttf"):
            fp = os.path.join(r"C:\Windows\Fonts", fn)
            if os.path.isfile(fp):
                QFontDatabase.addApplicationFont(fp)
    return _QT_APP


def _get_svg_index():
    """Indiziert alle originalen Simcenter-Amesim-SVG-Symbole aus $AME/lib*/Icons."""
    global _SVG_INDEX
    if _SVG_INDEX is not None:
        return _SVG_INDEX
    idx = {}
    for p in glob.glob(os.path.join(AME_ROOT, "lib*", "Icons", "*.svg")):
        stem = os.path.splitext(os.path.basename(p))[0]
        idx[stem] = p
        try:
            txt = open(p, "r", encoding="utf-8", errors="ignore").read()
            m = re.search(r'<ICON\s+name="([^"]+)"', txt)
            if m:
                idx[m.group(1)] = p
        except OSError:
            pass
    _SVG_INDEX = idx
    return idx


def _is_black(val):
    if not val:
        return False
    v = val.strip().lower()
    return v in ("#000000", "#000", "black", "rgb(0,0,0)")


def _recolor_svg_bytes(svg_path, cat_color):
    """Färbt ein originales Simcenter-Amesim-SVG exakt nach Kategorie- und Port-Domänenfarben ein."""
    raw = open(svg_path, "r", encoding="utf-8", errors="ignore").read()
    # <amesim:metadata>...</amesim:metadata> vor dem XML-Parsing entfernen (oft ohne xmlns:amesim)
    raw = re.sub(r"<amesim:metadata\b.*?</amesim:metadata>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.fromstring(raw.encode("utf-8"))

    root.set("fill", cat_color)

    def walk(el, active_col):
        tag = el.tag.split("}")[-1].lower()
        eid = (el.get("id") or "").lower()
        col = active_col
        if eid.startswith("cust"):
            if "hflow" in eid:
                col = AME_COLORS["hflow"]
            elif "thermal" in eid:
                col = AME_COLORS["thermal"]
            elif "signal" in eid:
                col = AME_COLORS["signal"]
            el.set("fill", col)
            el.set("stroke", col)

        for attr in ("stroke", "fill"):
            v = el.get(attr)
            if _is_black(v):
                el.set(attr, col)

        # Inline style-Attribut ggf. anpassen
        st = el.get("style")
        if st:
            st_new = re.sub(r'(#000000|#000\b|black)', col, st, flags=re.IGNORECASE)
            el.set("style", st_new)

        if tag == "text":
            el.set("fill", col)
            el.set("stroke", "none")
            ff = el.get("font-family")
            if ff:
                el.set("font-family", ff.replace("'", "").strip())

        for ch in el:
            walk(ch, col)

    walk(root, cat_color)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _get_svg_renderer(icon_name, category):
    from PySide6.QtCore import QByteArray
    from PySide6.QtSvg import QSvgRenderer
    key = (icon_name, category)
    if key in _SVG_RENDERER_CACHE:
        return _SVG_RENDERER_CACHE[key]
    svg_map = _get_svg_index()
    svg_path = svg_map.get(icon_name)
    if not svg_path:
        _SVG_RENDERER_CACHE[key] = None
        return None
    cat_col = AME_COLORS.get(category or "default", AME_COLORS["default"])
    svg_bytes = _recolor_svg_bytes(svg_path, cat_col)
    r = QSvgRenderer(QByteArray(svg_bytes))
    _SVG_RENDERER_CACHE[key] = r if r.isValid() else None
    return _SVG_RENDERER_CACHE[key]


def _draw_supercomponent(painter, comp, sc_svg_map):
    """Rendert das reale, im .ame-Archiv eingebettete Superkomponenten-SVG samt exakten
    12-px-Simcenter-Amesim-Port-Anschlüssen."""
    from PySide6.QtCore import Qt, QRectF, QPointF, QByteArray
    from PySide6.QtGui import QPen, QBrush, QColor, QPolygonF
    from PySide6.QtSvg import QSvgRenderer

    x, y, w, h = comp["x"], comp["y"], comp["w"], comp["h"]
    painter.save()

    # 1. Exakte 12-px-Port-Anschlüsse wie in Amesims <CIR_PORT_GRAPHICS> ($AME/Icons/signal.svg)
    bx0, by0, bx1, by1 = x + 12.0, y + 12.0, x + w - 12.0, y + h - 12.0
    for (px, py), pt in zip(comp["pts"], comp["ptypes"]):
        pcol = QColor(AME_COLORS.get(pt, "#E60000"))
        d_left = abs(px - x)
        d_right = abs(px - (x + w))
        d_top = abs(py - y)
        d_bot = abs(py - (y + h))
        dmin = min(d_left, d_right, d_top, d_bot)

        pen = QPen(pcol, 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.setBrush(QBrush(pcol))
        s = 2.6
        if dmin == d_left:
            painter.drawLine(QPointF(px, py), QPointF(bx0, py))
            poly = QPolygonF([QPointF(bx0 - s * 1.4, py - s * 0.75), QPointF(bx0, py), QPointF(bx0 - s * 1.4, py + s * 0.75)])
        elif dmin == d_right:
            painter.drawLine(QPointF(bx1, py), QPointF(px, py))
            poly = QPolygonF([QPointF(px - s * 1.4, py - s * 0.75), QPointF(px, py), QPointF(px - s * 1.4, py + s * 0.75)])
        elif dmin == d_top:
            painter.drawLine(QPointF(px, py), QPointF(px, by0))
            poly = QPolygonF([QPointF(px - s * 0.75, by0 - s * 1.4), QPointF(px + s * 0.75, by0 - s * 1.4), QPointF(px, by0)])
        else:
            painter.drawLine(QPointF(px, by1), QPointF(px, py))
            poly = QPolygonF([QPointF(px - s * 0.75, py - s * 1.4), QPointF(px + s * 0.75, py - s * 1.4), QPointF(px, py)])
        painter.drawPolygon(poly)

    # 2. Eingebettetes Superkomponenten-SVG direkt aus dem .ame-Archiv rendern
    svg_str = sc_svg_map.get(comp["alias"])
    if svg_str:
        ren = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
        if ren.isValid():
            ren.render(painter, QRectF(x, y, w, h))
            painter.restore()
            return

    # Fallback (falls kein eingebettetes SVG vorhanden)
    painter.setPen(QPen(QColor("#2C3E50"), 1.5))
    painter.setBrush(QBrush(QColor("#F8FAFC")))
    painter.drawRect(QRectF(bx0, by0, w - 24, h - 24))
    painter.restore()


def extract_ame_sketch_data(ame_paths):
    """Extrahiert Komponenten, Transformationen, Linien, Texte und eingebettete SC-SVGs aus .ame-Modellen."""
    import ame_apy as a
    from sc_icons import read_embedded_sc_svgs
    results = {}
    a.AMEInitAPI()
    try:
        for ame_path in ame_paths:
            comps = []
            lines = []
            texts = []
            sc_svgs = read_embedded_sc_svgs(ame_path)
            a.AMEOpenAmeFile(ame_path)
            try:
                for cl in a.AMECreateCompLineIteration(a.ame_compline_comp):
                    alias = a.AMECopyAliasPath(cl)
                    is_sc = bool(a.AMEIsSC(cl))
                    info = a.AMEGetAliasInfos(cl)
                    icon_name = info[1]
                    category = info[5]
                    (x, y), (w, h), pts = a.AMEGetComponentGeometry(cl)
                    rot, is_flipped = a.AMEGetComponentIconTransformation(cl)
                    nports = a.AMEGetNumberOfPorts(cl)
                    ptypes = [a.AMEGetPortType(cl, p) for p in range(nports)]
                    pnames = [a.AMEGetPortName(cl, p) if is_sc else "" for p in range(nports)]
                    comps.append({
                        "alias": alias, "is_sc": is_sc, "icon": icon_name, "cat": category,
                        "x": x, "y": y, "w": w, "h": h, "rot": rot, "flip": is_flipped,
                        "pts": pts, "ptypes": ptypes, "pnames": pnames,
                    })

                for cl in a.AMECreateCompLineIteration(a.ame_compline_line):
                    alias = a.AMECopyAliasPath(cl)
                    geom = a.AMEGetLineGeometry(cl)
                    nports = a.AMEGetNumberOfPorts(cl)
                    ltype = "signal"
                    for p in range(nports):
                        pt = a.AMEGetPortType(cl, p)
                        if pt == "hflow":
                            ltype = "hflow"
                            break
                        elif pt == "thermal":
                            ltype = "thermal"
                            break
                    lines.append({"alias": alias, "geom": geom, "ltype": ltype})

                for ti in a.AMETextCreateIteration():
                    txt = a.AMETextGetPlainText(ti)
                    pos = a.AMETextGetPosition(ti)
                    col = a.AMETextGetColor(ti)
                    font_info = a.AMETextGetFont(ti)
                    texts.append({"text": txt, "pos": pos, "color": col, "font": font_info})
            finally:
                a.AMECloseCircuit(False)
            results[ame_path] = (comps, lines, texts, sc_svgs)
    finally:
        a.AMECloseAPI()
    return results


def render_exact_ame_sketch(data_or_path, png_path, caption_title):
    """Rendert das reale .ame-Schaltbild nativ mit den originalen Simcenter-Amesim-SVG-Symbolen,
    den eingebetteten Superkomponenten-SVGs und Qt6 (PySide6) bei 300 dpi."""
    if isinstance(data_or_path, str):
        comps, lines, texts, sc_svgs = extract_ame_sketch_data([data_or_path])[data_or_path]
    else:
        comps, lines, texts, sc_svgs = data_or_path

    _ensure_qt_app()
    from PySide6.QtCore import Qt, QRectF, QPointF
    from PySide6.QtGui import QImage, QPainter, QPen, QBrush, QColor, QFont, QPainterPath

    # Zeichenbereich aus Komponenten & Texten bestimmen
    xs = [c["x"] for c in comps] + [c["x"] + c["w"] for c in comps]
    ys = [c["y"] for c in comps] + [c["y"] + c["h"] for c in comps]
    for ti in texts:
        tx, ty = ti["pos"]
        xs.append(tx)
        ys.append(ty)
        # Rechte Kante für Signal-Beschriftungen abschätzen
        max_len = max((len(line) for line in ti["text"].splitlines()), default=0)
        fsize = ti["font"][2] if ti["font"] else 9
        xs.append(tx + max_len * fsize * 0.62)
        ys.append(ty + max(1, len(ti["text"].splitlines())) * fsize * 1.45)

    xmin = min(xs) - 35
    xmax = max(xs) + 35
    ymin = min(ys) - 25
    ymax = max(ys) + 45

    scale = 2.4  # ~4800 x 3000 px bei 300 dpi -> gestochen scharfer Vektor-Export
    img_w = int(np.ceil((xmax - xmin) * scale))
    img_h = int(np.ceil((ymax - ymin) * scale))

    img = QImage(img_w, img_h, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    dpm = int(round(300 / 0.0254))
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.scale(scale, scale)
    painter.translate(-xmin, -ymin)

    # 1. Dezentes Simcenter-Amesim-Sketch-Punktraster
    grid_pen = QPen(QColor("#E5E8EC"), 0.8)
    painter.setPen(grid_pen)
    gx0 = int(xmin // 40) * 40
    gy0 = int(ymin // 40) * 40
    pts_grid = []
    for gx in range(gx0, int(xmax) + 40, 40):
        for gy in range(gy0, int(ymax) + 40, 40):
            pts_grid.append(QPointF(gx, gy))
    painter.drawPoints(pts_grid)

    # 2. Leitungen exakt im Simcenter-Amesim-Stil zeichnen
    line_styles = {
        "signal":  (AME_COLORS["signal"],  1.05, Qt.PenStyle.DashDotLine),
        "thermal": (AME_COLORS["thermal"], 1.65, Qt.PenStyle.SolidLine),
        "hflow":   (AME_COLORS["hflow"],   2.10, Qt.PenStyle.SolidLine),
    }
    for lorder in ("signal", "thermal", "hflow"):
        col_hex, lw, pstyle = line_styles[lorder]
        pen = QPen(QColor(col_hex), lw, pstyle, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin)
        if pstyle == Qt.PenStyle.DashDotLine:
            pen.setDashPattern([5.5, 2.5, 1.5, 2.5])
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for ln in lines:
            if ln["ltype"] != lorder or len(ln["geom"]) < 2:
                continue
            path = QPainterPath(QPointF(ln["geom"][0][0], ln["geom"][0][1]))
            for px, py in ln["geom"][1:]:
                path.lineTo(QPointF(px, py))
            painter.drawPath(path)

    # 3. Komponenten mit den originalen Simcenter-Amesim-SVG-Symbolen & eingebetteten SC-Icons rendern
    for comp in comps:
        if comp["is_sc"]:
            _draw_supercomponent(painter, comp, sc_svgs)
            continue
        renderer = _get_svg_renderer(comp["icon"], comp["cat"])
        x, y, w, h = comp["x"], comp["y"], comp["w"], comp["h"]
        if renderer is not None:
            dsz = renderer.defaultSize()
            w0, h0 = float(dsz.width()), float(dsz.height())
            painter.save()
            painter.translate(x + w / 2.0, y + h / 2.0)
            if comp["flip"]:
                painter.scale(-1.0, 1.0)
            if comp["rot"]:
                painter.rotate(comp["rot"] * 90.0)
            renderer.render(painter, QRectF(-w0 / 2.0, -h0 / 2.0, w0, h0))
            painter.restore()
        else:
            painter.save()
            painter.setPen(QPen(QColor("#2C3E50"), 1.2))
            painter.setBrush(QBrush(QColor("#F4F6F9")))
            painter.drawRect(QRectF(x, y, w, h))
            painter.restore()

    # 4. Exakte Textannotationen aus dem .ame-Modell rendern
    for ti in texts:
        tx, ty = ti["pos"]
        txt = ti["text"]
        family, weight, pt_size, italic, underline, _ = ti["font"]
        qfont = QFont(family or "Arial")
        # Exakte Pixelgröße im Amesim-Sketch-Koordinatensystem (unabhängig von Qt-Offscreen-DPI)
        qfont.setPixelSize(max(9, int(round(float(pt_size) * 1.25))))
        qfont.setWeight(QFont.Weight.Bold if weight >= 65 else QFont.Weight.Normal)
        qfont.setItalic(bool(italic))
        qfont.setUnderline(bool(underline))
        painter.setFont(qfont)

        fm = painter.fontMetrics()
        t_lines = txt.splitlines()
        line_h = fm.height() + 2

        if "Bedienung:" in txt:
            bw = max(fm.horizontalAdvance(lt) for lt in t_lines) + 16
            bh = len(t_lines) * line_h + 12
            painter.save()
            painter.setPen(QPen(QColor("#BDC3C7"), 0.9))
            painter.setBrush(QBrush(QColor("#FAFBFC")))
            painter.drawRoundedRect(QRectF(tx - 6, ty - 4, bw, bh), 4.0, 4.0)
            painter.restore()
        elif weight >= 65 and pt_size <= 12:
            # Dezente weiße Lesbarkeits-Unterlegung hinter Abschnittstiteln (falls Leitungen kreuzen)
            bw = max(fm.horizontalAdvance(lt) for lt in t_lines) + 8
            bh = len(t_lines) * line_h + 2
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 225)))
            painter.drawRoundedRect(QRectF(tx - 4, ty - 1, bw, bh), 2.0, 2.0)
            painter.restore()
        elif pt_size <= 8 and "\n" not in txt:
            # Feine weiße Unterlegung hinter Signal-Monitor-Labels
            bw = fm.horizontalAdvance(txt) + 6
            bh = line_h
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 215)))
            painter.drawRect(QRectF(tx - 3, ty, bw, bh))
            painter.restore()

        painter.setPen(QPen(QColor(ti["color"] or "#1C2833")))
        for idx_l, lt in enumerate(t_lines):
            baseline_y = ty + fm.ascent() + idx_l * line_h
            painter.drawText(QPointF(tx, baseline_y), lt)

    # 5. Dezente Amesim-Domänen-Legende unten rechts
    leg_items = [
        (AME_COLORS["hflow"],   Qt.PenStyle.SolidLine,   2.1, "Thermohydraulik (libthh: Reinstwasser TFFD3, WÜ, Sensoren)"),
        (AME_COLORS["thermal"], Qt.PenStyle.SolidLine,   1.7, "Thermik (libth: Kapazitäten THC100, Wärmeströme, T-Sensoren)"),
        (AME_COLORS["signal"],  Qt.PenStyle.DashDotLine, 1.2, "Signal & Regelung (libsig: Konstanten, Splitter, Signal-Monitore)"),
        ("#2C3E50",             None,                    1.5, "Superkomponenten (SC_*: gekapselte Sorptionsphysik, Steuerung, KPIs)"),
    ]
    lf = QFont("Arial")
    lf.setPixelSize(11)
    painter.setFont(lf)
    lfm = painter.fontMetrics()
    lw_box = max(lfm.horizontalAdvance(d) for _, _, _, d in leg_items) + 46
    lh_box = len(leg_items) * 16 + 14
    lx0 = xmax - lw_box - 12
    ly0 = ymax - lh_box - 10
    painter.save()
    painter.setPen(QPen(QColor("#BDC3C7"), 0.9))
    painter.setBrush(QBrush(QColor(255, 255, 255, 242)))
    painter.drawRoundedRect(QRectF(lx0, ly0, lw_box, lh_box), 4.0, 4.0)
    for i, (col_h, pstyle, pen_w, desc) in enumerate(leg_items):
        yy = ly0 + 14 + i * 16
        if pstyle is not None:
            lpen = QPen(QColor(col_h), pen_w, pstyle)
            if pstyle == Qt.PenStyle.DashDotLine:
                lpen.setDashPattern([4.5, 2.0, 1.2, 2.0])
            painter.setPen(lpen)
            painter.drawLine(QPointF(lx0 + 10, yy), QPointF(lx0 + 30, yy))
        else:
            painter.setPen(QPen(QColor(col_h), 1.3))
            painter.setBrush(QBrush(QColor("#F7F9FC")))
            painter.drawRoundedRect(QRectF(lx0 + 11, yy - 5, 18, 10), 2.0, 2.0)
        painter.setPen(QPen(QColor("#2C3E50")))
        painter.drawText(QPointF(lx0 + 38, yy + lfm.ascent() * 0.35), desc)
    painter.restore()

    painter.end()
    img.save(png_path, "PNG")
    print(f"Natives Amesim-Schaltbild gerendert: {png_path} ({img_w}x{img_h} px, {len(comps)} Komp., {len(lines)} Linien)")


# ---------------------------------------------------------------------------
# Saubere Funktions- & Signalfluss-Architekturdiagramme für das Word-Dokument
# ---------------------------------------------------------------------------
def _box(ax, x, y, w, h, title, body="", fc="#FFFFFF", ec="#2C3E50", title_col="#1B4F72", fs_t=8.5, fs_b=7.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18",
                                fc=fc, ec=ec, lw=1.4, zorder=3))
    if body:
        ax.text(x + w / 2, y + h - 0.30, title, ha="center", va="top",
                fontsize=fs_t, fontweight="bold", color=title_col, zorder=4)
        ax.text(x + w / 2, y + (h - 0.45) / 2, body, ha="center", va="center",
                fontsize=fs_b, color="#2C3E50", zorder=4, linespacing=1.28)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=fs_t, fontweight="bold", color=title_col, zorder=4)


def _arrow(ax, x1, y1, x2, y2, color="#2C3E50", lw=1.4, label="", lx=None, ly=None, ls="-", rad=0.0):
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          arrowstyle="-|>,head_length=6,head_width=3.5",
                          color=color, lw=lw, ls=ls,
                          connectionstyle=f"arc3,rad={rad}", zorder=5)
    ax.add_patch(arr)
    if label:
        tx = lx if lx is not None else 0.5 * (x1 + x2)
        ty = ly if ly is not None else 0.5 * (y1 + y2) + 0.16
        ax.text(tx, ty, label, ha="center", va="center", fontsize=6.6, color=color,
                bbox=dict(boxstyle="round,pad=0.12", fc="#FFFFFF", ec="none", alpha=0.88), zorder=6)


def render_adsorption_architecture(png_path):
    plt.rcParams.update({"font.family": "Arial"})
    fig, ax = plt.subplots(figsize=(12.0, 6.8), dpi=300)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    ax.text(8.0, 8.85, "Modellarchitektur: Adsorptionskältemaschine (Silicagel / H$_2$O) in Simcenter Amesim",
            ha="center", va="center", fontsize=12, fontweight="bold", color="#1B4F72")

    # 1. Steuerung links
    _box(ax, 0.3, 3.2, 3.0, 2.9, "SC_Zyklussteuerung",
         "CLOC + MOD00 (2·t_1/2, t_1/2)\n"
         "SIGCOMP0 (Umschaltung H1/H2)\n"
         "Option WRG: t_HR > 0\n"
         "LAG1 (Ventilzeit tau_valve)\n"
         "→ T_w1,in, m_w1, T_w2,in, m_w2",
         fc="#F4ECF7", ec="#6C3483", title_col="#4A235A")

    # 2. Verflüssiger oben Mitte
    _box(ax, 5.2, 6.7, 5.4, 1.75, "VERFLÜSSIGER (Hochdruck p_c ≈ 47 mbar)",
         "libthh: Kühlwasser 27 °C → TFPHE00 → TFTS10 → TFPTS\n"
         "libth: THC100 (C_cond) + THPOT0 (Q_c) + THTS0 (T_c)\n"
         "SC_Verfluessiger_Physik: p_c = p_s(T_c), Q_cond = H_des − m_des·h'(T_c)",
         fc="#FDEDEC", ec="#B03A2E", title_col="#922B21")

    # 3. Adsorber 1 (Mitte links)
    _box(ax, 4.1, 3.3, 3.5, 2.65, "ADSORBER 1 (Silicagel / H2O)",
         "libthh: TFMPT0 → TFPHE00 → TFTS10\n"
         "libth: THC100 (m_ads·c_ads + m_hx·c_hx)\n"
         "SC_Sorption_Ads1:\n"
         "• Isotherme X* = 0,45·φ^0,9\n"
         "• LDF-Kinetik dX1/dt (INT0)\n"
         "• Dampfklappen p_bed vs. p_0, p_c",
         fc="#FEF5E7", ec="#B9770E", title_col="#935116")

    # 4. Adsorber 2 (Mitte rechts)
    _box(ax, 8.2, 3.3, 3.5, 2.65, "ADSORBER 2 (Silicagel / H2O)",
         "Identisch zu Adsorber 1 (180° versetzt)\n"
         "Start: T_2 = 80 °C, X_2 = 0,055 kg/kg\n"
         "SC_Sorption_Ads2:\n"
         "• Desorption ↔ Adsorption im Gegentakt\n"
         "• Q_sorp,2 via THHC0 an THC100\n"
         "• Kammerdruck p_Ads2 (Isostere)",
         fc="#FEF5E7", ec="#B9770E", title_col="#935116")

    # 5. Verdampfer unten Mitte
    _box(ax, 5.2, 0.65, 5.4, 1.75, "VERDAMPFER (Tiefvakuum p_0 ≈ 8,8 mbar)",
         "libthh: Kaltwasser 12 °C → TFPHE00 → TFTS10 (7–10 °C)\n"
         "libth: THC100 (C_evap) + THPOT0 (Q_0) + THTS0 (T_0)\n"
         "SC_Verdampfer_Physik: p_0 = p_s(T_0), Q_evap = −m_ads·[h''(T_0) − h'(T_c)]",
         fc="#EBF5FB", ec="#1F618D", title_col="#154360")

    # 6. KPI Auswertung rechts
    _box(ax, 12.5, 2.5, 3.2, 4.1, "SC_Kennzahlen_KPI",
         "Eingänge:\nQ_w1, Q_w2, Q_0, Q_c, mode\n\n"
         "Gleitendes Zyklusmittel\n(SIGMOVAVG0, 2·t_1/2):\n"
         "• Q_0, Q_H, Q_A, Q_c [kW]\n"
         "• COP ζ = Q_0 / Q_H\n"
         "• SCP = Q_0 / (2·m_ads)\n"
         "• Energiebilanz-Kontrolle",
         fc="#E8F8F5", ec="#1E8449", title_col="#145A32")

    # Pfeile (sauber ohne Box-Überkreuzungen!)
    _arrow(ax, 3.3, 4.85, 4.1, 4.85, "#C0392B", label="HW/KW\nAds 1", lx=3.7, ly=5.28)
    # HW/KW Ads 2 sauber unter Adsorber 1 herumführen
    ax.plot([3.3, 3.65, 3.65, 7.9, 7.9], [4.0, 4.0, 2.88, 2.88, 4.0], color="#1F618D", lw=1.4, ls="--", zorder=4)
    _arrow(ax, 7.9, 4.0, 8.2, 4.0, "#1F618D", ls="--")
    ax.text(3.68, 3.38, "HW/KW\nAds 2", fontsize=6.4, color="#1F618D", ha="center",
            bbox=dict(boxstyle="round,pad=0.1", fc="#FFFFFF", ec="none"))
    _arrow(ax, 5.4, 5.95, 6.4, 6.7, "#C0392B", label="m_des,1 / H_des,1", lx=5.35, ly=6.35)
    _arrow(ax, 9.9, 5.95, 9.2, 6.7, "#C0392B", label="m_des,2 / H_des,2", lx=10.35, ly=6.35)
    _arrow(ax, 7.6, 6.7, 6.6, 5.95, "#7F8C8D", ls=":", label="p_c", lx=7.35, ly=6.35)
    _arrow(ax, 6.4, 2.4, 5.4, 3.3, "#1F618D", label="m_ads,1 / p_0", lx=5.35, ly=2.85)
    _arrow(ax, 9.2, 2.4, 9.9, 3.3, "#1F618D", label="m_ads,2 / p_0", lx=10.35, ly=2.85)
    _arrow(ax, 10.6, 7.4, 12.5, 5.9, "#1E8449", ls="--", label="Q_c", lx=11.75, ly=6.85)
    _arrow(ax, 11.7, 4.6, 12.5, 4.6, "#1E8449", ls="--", label="Q_w1, Q_w2", lx=12.1, ly=4.95)
    _arrow(ax, 10.6, 1.5, 12.5, 3.2, "#1E8449", ls="--", label="Q_0", lx=11.75, ly=2.15)

    plt.tight_layout(pad=0.2)
    plt.savefig(png_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"Architekturdiagramm gespeichert: {png_path}")


def render_libr_architecture(png_path):
    plt.rcParams.update({"font.family": "Arial"})
    fig, ax = plt.subplots(figsize=(12.0, 6.8), dpi=300)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    ax.text(8.0, 8.85, "Modellarchitektur: H$_2$O/LiBr-Absorptionskältemaschine (~100 kW) in Simcenter Amesim",
            ha="center", va="center", fontsize=12, fontweight="bold", color="#1B4F72")

    # 1. Austreiber (oben links)
    _box(ax, 0.4, 6.2, 4.7, 2.05, "AUSTREIBER / GENERATOR (p_c ≈ 71 mbar)",
         "libthh: Heißwasser 95 °C (4,5 kg/s) → TFPHE00 → 88,4 °C\n"
         "libth: THC100 (C_gen) + THPOT0 (Q_H) + THTS0 (T_4 ≈ 85 °C)\n"
         "Wärmelast: Q_gen = −(m_D·h_7 + m_a·h_4 − m_r·h_3)",
         fc="#FDEDEC", ec="#B03A2E", title_col="#922B21")

    # 2. Verflüssiger (oben rechts)
    _box(ax, 7.1, 6.2, 4.8, 2.05, "VERFLÜSSIGER / KONDENSATOR (p_c ≈ 71 mbar)",
         "libthh: Kühlwasser in Reihe (32,7 → 37,0 °C) → TFPTS\n"
         "libth: THC100 (C_cond) + THPOT0 (Q_c) + THTS0 (T_c ≈ 39 °C)\n"
         "Wärmelast: Q_cond = +m_D·(h_7 − h_8)",
         fc="#FEF5E7", ec="#B9770E", title_col="#935116")

    # 3. Absorber (unten links)
    _box(ax, 0.4, 0.75, 4.7, 2.05, "ABSORBER (Niederdruck p_0 ≈ 8,6 mbar)",
         "libthh: Kühlwasser 27,5 °C (5,5 kg/s) → TFPHE00 → 32,7 °C\n"
         "libth: THC100 (C_abs) + THPOT0 (Q_A) + THTS0 (T_1 ≈ 36 °C)\n"
         "Wärmelast: Q_abs = +(m_D·h_10 + m_a·h_5 − m_r·h_1)",
         fc="#EBF5FB", ec="#1F618D", title_col="#154360")

    # 4. Verdampfer (unten rechts)
    _box(ax, 7.1, 0.75, 4.8, 2.05, "VERDAMPFER (Tiefvakuum p_0 ≈ 8,6 mbar)",
         "libthh: Kaltwasser 12 °C (4,8 kg/s) → TFPHE00 → 7,4 °C\n"
         "libth: THC100 (C_evap) + THPOT0 (Q_0) + THTS0 (T_0 ≈ 4,8 °C)\n"
         "Kältelast: Q_evap = −m_D·(h_10 − h_8)",
         fc="#E8F8F5", ec="#117864", title_col="#0E6251")

    # 5. Mitte links: SC_LiBr_Gleichgewicht
    _box(ax, 0.9, 3.45, 4.2, 2.05, "SC_LiBr_Gleichgewicht",
         "Exakte ASHRAE-Dühring-Polynome\n"
         "T_sol(ξ, T_ref) = A(ξ)·T_ref + B(ξ)\n"
         "2× INT0 (Relaxation τ_sol = 20 s):\n"
         "→ ξ_r (55,8 %), ξ_a (60,3 %)\n"
         "→ p_0(T_0), p_c(T_c) [mbar]",
         fc="#F4ECF7", ec="#6C3483", title_col="#4A235A")

    # 6. Mitte rechts: SC_LiBr_Prozess_LWU (etwas schmaler für freie Kondensatleitung bei x=11.45)
    _box(ax, 6.2, 3.45, 4.85, 2.05, "SC_LiBr_Prozess_LWU",
         "Salzbilanz: m_D = m_r·(ξ_a−ξ_r)/ξ_a, f = ξ_a/Δξ\n"
         "LWÜ (eps_LWU = 0,70): T_5 = T_4 − ε·(T_4 − T_1)\n"
         "Exakte ASHRAE-Enthalpien h(ξ, T) [kJ/kg]\n"
         "Kristallisationsabstand ΔT_Krist = T_5 − T_krist(ξ_a)\n"
         "→ 4 Prozesswärmeströme (ΣQ_proc ≡ 0 W!)",
         fc="#F4ECF7", ec="#6C3483", title_col="#4A235A")

    # 7. Rechts: SC_LiBr_Kennzahlen
    _box(ax, 12.6, 2.2, 3.1, 4.6, "SC_LiBr_Kennzahlen",
         "Eingänge (THPOT0):\nQ_0, Q_H, Q_A, Q_c\n\n"
         "Ausgänge (Monitore):\n"
         "• Q_0 = 92,4 kW\n"
         "• Q_H = 125,6 kW\n"
         "• Q_A + Q_c = 218,0 kW\n"
         "• COP ζ = 0,735\n"
         "• Heizzahl 1+ζ = 1,735\n"
         "• ΔQ_Bilanz = 0,000 kW",
         fc="#E8F8F5", ec="#1E8449", title_col="#145A32")

    # Pfeile (überlappungsfrei!)
    _arrow(ax, 5.1, 7.35, 7.1, 7.35, "#C0392B", lw=1.7, label="Wasserdampf (7)\nm_D ≈ 39,4 g/s", lx=6.1, ly=7.78)
    _arrow(ax, 11.45, 6.2, 11.45, 2.8, "#1F618D", lw=1.6, label="Kondensat\n(8→9)\nDrossel", lx=11.98, ly=4.5)
    _arrow(ax, 7.1, 1.75, 5.1, 1.75, "#1F618D", lw=1.7, label="Kaltdampf (10)\np_0 ≈ 8,6 mbar", lx=6.1, ly=1.3)
    # Kühlwasser-Reihenschaltung sauber durch den Mittelkanal bei x=5.65!
    ax.plot([4.6, 5.65, 5.65, 7.6], [2.8, 2.8, 5.85, 5.85], color="#2980B9", lw=1.9, ls="--", zorder=4)
    _arrow(ax, 7.6, 5.85, 7.6, 6.2, "#2980B9", lw=1.9, ls="--")
    ax.text(5.65, 5.95, "Kühlwasser-Reihe (libthh, 32,7 °C)", fontsize=6.5, color="#2980B9", ha="center",
            bbox=dict(boxstyle="round,pad=0.12", fc="#FFFFFF", ec="none"), zorder=6)
    _arrow(ax, 5.1, 4.45, 6.2, 4.45, "#6C3483", label="ξ_r, ξ_a", lx=5.65, ly=4.75)
    _arrow(ax, 11.9, 7.0, 12.6, 5.6, "#1E8449", ls="--", label="Q_c", lx=12.25, ly=6.55)
    _arrow(ax, 11.9, 1.8, 12.6, 3.2, "#1E8449", ls="--", label="Q_0", lx=12.25, ly=2.25)

    plt.tight_layout(pad=0.2)
    plt.savefig(png_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"Architekturdiagramm gespeichert: {png_path}")


if __name__ == "__main__":
    p_ads = os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel.ame")
    p_abs = os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr.ame")
    extracted = extract_ame_sketch_data([p_ads, p_abs])
    render_exact_ame_sketch(
        extracted[p_ads],
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Sketch.png"),
        "Adsorptionskältemaschine (Silicagel / H2O)"
    )
    render_exact_ame_sketch(
        extracted[p_abs],
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Sketch.png"),
        "Absorptionskältemaschine (H2O / LiBr)"
    )
    render_adsorption_architecture(os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Architektur.png"))
    render_libr_architecture(os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Architektur.png"))
