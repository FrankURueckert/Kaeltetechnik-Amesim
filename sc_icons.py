# -*- coding: utf-8 -*-
"""
Generiert maßgeschneiderte, vektorbasierte Superkomponenten-Icons im
Simcenter-Amesim-2404-Stil (SVG 1.1 / Qt6-kompatibel) und bettet sie direkt
als <ICON_MAP_DATA> (svgz/base64) in die .ame-Modelle ein.

Damit erscheinen die maßgeschneiderten Symbole sowohl direkt auf dem
Schaltbild in Simcenter Amesim 2404 als auch in den 300-dpi-Exports
(render_amesim_sketches.py) und in der Word-Dokumentation.

Ausführung (standalone):
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\sys\\python\\win64\\python.exe" sc_icons.py
"""

import os
import re
import io
import gzip
import base64
import tarfile
import shutil

WORK_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(WORK_DIR, "sc_icons")


def _wrap_sc_svg(w, h, header_title, subtitle, accent_col, body_tint, inner_svg, header_h=16):
    """Erzeugt ein vollständiges Simcenter-Amesim-Superkomponenten-SVG mit exaktem 12-px-Portrand,
    abgeschrägter Amesim-Ecke (Dog-Ear), farbigem Kopfbalken und technischer Vektorgrafik."""
    bw = w - 24
    bh = h - 24
    ch = 6.0  # Charakteristische abgeschrägte Amesim-Superkomponenten-Ecke oben links

    # Äußere Kontur des Körpers (im lokalen System 0..bw, 0..bh, verschoben um +12, +12)
    outer_pts = f"{ch:.1f},0.5 {bw-0.5:.1f},0.5 {bw-0.5:.1f},{bh-0.5:.1f} 0.5,{bh-0.5:.1f} 0.5,{ch:.1f}"
    # Kopfbalken-Polygon folgt exakt der abgeschrägten Ecke
    hdr_pts = f"{ch:.1f},0.8 {bw-0.8:.1f},0.8 {bw-0.8:.1f},{header_h:.1f} 0.8,{header_h:.1f} 0.8,{ch:.1f}"
    # Dog-Ear-Falte
    fold_pts = f"0.5,{ch:.1f} {ch:.1f},{ch:.1f} {ch:.1f},0.5"

    sub_xml = ""
    if subtitle:
        sub_y = bh - 3.2
        sub_xml = (
            f'  <rect x="2.0" y="{bh - 10.5:.1f}" width="{bw - 4.0:.1f}" height="9.2" '
            f'fill="#F8FAFC" fill-opacity="0.92" stroke="none"/>\n'
            f'  <line x1="2.0" y1="{bh - 10.5:.1f}" x2="{bw - 2.0:.1f}" y2="{bh - 10.5:.1f}" '
            f'stroke="#D5DBDB" stroke-width="0.6"/>\n'
            f'  <text x="{bw / 2.0:.1f}" y="{sub_y:.1f}" text-anchor="middle" '
            f'font-family="Arial" font-size="6.4px" font-weight="bold" fill="#34495E">{subtitle}</text>\n'
        )

    svg = f'''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     version="1.1" width="{w}px" height="{h}px" viewBox="0 0 {w} {h}">
<g transform="translate(12,12)">
  <polygon points="{outer_pts}" fill="{body_tint}" stroke="#2C3E50" stroke-width="1.35" stroke-linejoin="miter"/>
  <polygon points="{hdr_pts}" fill="{accent_col}" stroke="none"/>
  <polyline points="{fold_pts}" fill="#FFFFFF" fill-opacity="0.88" stroke="#2C3E50" stroke-width="0.9" stroke-linejoin="miter"/>
  <line x1="0.8" y1="{header_h:.1f}" x2="{bw - 0.8:.1f}" y2="{header_h:.1f}" stroke="#2C3E50" stroke-width="0.8"/>
  <text x="{(bw + 4.0) / 2.0:.1f}" y="{header_h - 4.2:.1f}" text-anchor="middle"
        font-family="Arial" font-size="8.0px" font-weight="bold" fill="#FFFFFF">{header_title}</text>
{inner_svg}
{sub_xml}  <polygon points="{outer_pts}" fill="none" stroke="#2C3E50" stroke-width="1.35" stroke-linejoin="miter"/>
</g>
</svg>
'''
    return svg


# ---------------------------------------------------------------------------
# 1. SC_Zyklussteuerung (136 x 74 -> Körper 112 x 50): 4-Wege-Ventil + Taktpuls
# ---------------------------------------------------------------------------
def icon_zyklussteuerung(w=136, h=74):
    bh = h - 24  # 50
    hh = 14
    cy = hh + (bh - hh) / 2.0  # 32
    inner = f'''  <!-- 4-Wege-Umschaltventil (links) -->
  <g transform="translate(27,{cy:.1f})">
    <circle cx="0" cy="0" r="12.5" fill="#FFFFFF" stroke="#2C3E50" stroke-width="1.2"/>
    <!-- 4 Anschlüsse (links/rechts/oben/unten) -->
    <line x1="-16.5" y1="0" x2="-12.5" y2="0" stroke="#C0392B" stroke-width="1.6"/>
    <line x1="12.5" y1="0" x2="16.5" y2="0" stroke="#1F618D" stroke-width="1.6"/>
    <line x1="0" y1="-15.5" x2="0" y2="-12.5" stroke="#E67E22" stroke-width="1.6"/>
    <line x1="0" y1="12.5" x2="0" y2="15.5" stroke="#2980B9" stroke-width="1.6"/>
    <!-- Gekreuzte Umschalt-Pfade im Ventilkörper -->
    <path d="M -9,0 Q -2,-2 0,-9" fill="none" stroke="#C0392B" stroke-width="1.5" stroke-linecap="round"/>
    <polygon points="0,-10.5 -2.4,-6.8 2.4,-6.8" fill="#C0392B"/>
    <path d="M 9,0 Q 2,2 0,9" fill="none" stroke="#1F618D" stroke-width="1.5" stroke-linecap="round"/>
    <polygon points="0,10.5 -2.4,6.8 2.4,6.8" fill="#1F618D"/>
    <!-- Gestrichelte Alternativ-Stellung (WRG/Gegentakt) -->
    <line x1="-7" y1="-7" x2="7" y2="7" stroke="#6C3483" stroke-width="0.9" stroke-dasharray="2,1.5"/>
    <circle cx="0" cy="0" r="2.1" fill="#6C3483"/>
  </g>
  <!-- Taktpuls / Halbzyklus & WRG (rechts) -->
  <g transform="translate(54,{hh + 4:.1f})">
    <rect x="0" y="0" width="52" height="27" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <!-- WRG-Phase gelb hervorgehoben -->
    <rect x="19" y="2" width="6" height="23" fill="#FDEBD0" stroke="none"/>
    <rect x="41" y="2" width="6" height="23" fill="#FDEBD0" stroke="none"/>
    <!-- Rechteck-Umschaltsignal -->
    <polyline points="3,18 3,5.5 19,5.5 19,12 25,12 25,18 41,18 41,12 47,12 47,5.5 50,5.5"
              fill="none" stroke="#6C3483" stroke-width="1.4" stroke-linejoin="miter"/>
    <!-- Achsen & Beschriftung -->
    <line x1="3" y1="20.0" x2="50" y2="20.0" stroke="#95A5A6" stroke-width="0.6"/>
    <text x="11" y="12.0" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#C0392B">H</text>
    <text x="33" y="12.0" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#1F618D">K</text>
    <text x="26" y="25.6" text-anchor="middle" font-family="Arial" font-size="5.4px" font-weight="bold" fill="#5D6D7E">t½ · WRG</text>
  </g>'''
    return _wrap_sc_svg(w, h, "Zyklussteuerung", "", "#6C3483", "#FFFFFF", inner, header_h=hh)


# ---------------------------------------------------------------------------
# 2 & 3. SC_Sorption_Ads1 (136 x 94) & SC_Sorption_Ads2 (136 x 79)
# ---------------------------------------------------------------------------
def icon_sorption_adsorber(nr, w=136, h=94):
    bh = h - 24
    compact = bh < 62
    hh = 14 if compact else 15
    y0 = hh + 3
    av_h = bh - hh - (12 if not compact else 4)  # verfügbarer Bereich
    cy = y0 + av_h / 2.0

    # Granulat-Kügelchen im Silicagel-Bett (3 Reihen x 5 Spalten)
    beads = []
    rows = 2 if compact else 3
    dy = 6.5 if compact else 7.2
    top_b = cy - (rows - 1) * dy / 2.0
    for r in range(rows):
        for c in range(5):
            bx = 13.5 + c * 7.8 + (2.0 if r % 2 else 0.0)
            by = top_b + r * dy
            beads.append(
                f'    <circle cx="{bx:.1f}" cy="{by:.1f}" r="2.5" fill="#F5B041" stroke="#935116" stroke-width="0.7"/>'
            )
    beads_xml = "\n".join(beads)

    chamber_h = av_h - 10.0
    chamber_y = cy - chamber_h / 2.0
    iso_h = min(30.0, av_h - 4.0)
    iso_y = cy - iso_h / 2.0

    inner = f'''  <!-- Silicagel-Festbett-Adsorber (links) -->
  <g>
    <rect x="7" y="{chamber_y:.1f}" width="46" height="{chamber_h:.1f}" rx="4"
          fill="#FEF9E7" stroke="#935116" stroke-width="1.2"/>
    <!-- Rippenrohr-Linien im Bett -->
    <line x1="9" y1="{cy - 3.5:.1f}" x2="51" y2="{cy - 3.5:.1f}" stroke="#D68910" stroke-width="0.7" stroke-dasharray="3,2"/>
    <line x1="9" y1="{cy + 3.5:.1f}" x2="51" y2="{cy + 3.5:.1f}" stroke="#D68910" stroke-width="0.7" stroke-dasharray="3,2"/>
{beads_xml}
    <!-- Dampfklappen-Pfeile (oben Desorption rot, unten Adsorption blau) -->
    <line x1="22" y1="{chamber_y:.1f}" x2="22" y2="{chamber_y - 3.5:.1f}" stroke="#C0392B" stroke-width="1.3"/>
    <polygon points="22,{chamber_y - 5.2:.1f} 19.6,{chamber_y - 2.0:.1f} 24.4,{chamber_y - 2.0:.1f}" fill="#C0392B"/>
    <line x1="38" y1="{chamber_y + chamber_h + 4.2:.1f}" x2="38" y2="{chamber_y + chamber_h + 0.5:.1f}" stroke="#1F618D" stroke-width="1.3"/>
    <polygon points="38,{chamber_y + chamber_h - 0.8:.1f} 35.6,{chamber_y + chamber_h + 2.5:.1f} 40.4,{chamber_y + chamber_h + 2.5:.1f}" fill="#1F618D"/>
  </g>
  <!-- Sorptionsisotherme X(phi) + LDF (rechts) -->
  <g transform="translate(59,{iso_y:.1f})">
    <rect x="0" y="0" width="47" height="{iso_h:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <!-- Koordinatenachsen -->
    <line x1="7" y1="{iso_h - 5:.1f}" x2="43" y2="{iso_h - 5:.1f}" stroke="#5D6D7E" stroke-width="0.9"/>
    <line x1="7" y1="{iso_h - 5:.1f}" x2="7" y2="4" stroke="#5D6D7E" stroke-width="0.9"/>
    <!-- Modellisotherme X*(phi) -->
    <path d="M 7,{iso_h - 5:.1f} Q 22,{iso_h * 0.42:.1f} 41,6" fill="none" stroke="#AF601A" stroke-width="1.5"/>
    <!-- Beladungshub Delta X -->
    <circle cx="17" cy="{iso_h * 0.62:.1f}" r="2.0" fill="#C0392B"/>
    <circle cx="33" cy="{iso_h * 0.30:.1f}" r="2.0" fill="#1F618D"/>
    <line x1="17" y1="{iso_h * 0.62:.1f}" x2="33" y2="{iso_h * 0.30:.1f}" stroke="#2C3E50" stroke-width="0.8" stroke-dasharray="1.5,1"/>
    <text x="14" y="10.5" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#935116">X(φ)</text>
  </g>'''
    sub = "" if compact else "Silicagel / H2O · LDF"
    return _wrap_sc_svg(w, h, f"Sorption Ads {nr}", sub, "#AF601A", "#FFFFFF", inner, header_h=hh)


# ---------------------------------------------------------------------------
# 4. SC_Verfluessiger_Physik (136 x 139 -> Körper 112 x 115): Kondensator + p_c(T_c)
# ---------------------------------------------------------------------------
def icon_verfluessiger(w=136, h=139):
    inner = '''  <!-- Kondensatorkammer mit Dampf, Kühlschlange & Kondensat (oben) -->
  <g transform="translate(10,20)">
    <rect x="0" y="5" width="92" height="44" rx="5" fill="#FDEDEC" fill-opacity="0.55" stroke="#922B21" stroke-width="1.25"/>
    <!-- Dampfeintritt oben (welliger roter Pfeil) -->
    <path d="M 24,-1 Q 27,2 24,5 Q 21,8 24,11" fill="none" stroke="#C0392B" stroke-width="1.4"/>
    <polygon points="24,13.5 21.5,9.8 26.5,9.8" fill="#C0392B"/>
    <path d="M 68,-1 Q 71,2 68,5 Q 65,8 68,11" fill="none" stroke="#C0392B" stroke-width="1.4"/>
    <polygon points="68,13.5 65.5,9.8 70.5,9.8" fill="#C0392B"/>
    <!-- Rohrschlange (Kühlwasser orange wie libthh) -->
    <polyline points="4,22 22,22 28,16 36,28 44,16 52,28 60,16 68,28 74,22 88,22"
              fill="none" stroke="#F08300" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/>
    <!-- Kondensattropfen -->
    <path d="M 32,31 C 32,31 29.5,35 32,36.5 C 34.5,35 32,31 32,31 Z" fill="#2980B9"/>
    <path d="M 48,32 C 48,32 45.5,36 48,37.5 C 50.5,36 48,32 48,32 Z" fill="#2980B9"/>
    <path d="M 64,31 C 64,31 61.5,35 64,36.5 C 66.5,35 64,31 64,31 Z" fill="#2980B9"/>
    <!-- Kondensatsumpf unten -->
    <rect x="1.5" y="40.5" width="89" height="7.5" rx="2" fill="#AED6F1" fill-opacity="0.85" stroke="none"/>
    <line x1="2" y1="40.5" x2="90" y2="40.5" stroke="#2980B9" stroke-width="1.0"/>
  </g>
  <!-- Dampfdruckkurve p_c(T_c) (unten) -->
  <g transform="translate(10,73)">
    <rect x="0" y="0" width="92" height="28" rx="2.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.9"/>
    <line x1="10" y1="23" x2="86" y2="23" stroke="#5D6D7E" stroke-width="0.9"/>
    <line x1="10" y1="23" x2="10" y2="4" stroke="#5D6D7E" stroke-width="0.9"/>
    <path d="M 12,21 Q 44,19 82,6" fill="none" stroke="#922B21" stroke-width="1.6"/>
    <circle cx="58" cy="13.2" r="2.5" fill="#C0392B" stroke="#FFFFFF" stroke-width="0.6"/>
    <line x1="10" y1="13.2" x2="58" y2="13.2" stroke="#C0392B" stroke-width="0.7" stroke-dasharray="2,1.5"/>
    <line x1="58" y1="13.2" x2="58" y2="23" stroke="#C0392B" stroke-width="0.7" stroke-dasharray="2,1.5"/>
    <text x="15" y="11" font-family="Arial" font-size="6.8px" font-weight="bold" fill="#922B21">p_c(T_c)</text>
    <text x="83" y="21" text-anchor="end" font-family="Arial" font-size="6.0px" fill="#5D6D7E">T</text>
  </g>'''
    return _wrap_sc_svg(w, h, "Verflüssiger", "Kondensation · p_c(T_c)", "#922B21", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 5. SC_Verdampfer_Physik (136 x 109 -> Körper 112 x 85): Vakuum-Verdampfer + Kristall
# ---------------------------------------------------------------------------
def icon_verdampfer(w=136, h=109):
    inner = '''  <!-- Verdampferkammer mit Wasserbad & aufsteigendem Dampf (links) -->
  <g transform="translate(8,20)">
    <rect x="0" y="6" width="54" height="44" rx="5" fill="#EBF5FB" fill-opacity="0.75" stroke="#1F618D" stroke-width="1.25"/>
    <!-- Kaltwasserschlange (orange libthh) -->
    <polyline points="3,36 14,36 18,31 24,41 30,31 36,41 42,36 51,36"
              fill="none" stroke="#F08300" stroke-width="1.5" stroke-linejoin="round"/>
    <!-- Siedender Wasserspiegel -->
    <rect x="1.5" y="28" width="51" height="20.5" rx="2" fill="#85C1E9" fill-opacity="0.45" stroke="none"/>
    <path d="M 2,28 Q 10,25.5 18,28 T 34,28 T 52,28" fill="none" stroke="#1F618D" stroke-width="1.0"/>
    <!-- Dampfblasen & aufsteigende Kaltdampfpfeile -->
    <circle cx="15" cy="34" r="1.4" fill="#FFFFFF" stroke="#1F618D" stroke-width="0.6"/>
    <circle cx="28" cy="33" r="1.7" fill="#FFFFFF" stroke="#1F618D" stroke-width="0.6"/>
    <circle cx="40" cy="35" r="1.3" fill="#FFFFFF" stroke="#1F618D" stroke-width="0.6"/>
    <path d="M 18,24 Q 21,19 18,14" fill="none" stroke="#2980B9" stroke-width="1.3"/>
    <polygon points="18,11 15.8,14.8 20.2,14.8" fill="#2980B9"/>
    <path d="M 36,24 Q 39,19 36,14" fill="none" stroke="#2980B9" stroke-width="1.3"/>
    <polygon points="36,11 33.8,14.8 38.2,14.8" fill="#2980B9"/>
  </g>
  <!-- Kältekristall & p_0(T_0)-Kurve (rechts) -->
  <g transform="translate(67,20)">
    <!-- 6-armige Schneeflocke (Kälteerzeugung) -->
    <g transform="translate(19,17)" stroke="#1F618D" stroke-width="1.25" stroke-linecap="round">
      <line x1="0" y1="-10" x2="0" y2="10"/>
      <line x1="-8.7" y1="-5" x2="8.7" y2="5"/>
      <line x1="-8.7" y1="5" x2="8.7" y2="-5"/>
      <polyline points="-2.5,-7 0,-4.5 2.5,-7" fill="none"/>
      <polyline points="-2.5,7 0,4.5 2.5,7" fill="none"/>
      <circle cx="0" cy="0" r="2.0" fill="#AED6F1"/>
    </g>
    <!-- Mini-Kurve p_0(T_0) -->
    <rect x="0" y="31" width="38" height="20" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="5" y1="47" x2="34" y2="47" stroke="#5D6D7E" stroke-width="0.8"/>
    <line x1="5" y1="47" x2="5" y2="34" stroke="#5D6D7E" stroke-width="0.8"/>
    <path d="M 6,46 Q 20,44 33,35" fill="none" stroke="#1F618D" stroke-width="1.4"/>
    <circle cx="15" cy="43.8" r="2.0" fill="#1F618D"/>
    <text x="19" y="40" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#1F618D">p_0</text>
  </g>'''
    return _wrap_sc_svg(w, h, "Verdampfer", "Vakuum · p_0(T_0) · Q̇_0", "#1F618D", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 6. SC_Kennzahlen_KPI (136 x 199 -> Körper 112 x 175): COP-Gauge, Balken & Bilanz
# ---------------------------------------------------------------------------
def icon_kennzahlen_adsorption(w=136, h=199):
    inner = '''  <!-- COP-Rundinstrument (Gauge) oben -->
  <g transform="translate(56,64)">
    <rect x="-46" y="-42" width="92" height="52" rx="3" fill="#FFFFFF" stroke="#D5DBDB" stroke-width="0.9"/>
    <!-- Farbbogen -->
    <path d="M -30,0 A 30,30 0 0,1 -15,-26" fill="none" stroke="#E74C3C" stroke-width="4.5"/>
    <path d="M -15,-26 A 30,30 0 0,1 15,-26" fill="none" stroke="#F39C12" stroke-width="4.5"/>
    <path d="M 15,-26 A 30,30 0 0,1 30,0" fill="none" stroke="#27AE60" stroke-width="4.5"/>
    <!-- Skala & Zeiger (COP ~ 0,55..0,61) -->
    <path d="M -30,0 A 30,30 0 0,1 30,0" fill="none" stroke="#2C3E50" stroke-width="0.9"/>
    <line x1="0" y1="0" x2="12" y2="-22" stroke="#1B4F72" stroke-width="2.0" stroke-linecap="round"/>
    <circle cx="0" cy="0" r="3.2" fill="#1B4F72"/>
    <text x="0" y="-32.5" text-anchor="middle" font-family="Arial" font-size="7.0px" font-weight="bold" fill="#1E8449">COP ζ = Q̇_0 / Q̇_H</text>
    <text x="-31" y="8" text-anchor="middle" font-family="Arial" font-size="5.6px" fill="#5D6D7E">0</text>
    <text x="31" y="8" text-anchor="middle" font-family="Arial" font-size="5.6px" fill="#5D6D7E">1</text>
  </g>
  <!-- Leistungs-Balkendiagramm (Mitte) -->
  <g transform="translate(10,80)">
    <rect x="0" y="0" width="92" height="44" rx="3" fill="#FFFFFF" stroke="#D5DBDB" stroke-width="0.9"/>
    <line x1="8" y1="33" x2="86" y2="33" stroke="#5D6D7E" stroke-width="0.9"/>
    <line x1="8" y1="21" x2="86" y2="21" stroke="#EAECEE" stroke-width="0.7"/>
    <line x1="8" y1="10" x2="86" y2="10" stroke="#EAECEE" stroke-width="0.7"/>
    <rect x="14" y="21" width="16" height="12" rx="1.2" fill="#2980B9"/>
    <rect x="38" y="13" width="16" height="20" rx="1.2" fill="#C0392B"/>
    <rect x="62" y="6" width="16" height="27" rx="1.2" fill="#F08300"/>
    <text x="22" y="41" text-anchor="middle" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#1F618D">Q̇_0</text>
    <text x="46" y="41" text-anchor="middle" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#922B21">Q̇_H</text>
    <text x="70" y="41" text-anchor="middle" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#B9770E">Q̇_RK</text>
  </g>
  <!-- Gleitende Zyklusmittelung & 1. Hauptsatz (unten) -->
  <g transform="translate(10,129)">
    <rect x="0" y="0" width="92" height="31" rx="3" fill="#E8F8F5" stroke="#1E8449" stroke-width="0.9"/>
    <path d="M 6,16 Q 13,5 20,16 T 34,16 T 48,16" fill="none" stroke="#1F618D" stroke-width="1.3"/>
    <line x1="6" y1="13" x2="48" y2="13" stroke="#C0392B" stroke-width="1.1" stroke-dasharray="2.5,1.5"/>
    <text x="27" y="26.5" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#1B4F72">Mittel 2·t½</text>
    <line x1="53" y1="4" x2="53" y2="27" stroke="#A3E4D7" stroke-width="0.9"/>
    <text x="72" y="13.5" text-anchor="middle" font-family="Arial" font-size="7.4px" font-weight="bold" fill="#145A32">ΣQ̇ = 0</text>
    <text x="68" y="24.5" text-anchor="middle" font-family="Arial" font-size="6.2px" font-weight="bold" fill="#1E8449">SCP</text>
    <polyline points="78.5,22.2 80.5,24.4 84.5,19.8" fill="none" stroke="#1E8449" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
  </g>'''
    return _wrap_sc_svg(w, h, "Kennzahlen KPI", "Zyklusmittel · COP · SCP", "#1E8449", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 7. SC_LiBr_Gleichgewicht (136 x 94 -> Körper 112 x 70): Dühring-Diagramm
# ---------------------------------------------------------------------------
def icon_libr_gleichgewicht(w=136, h=94):
    inner = '''  <!-- ASHRAE-Dühring-Diagramm log p über T mit Isosteren xi_r, xi_a -->
  <g transform="translate(8,19)">
    <rect x="0" y="0" width="96" height="38" rx="2.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.9"/>
    <!-- Achsen -->
    <line x1="12" y1="33" x2="90" y2="33" stroke="#5D6D7E" stroke-width="0.9"/>
    <line x1="12" y1="33" x2="12" y2="4" stroke="#5D6D7E" stroke-width="0.9"/>
    <!-- Dampfdruckkurve reines Wasser (blau) -->
    <line x1="16" y1="31" x2="36" y2="6" stroke="#2980B9" stroke-width="1.5"/>
    <!-- LiBr-Isosteren (braun/lila) -->
    <line x1="40" y1="31" x2="64" y2="6" stroke="#8B4513" stroke-width="1.0" stroke-opacity="0.75"/>
    <line x1="56" y1="31" x2="82" y2="6" stroke="#922B21" stroke-width="1.0" stroke-opacity="0.75"/>
    <!-- Arbeitszyklus-Parallelogramm (Abs -> Gen -> Kond -> Vdp) -->
    <polygon points="46,24.5 62,24.5 76,12 58,12" fill="#EBDEF0" fill-opacity="0.65" stroke="#6C3483" stroke-width="1.3"/>
    <circle cx="46" cy="24.5" r="2.1" fill="#1F618D"/>
    <circle cx="76" cy="12" r="2.1" fill="#C0392B"/>
    <!-- Druckniveaus p_0 und p_c -->
    <line x1="12" y1="24.5" x2="46" y2="24.5" stroke="#2980B9" stroke-width="0.7" stroke-dasharray="2,1.5"/>
    <line x1="12" y1="12" x2="58" y2="12" stroke="#C0392B" stroke-width="0.7" stroke-dasharray="2,1.5"/>
    <text x="6" y="13.5" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#C0392B">p_c</text>
    <text x="6" y="26.0" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#1F618D">p_0</text>
    <text x="88" y="31" text-anchor="end" font-family="Arial" font-size="5.8px" font-weight="bold" fill="#5B2C6F">ξ_r, ξ_a</text>
  </g>'''
    return _wrap_sc_svg(w, h, "LiBr-Gleichgew.", "ASHRAE Dühring · p_0, p_c", "#6C3483", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 8. SC_LiBr_Prozess_LWU (136 x 154 -> Körper 112 x 130): Lösungskreis, LWÜ, Pumpe, Kristall
# ---------------------------------------------------------------------------
def icon_libr_prozess_lwu(w=136, h=154):
    inner = '''  <!-- Lösungskreislauf mit Gegenstrom-LWÜ, Lösungspumpe & Drossel -->
  <g transform="translate(8,21)">
    <rect x="0" y="0" width="96" height="68" rx="3" fill="#FFFFFF" stroke="#D5DBDB" stroke-width="0.9"/>
    <!-- Oberer Knoten Austreiber (rot) / Unterer Knoten Absorber (blau) -->
    <rect x="28" y="4" width="40" height="10" rx="2" fill="#FADBD8" stroke="#922B21" stroke-width="0.9"/>
    <text x="48" y="11.2" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#922B21">Austreiber</text>
    <rect x="28" y="54" width="40" height="10" rx="2" fill="#D6EAF8" stroke="#1F618D" stroke-width="0.9"/>
    <text x="48" y="61.2" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#1F618D">Absorber</text>

    <!-- Gegenstrom-LWÜ (Mitte) -->
    <rect x="29" y="23" width="38" height="22" rx="2.5" fill="#F4ECF7" stroke="#5B2C6F" stroke-width="1.2"/>
    <line x1="33" y1="41" x2="63" y2="27" stroke="#2980B9" stroke-width="1.3"/>
    <line x1="33" y1="27" x2="63" y2="41" stroke="#C0392B" stroke-width="1.3"/>
    <rect x="38" y="29" width="20" height="10" rx="1.5" fill="#FFFFFF" fill-opacity="0.9"/>
    <text x="48" y="36.2" text-anchor="middle" font-family="Arial" font-size="6.6px" font-weight="bold" fill="#4A235A">LWÜ</text>

    <!-- Linker Strang: reiche Lösung + Pumpe (nach oben) -->
    <polyline points="28,59 13,59 13,9 28,9" fill="none" stroke="#1F618D" stroke-width="1.4"/>
    <line x1="13" y1="34" x2="29" y2="34" stroke="#1F618D" stroke-width="1.0" stroke-dasharray="2,1"/>
    <!-- Lösungspumpen-Symbol -->
    <circle cx="13" cy="43" r="6.5" fill="#FFFFFF" stroke="#1F618D" stroke-width="1.2"/>
    <polygon points="13,38.5 9.8,45.5 16.2,45.5" fill="#1F618D"/>
    <polygon points="13,18 10.6,22 15.4,22" fill="#1F618D"/>

    <!-- Rechter Strang: arme Lösung + Drossel (nach unten) -->
    <polyline points="68,9 83,9 83,59 68,59" fill="none" stroke="#C0392B" stroke-width="1.4"/>
    <line x1="67" y1="34" x2="83" y2="34" stroke="#C0392B" stroke-width="1.0" stroke-dasharray="2,1"/>
    <!-- Drosselventil (Bowtie) -->
    <polygon points="78,40 88,40 83,45" fill="#FFFFFF" stroke="#C0392B" stroke-width="1.1"/>
    <polygon points="78,50 88,50 83,45" fill="#FFFFFF" stroke="#C0392B" stroke-width="1.1"/>
    <polygon points="83,24 80.6,20 85.4,20" fill="#C0392B"/>
  </g>
  <!-- Kristallisations-Überwachung (unten) -->
  <g transform="translate(8,93)">
    <rect x="0" y="0" width="96" height="22" rx="3" fill="#FEF9E7" stroke="#D4AC0D" stroke-width="1.0"/>
    <!-- Kristall-Sechseck links -->
    <polygon points="13,4 19,7.5 19,14.5 13,18 7,14.5 7,7.5" fill="#F9E79F" stroke="#B7950B" stroke-width="1.1"/>
    <line x1="13" y1="4" x2="13" y2="18" stroke="#B7950B" stroke-width="0.7"/>
    <line x1="7" y1="11" x2="19" y2="11" stroke="#B7950B" stroke-width="0.7"/>
    <text x="54" y="10.2" text-anchor="middle" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#7D6608">Kristallisationsschutz</text>
    <text x="51" y="18.5" text-anchor="middle" font-family="Arial" font-size="6.4px" font-weight="bold" fill="#1E8449">ΔT_Krist &gt; 0 K</text>
    <polyline points="77.5,16.0 79.5,18.2 83.5,13.6" fill="none" stroke="#1E8449" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round"/>
  </g>'''
    return _wrap_sc_svg(w, h, "LiBr-Prozess", "LWÜ · Pumpe · Enthalpie", "#1B4F72", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 9. SC_LiBr_Kennzahlen (136 x 154 -> Körper 112 x 130): COP-Gauge, 4 Balken & 1+zeta
# ---------------------------------------------------------------------------
def icon_libr_kennzahlen(w=136, h=154):
    inner = '''  <!-- COP-Rundinstrument + Heizzahl 1+zeta (oben) -->
  <g transform="translate(56,59)">
    <rect x="-46" y="-39" width="92" height="46" rx="3" fill="#FFFFFF" stroke="#D5DBDB" stroke-width="0.9"/>
    <path d="M -26,2 A 26,26 0 0,1 -13,-20.5" fill="none" stroke="#E74C3C" stroke-width="4.0"/>
    <path d="M -13,-20.5 A 26,26 0 0,1 13,-20.5" fill="none" stroke="#F39C12" stroke-width="4.0"/>
    <path d="M 13,-20.5 A 26,26 0 0,1 26,2" fill="none" stroke="#27AE60" stroke-width="4.0"/>
    <path d="M -26,2 A 26,26 0 0,1 26,2" fill="none" stroke="#2C3E50" stroke-width="0.85"/>
    <!-- Zeiger auf COP ~ 0,74 -->
    <line x1="0" y1="2" x2="17" y2="-14" stroke="#1B4F72" stroke-width="1.9" stroke-linecap="round"/>
    <circle cx="0" cy="2" r="2.8" fill="#1B4F72"/>
    <text x="0" y="-29.5" text-anchor="middle" font-family="Arial" font-size="6.8px" font-weight="bold" fill="#1E8449">COP ζ ≈ 0,74 | 1+ζ</text>
  </g>
  <!-- 4-Apparate-Energiebilanz-Balken (unten) -->
  <g transform="translate(10,70)">
    <rect x="0" y="0" width="92" height="45" rx="3" fill="#FFFFFF" stroke="#D5DBDB" stroke-width="0.9"/>
    <line x1="7" y1="25" x2="85" y2="25" stroke="#5D6D7E" stroke-width="0.9"/>
    <rect x="10" y="10" width="14" height="15" rx="1.2" fill="#2980B9"/>
    <rect x="29" y="4" width="14" height="21" rx="1.2" fill="#C0392B"/>
    <rect x="48" y="6" width="14" height="19" rx="1.2" fill="#8B4513"/>
    <rect x="67" y="9" width="14" height="16" rx="1.2" fill="#F08300"/>
    <text x="17" y="33.0" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#1F618D">Q̇_0</text>
    <text x="36" y="33.0" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#922B21">Q̇_H</text>
    <text x="55" y="33.0" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#6E2C00">Q̇_A</text>
    <text x="74" y="33.0" text-anchor="middle" font-family="Arial" font-size="6.0px" font-weight="bold" fill="#B9770E">Q̇_c</text>
    <text x="43" y="41.8" text-anchor="middle" font-family="Arial" font-size="5.6px" font-weight="bold" fill="#1E8449">Q̇_0 + Q̇_H = Q̇_A + Q̇_c</text>
    <polyline points="79.5,39.5 81.2,41.4 84.8,37.4" fill="none" stroke="#1E8449" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"/>
  </g>'''
    return _wrap_sc_svg(w, h, "LiBr-Kennzahlen", "COP ζ · 1+ζ · Bilanz", "#1E8449", "#FFFFFF", inner, header_h=16)


# ---------------------------------------------------------------------------
# 10. SC_Zustandsdiagramme (dynamisch für 136x109, 154x74, 136x124): log p,h · T,s · p,v
# ---------------------------------------------------------------------------
def icon_zustandsdiagramme(w=136, h=109):
    bw = w - 24
    bh = h - 24
    if bh < 68:
        # Kompaktes Querformat (z. B. 154x74 -> Körper 130x50): 3 Mini-Diagramme nebeneinander
        hh = 14
        box_h = bh - hh - 6
        box_w = (bw - 16) / 3.0
        y0 = hh + 3.0
        x1 = 4.0
        x2 = x1 + box_w + 4.0
        x3 = x2 + box_w + 4.0
        inner = f'''  <!-- Kompaktes 3er-Panel: log p,h | T,s | p,v -->
  <g transform="translate({x1:.1f},{y0:.1f})">
    <rect x="0" y="0" width="{box_w:.1f}" height="{box_h:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="{box_w-3:.1f}" y2="{box_h-5:.1f}" stroke="#5D6D7E" stroke-width="0.7"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="4" y2="3" stroke="#5D6D7E" stroke-width="0.7"/>
    <path d="M 6,{box_h-6:.1f} Q {box_w*0.48:.1f},3 {box_w-6:.1f},{box_h-6:.1f}" fill="#EBF5FB" stroke="#2874A6" stroke-width="0.95"/>
    <polygon points="9,{box_h-8:.1f} {box_w-7:.1f},{box_h-8:.1f} {box_w-4:.1f},11 9,11" fill="none" stroke="#C0392B" stroke-width="1.2"/>
    <text x="{box_w/2:.1f}" y="{box_h-1.0:.1f}" text-anchor="middle" font-family="Arial" font-size="5.2px" font-weight="bold" fill="#1B4F72">log p,h</text>
  </g>
  <g transform="translate({x2:.1f},{y0:.1f})">
    <rect x="0" y="0" width="{box_w:.1f}" height="{box_h:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="{box_w-3:.1f}" y2="{box_h-5:.1f}" stroke="#5D6D7E" stroke-width="0.7"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="4" y2="3" stroke="#5D6D7E" stroke-width="0.7"/>
    <path d="M 6,{box_h-6:.1f} Q {box_w*0.48:.1f},4 {box_w-6:.1f},{box_h-6:.1f}" fill="none" stroke="#2874A6" stroke-width="0.95"/>
    <polyline points="9,{box_h-8:.1f} {box_w-8:.1f},{box_h-8:.1f} {box_w-4:.1f},5 {box_w-10:.1f},11 9,11 9,{box_h-8:.1f}" fill="none" stroke="#C0392B" stroke-width="1.15"/>
    <text x="{box_w/2:.1f}" y="{box_h-1.0:.1f}" text-anchor="middle" font-family="Arial" font-size="5.2px" font-weight="bold" fill="#1B4F72">T,s</text>
  </g>
  <g transform="translate({x3:.1f},{y0:.1f})">
    <rect x="0" y="0" width="{box_w:.1f}" height="{box_h:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="{box_w-3:.1f}" y2="{box_h-5:.1f}" stroke="#5D6D7E" stroke-width="0.7"/>
    <line x1="4" y1="{box_h-5:.1f}" x2="4" y2="3" stroke="#5D6D7E" stroke-width="0.7"/>
    <path d="M 6,{box_h-6:.1f} Q {box_w*0.48:.1f},4 {box_w-6:.1f},{box_h-6:.1f}" fill="none" stroke="#2874A6" stroke-width="0.95"/>
    <polygon points="14,{box_h-8:.1f} {box_w-5:.1f},{box_h-8:.1f} {box_w-9:.1f},10 7,10" fill="none" stroke="#E67E00" stroke-width="1.2"/>
    <text x="{box_w/2:.1f}" y="{box_h-1.0:.1f}" text-anchor="middle" font-family="Arial" font-size="5.2px" font-weight="bold" fill="#935116">p,v</text>
  </g>'''
        return _wrap_sc_svg(w, h, "Zustandsdiagramme (R718)", "", "#2874A6", "#FFFFFF", inner, header_h=hh)

    # Hochformat (z. B. 136x109 -> Körper 112x85): oben log p,h, unten T,s & p,v
    hh = 15
    sub_h = 11.0
    av = bh - hh - sub_h - 6.0
    h_top = av * 0.56
    h_bot = av - h_top - 4.0
    y_top = hh + 3.0
    y_bot = y_top + h_top + 4.0
    inner = f'''  <!-- Miniatur log p,h-Diagramm mit Zweiphasen-Glocke & Kreisprozess (oben) -->
  <g transform="translate(8,{y_top:.1f})">
    <rect x="0" y="0" width="96" height="{h_top:.1f}" rx="2.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.9"/>
    <line x1="10" y1="{h_top-4:.1f}" x2="90" y2="{h_top-4:.1f}" stroke="#5D6D7E" stroke-width="0.8"/>
    <line x1="10" y1="{h_top-4:.1f}" x2="10" y2="3" stroke="#5D6D7E" stroke-width="0.8"/>
    <path d="M 15,{h_top-5:.1f} Q 26,6 48,5 Q 70,6 79,{h_top-5:.1f}" fill="#EBF5FB" fill-opacity="0.7" stroke="#2874A6" stroke-width="1.1"/>
    <polygon points="21,{h_top-8:.1f} 76,{h_top-8:.1f} 85,12 67,12 21,12" fill="none" stroke="#C0392B" stroke-width="1.4" stroke-linejoin="round"/>
    <circle cx="76" cy="{h_top-8:.1f}" r="1.6" fill="#1F618D"/>
    <circle cx="85" cy="12" r="1.6" fill="#C0392B"/>
    <circle cx="21" cy="12" r="1.6" fill="#F08300"/>
    <circle cx="21" cy="{h_top-8:.1f}" r="1.6" fill="#1E8449"/>
    <text x="5" y="10" text-anchor="middle" font-family="Arial" font-size="5.4px" font-weight="bold" fill="#2C3E50">p</text>
    <text x="48" y="{h_top*0.62:.1f}" text-anchor="middle" font-family="Arial" font-size="5.8px" font-weight="bold" fill="#1B4F72">log p,h</text>
  </g>
  <!-- Miniatur T,s- und p,v-Symbole (unten nebeneinander) -->
  <g transform="translate(8,{y_bot:.1f})">
    <rect x="0" y="0" width="45" height="{h_bot:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="6" y1="{h_bot-3.5:.1f}" x2="41" y2="{h_bot-3.5:.1f}" stroke="#5D6D7E" stroke-width="0.7"/>
    <line x1="6" y1="{h_bot-3.5:.1f}" x2="6" y2="2.5" stroke="#5D6D7E" stroke-width="0.7"/>
    <path d="M 9,{h_bot-4.5:.1f} Q 20,3 35,{h_bot-4.5:.1f}" fill="none" stroke="#2874A6" stroke-width="0.95"/>
    <polyline points="11,{h_bot-6:.1f} 33,{h_bot-6:.1f} 38,4 30,7.5 11,7.5 11,{h_bot-6:.1f}" fill="none" stroke="#C0392B" stroke-width="1.1"/>
    <text x="41" y="{h_bot-5:.1f}" text-anchor="end" font-family="Arial" font-size="5.4px" font-weight="bold" fill="#1B4F72">T,s</text>

    <rect x="51" y="0" width="45" height="{h_bot:.1f}" rx="2" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.8"/>
    <line x1="57" y1="{h_bot-3.5:.1f}" x2="92" y2="{h_bot-3.5:.1f}" stroke="#5D6D7E" stroke-width="0.7"/>
    <line x1="57" y1="{h_bot-3.5:.1f}" x2="57" y2="2.5" stroke="#5D6D7E" stroke-width="0.7"/>
    <path d="M 60,{h_bot-4.5:.1f} Q 69,3 86,{h_bot-4.5:.1f}" fill="none" stroke="#2874A6" stroke-width="0.95"/>
    <polygon points="68,{h_bot-6:.1f} 88,{h_bot-6:.1f} 80,6 60,6" fill="none" stroke="#E67E00" stroke-width="1.1"/>
    <text x="92" y="{h_bot-5:.1f}" text-anchor="end" font-family="Arial" font-size="5.4px" font-weight="bold" fill="#935116">p,v</text>
  </g>'''
    return _wrap_sc_svg(w, h, "Zustandsdiagr.", "R718 · p,h · T,s · p,v", "#2874A6", "#FFFFFF", inner, header_h=hh)


# Zuordnung Superkomponenten-Alias -> SVG-Generator (nimmt dynamisch die exakte (w, h) aus .cir entgegen!)
SC_ICON_BUILDERS = {
    "SC_Zyklussteuerung":      lambda w, h: icon_zyklussteuerung(w, h),
    "SC_Sorption_Ads1":        lambda w, h: icon_sorption_adsorber(1, w, h),
    "SC_Sorption_Ads2":        lambda w, h: icon_sorption_adsorber(2, w, h),
    "SC_Verfluessiger_Physik": lambda w, h: icon_verfluessiger(w, h),
    "SC_Verdampfer_Physik":    lambda w, h: icon_verdampfer(w, h),
    "SC_Kennzahlen_KPI":       lambda w, h: icon_kennzahlen_adsorption(w, h),
    "SC_LiBr_Gleichgewicht":   lambda w, h: icon_libr_gleichgewicht(w, h),
    "SC_LiBr_Prozess_LWU":     lambda w, h: icon_libr_prozess_lwu(w, h),
    "SC_LiBr_Kennzahlen":      lambda w, h: icon_libr_kennzahlen(w, h),
    "SC_Zustandsdiagramme":    lambda w, h: icon_zustandsdiagramme(w, h),
}


def _encode_svgz_b64(svg_str):
    gz = gzip.compress(svg_str.encode("utf-8"), mtime=0)
    return base64.b64encode(gz).decode("ascii")


def export_standalone_svgs(out_dir=ICON_DIR):
    """Exportiert alle 10 Superkomponenten-SVGs zusätzlich als eigenständige Dateien in sc_icons/."""
    os.makedirs(out_dir, exist_ok=True)
    default_sizes = {
        "SC_Zyklussteuerung":      (136, 74),
        "SC_Sorption_Ads1":        (136, 94),
        "SC_Sorption_Ads2":        (136, 79),
        "SC_Verfluessiger_Physik": (136, 139),
        "SC_Verdampfer_Physik":    (136, 109),
        "SC_Kennzahlen_KPI":       (136, 199),
        "SC_LiBr_Gleichgewicht":   (136, 94),
        "SC_LiBr_Prozess_LWU":     (136, 154),
        "SC_LiBr_Kennzahlen":      (136, 154),
        "SC_Zustandsdiagramme":    (136, 124),
    }
    for name, (w, h) in default_sizes.items():
        svg_str = SC_ICON_BUILDERS[name](w, h)
        with open(os.path.join(out_dir, f"{name}.svg"), "w", encoding="utf-8") as f:
            f.write(svg_str)
    print(f"{len(default_sizes)} Superkomponenten-SVGs exportiert nach: {out_dir}")


def embed_supercomponent_icons(ame_path):
    """Bettet alle passenden Superkomponenten-SVGs direkt als svgz/base64 in das _.cir innerhalb
    des .ame-Archivs ein (exakte Beibehaltung der Port-Geometrie & aller übrigen Archivdateien)."""
    os.makedirs(ICON_DIR, exist_ok=True)
    tmp_path = ame_path + ".tmp_icons"
    replaced = []

    with tarfile.open(ame_path, "r") as tin, tarfile.open(tmp_path, "w") as tout:
        for member in tin.getmembers():
            if member.isfile():
                raw = tin.extractfile(member).read()
                if member.name.endswith("_.cir"):
                    text = raw.decode("utf-8", errors="surrogateescape")

                    def _patch_sc(m):
                        prefix, alias, mid, old_b64, suffix = m.groups()
                        if alias not in SC_ICON_BUILDERS:
                            return m.group(0)
                        old_svg = gzip.decompress(base64.b64decode(old_b64)).decode("utf-8", errors="ignore")
                        vb = re.search(r'viewBox="0\s+0\s+(\d+)\s+(\d+)"', old_svg)
                        w, h = (int(vb.group(1)), int(vb.group(2))) if vb else (136, 94)
                        new_svg = SC_ICON_BUILDERS[alias](w, h)
                        # Gleichzeitig als Standalone-SVG im Ordner sc_icons/ speichern
                        with open(os.path.join(ICON_DIR, f"{alias}.svg"), "w", encoding="utf-8") as sf:
                            sf.write(new_svg)
                        new_b64 = _encode_svgz_b64(new_svg)
                        replaced.append((alias, w, h))
                        return f"{prefix}{alias}{mid}{new_b64}{suffix}"

                    pat = re.compile(
                        r"(<COMP>\s*<COMP_TYPE>0</COMP_TYPE>\s*<ALIAS>)([^<]+)(</ALIAS>.*?"
                        r"<ICON_MAP>\s*<ICON_MAP_FORMAT>svgz/base64</ICON_MAP_FORMAT>\s*<ICON_MAP_DATA>\s*)"
                        r"([A-Za-z0-9+/=\s]+?)(\s*</ICON_MAP_DATA>)",
                        re.DOTALL,
                    )
                    new_text = pat.sub(_patch_sc, text)
                    raw = new_text.encode("utf-8", errors="surrogateescape")

                new_info = tarfile.TarInfo(name=member.name)
                new_info.size = len(raw)
                new_info.mode = member.mode
                new_info.mtime = member.mtime
                new_info.uid = member.uid
                new_info.gid = member.gid
                new_info.uname = member.uname
                new_info.gname = member.gname
                tout.addfile(new_info, io.BytesIO(raw))
            else:
                tout.addfile(member)

    shutil.move(tmp_path, ame_path)
    print(f"Eingebettete SC-Icons in {os.path.basename(ame_path)}: "
          + ", ".join(f"{a} ({w}x{h})" for a, w, h in replaced))
    return replaced


def read_embedded_sc_svgs(ame_path):
    """Liest alle eingebetteten Superkomponenten-SVGs (svgz/base64) direkt aus einem .ame-Archiv."""
    result = {}
    with tarfile.open(ame_path, "r") as tf:
        cir = next((m for m in tf.getmembers() if m.name.endswith("_.cir")), None)
        if cir is None:
            return result
        text = tf.extractfile(cir).read().decode("utf-8", errors="ignore")
    pat = re.compile(
        r"<COMP>\s*<COMP_TYPE>0</COMP_TYPE>\s*<ALIAS>([^<]+)</ALIAS>.*?"
        r"<ICON_MAP>\s*<ICON_MAP_FORMAT>svgz/base64</ICON_MAP_FORMAT>\s*<ICON_MAP_DATA>\s*"
        r"([A-Za-z0-9+/=\s]+?)\s*</ICON_MAP_DATA>",
        re.DOTALL,
    )
    for m in pat.finditer(text):
        alias, b64 = m.group(1), m.group(2)
        if alias.startswith("SC_"):
            try:
                result[alias] = gzip.decompress(base64.b64decode(b64)).decode("utf-8", errors="ignore")
            except Exception:
                pass
    return result


if __name__ == "__main__":
    export_standalone_svgs()
    for fname in ("Adsorptionskaelteanlage_Silicagel.ame", "Absorptionskaelteanlage_LiBr.ame"):
        fp = os.path.join(WORK_DIR, fname)
        if os.path.isfile(fp):
            embed_supercomponent_icons(fp)
