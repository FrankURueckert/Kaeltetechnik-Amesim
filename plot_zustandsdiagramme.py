# -*- coding: utf-8 -*-
"""
Erzeugt hochauflösende (300 dpi) 3-Panel-Zustandsdiagramme (log p,h · T,s · log p,log v)
für den Kältemittelkreislauf (Wasser R718) beider Simcenter-Amesim-Sorptionsmodelle.

Liest die gespeicherten Signale der Superkomponente 'SC_Zustandsdiagramme'
(Diag_p_mbar, Diag_h_kJ_kg, Diag_T_degC, Diag_s_kJ_kgK, Diag_v_m3_kg) direkt aus den
beiden .ame-Archiven über ame_apy aus und überlagert sie mit der exakten
IAPWS-95-Sättigungskurve (CoolProp Water, Bezug h'(0 °C) = 0 kJ/kg).

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" plot_zustandsdiagramme.py
"""

import os
import sys
import site
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import ame_apy as a

# User-Site-Packages (CoolProp) auch unter Amesims python.bat (-s) verfügbar machen
usp = site.getusersitepackages()
if usp and os.path.isdir(usp) and usp not in sys.path:
    sys.path.append(usp)
from CoolProp.CoolProp import PropsSI

WORK_DIR = os.path.dirname(os.path.abspath(__file__))


def extract_diag_cycles(ame_files):
    """Liest den letzten vollständigen 60-s-Sweep der 5 Diag_*-Signale direkt aus den .ame-Dateien."""
    data = {}
    a.AMEInitAPI()
    try:
        for ame_path in ame_files:
            a.AMEOpenAmeFile(ame_path)
            try:
                def _s(var):
                    vals = a.AMEGetVariableValues(var, "")
                    return np.array([v[0] for v in vals]), np.array([v[1] for v in vals])

                t, p = _s("sink@Diag_p_mbar")
                _, h = _s("sink@Diag_h_kJ_kg")
                _, T = _s("sink@Diag_T_degC")
                _, s = _s("sink@Diag_s_kJ_kgK")
                _, v = _s("sink@Diag_v_m3_kg")
                # Letzten vollständigen 60-s-Sweep inkl. t_mod = 0 s (exakte Eckpunkte bei 0, 15, 30, 36, 48 s!)
                t_end = t[-1]
                t_start_sw = t_end - 60.0
                mask = (t >= t_start_sw - 1e-6) & (t <= t_end - 0.5)
                # Kurve sauber schließen (ersten Punkt ans Ende anhängen)
                p_c = np.append(p[mask], p[mask][0])
                h_c = np.append(h[mask], h[mask][0])
                T_c = np.append(T[mask], T[mask][0])
                s_c = np.append(s[mask], s[mask][0])
                v_c = np.append(v[mask], v[mask][0])

                # 5 exakte Eckpunkte (0, 15, 30, 36, 48 s im 60-s-Sweep)
                tm = t[mask] - t_start_sw
                key_u = {"4": 0.0, "1": 15.0, "2": 30.0, "2'": 36.0, "3": 48.0}
                pts = {}
                for k, target_s in key_u.items():
                    idx = int(np.argmin(np.abs(tm - target_s)))
                    pts[k] = (p[mask][idx], h[mask][idx], T[mask][idx], s[mask][idx], v[mask][idx])
                data[ame_path] = {"p": p_c, "h": h_c, "T": T_c, "s": s_c, "v": v_c, "pts": pts}
            finally:
                a.AMECloseCircuit(False)
    finally:
        a.AMECloseAPI()
    return data


def compute_iapws_dome():
    """Berechnet Siede- und Taulinie von Wasser (R718) nach IAPWS-95 (CoolProp)."""
    T_sat = np.concatenate([np.linspace(0.05, 110.0, 140), np.linspace(112.0, 373.5, 160)])
    TK = T_sat + 273.15
    p_mbar = np.array([PropsSI("P", "T", tk, "Q", 0, "Water") / 100.0 for tk in TK])
    hl = np.array([PropsSI("H", "T", tk, "Q", 0, "Water") / 1000.0 for tk in TK])
    hv = np.array([PropsSI("H", "T", tk, "Q", 1, "Water") / 1000.0 for tk in TK])
    sl = np.array([PropsSI("S", "T", tk, "Q", 0, "Water") / 1000.0 for tk in TK])
    sv = np.array([PropsSI("S", "T", tk, "Q", 1, "Water") / 1000.0 for tk in TK])
    vl = np.array([1.0 / PropsSI("D", "T", tk, "Q", 0, "Water") for tk in TK])
    vv = np.array([1.0 / PropsSI("D", "T", tk, "Q", 1, "Water") for tk in TK])
    return dict(T=T_sat, p=p_mbar, hl=hl, hv=hv, sl=sl, sv=sv, vl=vl, vv=vv)


def plot_three_diagrams(cycle, dome, png_path, title_main, subtitle):
    plt.rcParams.update({
        "font.family": "Arial",
        "font.size": 8.8,
        "axes.edgecolor": "#444444",
        "axes.linewidth": 0.85,
        "grid.color": "#E5E8EB",
        "grid.linewidth": 0.6,
    })

    C_NAVY = "#1B4F72"
    C_BLUE = "#2874A6"
    C_RED = "#C0392B"
    C_ORANGE = "#E67E00"
    C_GREEN = "#1E8449"
    C_DARK = "#2C3E50"
    comma_fmt = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ","))

    fig, axs = plt.subplots(1, 3, figsize=(15.0, 5.2), dpi=300)
    fig.suptitle(title_main, fontsize=12.5, fontweight="bold", color=C_NAVY, y=0.98)
    fig.text(0.5, 0.922, subtitle, ha="center", fontsize=8.8, color="#52637A")

    p, h, T, s, v = cycle["p"], cycle["h"], cycle["T"], cycle["s"], cycle["v"]
    pts = cycle["pts"]

    # ---------------- Panel 1: log p,h-Diagramm ----------------
    ax = axs[0]
    m_ph = dome["p"] <= 1200.0
    ax.semilogy(dome["hl"][m_ph], dome["p"][m_ph], color=C_BLUE, lw=1.6, label="Siedelinie ($x=0$)")
    ax.semilogy(dome["hv"][m_ph], dome["p"][m_ph], color=C_NAVY, lw=1.6, ls="--", label="Taulinie ($x=1$)")
    ax.fill_betweenx(dome["p"][m_ph], dome["hl"][m_ph], dome["hv"][m_ph], color="#EBF5FB", alpha=0.55)

    # Dampfgehaltslinien x = 0.2, 0.4, 0.6, 0.8
    for xq in (0.2, 0.4, 0.6, 0.8):
        hx = dome["hl"][m_ph] + xq * (dome["hv"][m_ph] - dome["hl"][m_ph])
        ax.semilogy(hx, dome["p"][m_ph], color="#B0C4DE", lw=0.7, ls=":")
        ax.text(hx[8], 4.2, f"x={xq:.1f}".replace(".", ","), fontsize=6.5, color="#5D6D7E", ha="center")

    # Amesim-Kreisprozess direkt aus Diag_h_kJ_kg & Diag_p_mbar
    ax.semilogy(h, p, color=C_RED, lw=2.3, zorder=5, label="Amesim-Zyklus (Diag_p / Diag_h)")

    offsets_ph = {"1": (55, -2.5), "2": (45, 18), "2'": (-60, 26), "3": (-85, 22), "4": (-85, -3.5)}
    for k, (pk, hk, Tk, sk, vk) in pts.items():
        ax.semilogy([hk], [pk], "o", color=C_RED, mec="#FFFFFF", mew=0.8, ms=6.2, zorder=7)
        dx, dy = offsets_ph[k]
        ax.annotate(k, xy=(hk, pk), xytext=(hk + dx, pk + dy), fontsize=8.2, fontweight="bold",
                    color=C_DARK, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec="#CBD5E1", lw=0.6), zorder=8)

    ax.set_title("a) log p,h-Diagramm (Wasser R718)", loc="left", fontweight="bold", fontsize=10, color=C_NAVY)
    ax.set_xlabel("Spezifische Enthalpie $h$ in kJ/kg")
    ax.set_ylabel("Druck $p$ in mbar")
    ax.set_xlim(-120, 2920)
    ax.set_ylim(3.5, 600)
    ax.set_yticks([5, 10, 20, 50, 100, 200, 500])
    ax.set_yticklabels(["5", "10", "20", "50", "100", "200", "500"])
    ax.grid(True, which="both")
    ax.legend(fontsize=7.3, loc="upper left", framealpha=0.93)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # ---------------- Panel 2: T,s-Diagramm ----------------
    ax = axs[1]
    m_ts = dome["T"] <= 135.0
    ax.plot(dome["sl"][m_ts], dome["T"][m_ts], color=C_BLUE, lw=1.6, label="Siedelinie ($x=0$)")
    ax.plot(dome["sv"][m_ts], dome["T"][m_ts], color=C_NAVY, lw=1.6, ls="--", label="Taulinie ($x=1$)")
    ax.fill_betweenx(dome["T"][m_ts], dome["sl"][m_ts], dome["sv"][m_ts], color="#EBF5FB", alpha=0.55)

    for xq in (0.2, 0.4, 0.6, 0.8):
        sx = dome["sl"][m_ts] + xq * (dome["sv"][m_ts] - dome["sl"][m_ts])
        ax.plot(sx, dome["T"][m_ts], color="#B0C4DE", lw=0.7, ls=":")
        ax.text(sx[10], 112, f"x={xq:.1f}".replace(".", ","), fontsize=6.5, color="#5D6D7E", ha="center")

    ax.plot(s, T, color=C_RED, lw=2.3, zorder=5, label="Amesim-Zyklus (Diag_T / Diag_s)")

    offsets_ts = {"1": (0.45, -6), "2": (0.45, 4), "2'": (-0.65, 5), "3": (-0.52, 6), "4": (-0.42, -7)}
    for k, (pk, hk, Tk, sk, vk) in pts.items():
        ax.plot([sk], [Tk], "o", color=C_RED, mec="#FFFFFF", mew=0.8, ms=6.2, zorder=7)
        dx, dy = offsets_ts[k]
        ax.annotate(k, xy=(sk, Tk), xytext=(sk + dx, Tk + dy), fontsize=8.2, fontweight="bold",
                    color=C_DARK, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec="#CBD5E1", lw=0.6), zorder=8)

    ax.set_title("b) T,s-Diagramm (mit Überhitzung & Drosselung)", loc="left", fontweight="bold", fontsize=10, color=C_NAVY)
    ax.set_xlabel("Spezifische Entropie $s$ in kJ/(kg·K)")
    ax.set_ylabel("Temperatur $\\vartheta$ in °C")
    ax.set_xlim(-0.5, 10.1)
    ax.set_ylim(-6, 118)
    ax.xaxis.set_major_formatter(comma_fmt)
    ax.grid(True)
    ax.legend(fontsize=7.3, loc="upper left", framealpha=0.93)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # ---------------- Panel 3: log p,log v-Diagramm ----------------
    ax = axs[2]
    m_pv = dome["p"] <= 1200.0
    ax.loglog(dome["vl"][m_pv], dome["p"][m_pv], color=C_BLUE, lw=1.6, label="Siedelinie ($v'$)")
    ax.loglog(dome["vv"][m_pv], dome["p"][m_pv], color=C_NAVY, lw=1.6, ls="--", label="Taulinie ($v''$)")
    ax.fill_betweenx(dome["p"][m_pv], dome["vl"][m_pv], dome["vv"][m_pv], color="#EBF5FB", alpha=0.55)

    for xq in (0.05, 0.2, 0.5):
        vx = dome["vl"][m_pv] + xq * (dome["vv"][m_pv] - dome["vl"][m_pv])
        ax.loglog(vx, dome["p"][m_pv], color="#B0C4DE", lw=0.7, ls=":")

    ax.loglog(v, p, color=C_ORANGE, lw=2.3, zorder=5, label="Amesim-Zyklus (Diag_p / Diag_v)")

    offsets_pv = {"1": (1.85, 0.65), "2": (2.3, 1.35), "2'": (0.36, 1.65), "3": (3.8, 1.55), "4": (0.32, 0.62)}
    for k, (pk, hk, Tk, sk, vk) in pts.items():
        ax.loglog([vk], [pk], "o", color=C_ORANGE, mec="#FFFFFF", mew=0.8, ms=6.2, zorder=7)
        fx, fy = offsets_pv[k]
        ax.annotate(k, xy=(vk, pk), xytext=(vk * fx, pk * fy), fontsize=8.2, fontweight="bold",
                    color=C_DARK, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec="#CBD5E1", lw=0.6), zorder=8)

    ax.set_title("c) log p,log v-Diagramm (Tiefvakuum-Volumen)", loc="left", fontweight="bold", fontsize=10, color=C_NAVY)
    ax.set_xlabel("Spezifisches Volumen $v$ in m³/kg (logarithmisch)")
    ax.set_ylabel("Druck $p$ in mbar")
    ax.set_xlim(4e-4, 600)
    ax.set_ylim(3.5, 600)
    ax.set_yticks([5, 10, 20, 50, 100, 200, 500])
    ax.set_yticklabels(["5", "10", "20", "50", "100", "200", "500"])
    ax.grid(True, which="both")
    ax.legend(fontsize=7.3, loc="lower left", framealpha=0.93)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.895])
    plt.savefig(png_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"Zustandsdiagramme gespeichert: {png_path}")
    for k, (pk, hk, Tk, sk, vk) in pts.items():
        print(f"   Punkt {k:2s}: p={pk:6.2f} mbar | T={Tk:5.2f} °C | h={hk:7.1f} kJ/kg | s={sk:.4f} kJ/(kg·K) | v={vk:8.4f} m³/kg")


if __name__ == "__main__":
    p_ads = os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel.ame")
    p_abs = os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr.ame")
    cycles = extract_diag_cycles([p_ads, p_abs])
    dome = compute_iapws_dome()

    plot_three_diagrams(
        cycles[p_ads], dome,
        os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Zustandsdiagramme.png"),
        "Simcenter Amesim – Thermodynamische Zustandsdiagramme der Adsorptionskältemaschine (Silicagel / R718)",
        "Direkt aus SC_Zustandsdiagramme (Diag_p, Diag_h, Diag_T, Diag_s, Diag_v) | 1: Verdampfer-Aus · 2: Desorber-Aus · 2': Taupunkt · 3: Kondensat · 4: nach Drossel"
    )
    plot_three_diagrams(
        cycles[p_abs], dome,
        os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Zustandsdiagramme.png"),
        "Simcenter Amesim – Thermodynamische Zustandsdiagramme der H$_2$O/LiBr-Absorptionskältemaschine (R718)",
        "Direkt aus SC_Zustandsdiagramme (Diag_p, Diag_h, Diag_T, Diag_s, Diag_v) | 1: Verdampfer-Aus · 2: Austreiber-Aus · 2': Taupunkt · 3: Kondensat · 4: nach Drossel"
    )
