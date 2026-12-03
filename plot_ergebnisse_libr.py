# -*- coding: utf-8 -*-
"""
Auswertung und Parameterstudie für das Simcenter-Amesim-Modell
'Absorptionskaelteanlage_LiBr.ame' (H2O / LiBr-Lösung, ASHRAE-Stoffdaten).

Erzeugt 'Absorptionskaelteanlage_LiBr_Auswertung.png' (300 dpi) mit:
  a) Anfahrverhalten der Temperaturen (0..30 min)
  b) Leistungen (Q0, QH, QA, Qc) und Salzkonzentrationen (xi_r, xi_a)
  c) Kreisprozess im p,theta-Dühring-Diagramm mit Kristallisationsgrenze
  d) Parameterstudie (Q0 und COP über T_hw_in für drei Kühlwassertemperaturen)

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" plot_ergebnisse_libr.py
"""

import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import ame_apy as a

WORK_DIR = os.path.dirname(os.path.abspath(__file__))
AME_FILE = os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr.ame")
PNG_FILE = os.path.join(WORK_DIR, "Absorptionskaelteanlage_LiBr_Auswertung.png")

_DA = [-2.00755, 0.16976, -3.133362e-3, 1.97668e-5]
_DB = [124.937, -7.71649, 0.152286, -7.95090e-4]


def _poly(c, X):
    return sum(ci * (X ** i) for i, ci in enumerate(c))


def t_solution(X, t_ref):
    return _poly(_DA, X) * t_ref + _poly(_DB, X)


def t_ref_of(X, t_sol):
    return (t_sol - _poly(_DB, X)) / _poly(_DA, X)


def ps_water_mbar(T):
    return np.exp(18.89578 - 3999.26 / (234.0437 + T))


def get_series(path):
    vals = a.AMEGetVariableValues(path, "")
    return np.array([v[0] for v in vals]), np.array([v[1] for v in vals])


def main():
    a.AMEInitAPI()
    try:
        a.AMEOpenAmeFile(AME_FILE)

        # Layout-Check (Überlappungen & Portnamen)
        boxes = []
        for cl in a.AMECreateCompLineIteration(a.ame_compline_comp):
            al = a.AMECopyAliasPath(cl)
            (x, y), (w, h), _ = a.AMEGetComponentGeometry(cl)
            boxes.append((al, x, y, x + w, y + h))
            if a.AMEIsSC(cl):
                pn = [a.AMEGetPortName(cl, p) for p in range(a.AMEGetNumberOfPorts(cl))]
                print(f"SC {al:24s} pos=({x:4d},{y:4d}) size=({w:3d},{h:3d}) ports={pn}")
        ov = 0
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                ox = min(boxes[i][3], boxes[j][3]) - max(boxes[i][1], boxes[j][1])
                oy = min(boxes[i][4], boxes[j][4]) - max(boxes[i][2], boxes[j][2])
                if ox > 4 and oy > 4:
                    print(f"  OVERLAP: {boxes[i][0]} <-> {boxes[j][0]} ({ox}x{oy})")
                    ov += 1
        print(f"LiBr Layout: {len(boxes)} Komponenten, {ov} Überlappungen, bbox={a.AMEGetCircuitBoundingRect()}")

        a.AMEGenerateCode()

        # --- 1. Referenz-Anfahrlauf (1800 s = 30 min) ---
        a.AMESetGlobalParameterValue("T_hw_in", "95.0")
        a.AMESetGlobalParameterValue("T_cw_in", "27.5")
        a.AMESetGlobalParameterValue("eps_LWU", "0.70")
        a.AMESetRunParameter("stop_time_s", "1800")
        a.AMESetRunParameter("interval_s", "2.0")
        a.AMERunSimulation()

        t, T4 = get_series("t1@Austreiber_Masse")
        _, Tc = get_series("t1@Verfluessiger_Masse")
        _, T1 = get_series("t1@Absorber_Masse")
        _, T0 = get_series("t1@Verdampfer_Masse")
        _, Tchw_o = get_series("sink@T_Kaltwasser_Aus")
        _, Tcw_m = get_series("sink@T_Kuehlwasser_Mitte")
        _, Tcw_o = get_series("sink@T_Kuehlwasser_Aus")
        _, xir = get_series("sink@xi_reiche_Lsg_Prozent")
        _, xia = get_series("sink@xi_arme_Lsg_Prozent")
        _, p0 = get_series("sink@p_Verdampfer_mbar")
        _, pc = get_series("sink@p_Verfluessiger_mbar")
        _, T5 = get_series("sink@T5_nach_LWU_degC")
        _, Q0 = get_series("sink@Q0_Kaelteleistung_kW")
        _, QH = get_series("sink@QH_Antriebsleistung_kW")
        _, QA = get_series("sink@QA_Absorber_kW")
        _, Qc = get_series("sink@Qc_Verfluessiger_kW")
        _, COP = get_series("sink@COP_zeta")
        _, dTk = get_series("sink@dT_Kristallisation_K")

        # Stationäre Eckpunkte für Dühring-Diagramm
        st = {
            "T1": T1[-1], "T4": T4[-1], "T5": T5[-1], "T0": T0[-1], "Tc": Tc[-1],
            "xir": xir[-1], "xia": xia[-1], "p0": p0[-1], "pc": pc[-1],
            "Q0": Q0[-1], "QH": QH[-1], "COP": COP[-1], "dTk": dTk[-1],
        }
        # Näherung T3 aus LWÜ-Energiebilanz (c_p,r ~ 2,05 kJ/(kg K), c_p,a ~ 1,92 kJ/(kg K))
        st["T3"] = st["T1"] + (st["T4"] - st["T5"]) * 0.87

        # --- 2. Parameterstudie: T_hw_in (75..110 °C) x T_cw_in (24, 27.5, 31 °C) ---
        Thw_list = [75.0, 80.0, 85.0, 90.0, 95.0, 100.0, 105.0, 110.0]
        Tcw_list = [24.0, 27.5, 31.0]
        study = {}
        print("\n=== Parameterstudie H2O/LiBr (Simcenter Amesim) ===")
        for tcw in Tcw_list:
            a.AMESetGlobalParameterValue("T_cw_in", str(tcw))
            rows = []
            for thw in Thw_list:
                a.AMESetGlobalParameterValue("T_hw_in", str(thw))
                a.AMESetRunParameter("stop_time_s", "1500")
                a.AMESetRunParameter("interval_s", "5.0")
                a.AMERunSimulation()
                q0v = a.AMEGetVariableValues("sink@Q0_Kaelteleistung_kW", "")[-1][1]
                qhv = a.AMEGetVariableValues("sink@QH_Antriebsleistung_kW", "")[-1][1]
                copv = a.AMEGetVariableValues("sink@COP_zeta", "")[-1][1]
                dtkv = a.AMEGetVariableValues("sink@dT_Kristallisation_K", "")[-1][1]
                xiav = a.AMEGetVariableValues("sink@xi_arme_Lsg_Prozent", "")[-1][1]
                xirv = a.AMEGetVariableValues("sink@xi_reiche_Lsg_Prozent", "")[-1][1]
                rows.append((thw, q0v, qhv, copv, dtkv, xiav - xirv))
                print(f"  Tcw={tcw:4.1f} | Thw={thw:5.1f} -> Q0={q0v:6.2f} kW, COP={copv:.3f}, dxi={xiav-xirv:4.2f}%, dT_Krist={dtkv:+5.1f} K")
            study[tcw] = rows

        # --- 3. Zurücksetzen auf Referenz & frisch simulieren + speichern ---
        a.AMESetGlobalParameterValue("T_hw_in", "95.0")
        a.AMESetGlobalParameterValue("T_cw_in", "27.5")
        a.AMESetGlobalParameterValue("eps_LWU", "0.70")
        a.AMESetRunParameter("stop_time_s", "1800")
        a.AMESetRunParameter("interval_s", "2.0")
        a.AMERunSimulation()
        a.AMESaveCircuit()
    finally:
        a.AMECloseCircuit(False)
        a.AMECloseAPI()

    # -----------------------------------------------------------------------
    # 4-Panel Auswertungsgrafik (300 dpi, Deutsch, Dezimalkomma)
    # -----------------------------------------------------------------------
    plt.rcParams.update({
        "font.family": "Arial",
        "font.size": 9,
        "axes.edgecolor": "#444444",
        "axes.linewidth": 0.8,
        "grid.color": "#E5E8EB",
        "grid.linewidth": 0.6,
    })

    C_RED = "#C0392B"
    C_BLUE = "#1F618D"
    C_CYAN = "#2980B9"
    C_ORANGE = "#D35400"
    C_GREEN = "#1E8449"
    C_SALT = "#8E6C3A"
    C_DARK = "#2C3E50"
    comma_fmt = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ","))

    fig, axs = plt.subplots(2, 2, figsize=(12.2, 8.4), dpi=300)
    fig.suptitle(
        "Simcenter Amesim – Dynamische Simulation der H$_2$O/LiBr-Absorptionskältemaschine (ASHRAE-Stoffdaten)",
        fontsize=12.5, fontweight="bold", color=C_DARK, y=0.975
    )

    t_min = t / 60.0

    # --- Panel a: Anfahrverhalten Temperaturen ---
    ax = axs[0, 0]
    ax.plot(t_min, T4, color=C_RED, lw=1.7, label=f"Austreiber $\\vartheta_4$ ({st['T4']:.1f} °C)".replace(".", ","))
    ax.plot(t_min, Tc, color=C_ORANGE, lw=1.5, label=f"Verflüssiger $\\vartheta_c$ ({st['Tc']:.1f} °C)".replace(".", ","))
    ax.plot(t_min, T1, color=C_SALT, lw=1.5, ls="--", label=f"Absorber $\\vartheta_1$ ({st['T1']:.1f} °C)".replace(".", ","))
    ax.plot(t_min, Tcw_o, color="#7F8C8D", lw=1.1, ls=":", label=f"Kühlwasser Aus ({Tcw_o[-1]:.1f} °C)".replace(".", ","))
    ax.plot(t_min, Tchw_o, color=C_CYAN, lw=1.5, label=f"Kaltwasser Aus ({Tchw_o[-1]:.1f} °C)".replace(".", ","))
    ax.plot(t_min, T0, color=C_BLUE, lw=1.6, ls="-.", label=f"Verdampfer $\\vartheta_0$ ({st['T0']:.1f} °C)".replace(".", ","))
    ax.set_title("a) Anfahrverhalten der Prozesstemperaturen (0 – 30 min)", loc="left", fontweight="bold", fontsize=10)
    ax.set_xlabel("Zeit in min")
    ax.set_ylabel("Temperatur $\\vartheta$ in °C")
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 95)
    ax.grid(True)
    ax.legend(fontsize=7.5, loc="center right", ncol=1, framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # --- Panel b: Leistungen & Konzentrationen ---
    ax = axs[0, 1]
    ax.plot(t_min, Q0, color=C_BLUE, lw=1.7, label=f"$\\dot{{Q}}_0$ Kälteleistung ({st['Q0']:.1f} kW)".replace(".", ","))
    ax.plot(t_min, QH, color=C_RED, lw=1.5, label=f"$\\dot{{Q}}_H$ Antrieb ({st['QH']:.1f} kW)".replace(".", ","))
    ax.plot(t_min, QA, color=C_ORANGE, lw=1.3, ls="--", label=f"$\\dot{{Q}}_A$ Absorber ({QA[-1]:.1f} kW)".replace(".", ","))
    ax.plot(t_min, Qc, color=C_SALT, lw=1.2, ls=":", label=f"$\\dot{{Q}}_c$ Verflüssiger ({Qc[-1]:.1f} kW)".replace(".", ","))
    ax.set_xlabel("Zeit in min")
    ax.set_ylabel("Wärmestrom in kW", color=C_DARK)
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 210)
    ax.grid(True)
    ax2 = ax.twinx()
    ax2.plot(t_min, xia, color=C_GREEN, lw=1.4, ls="-.", label=f"Arme Lsg. $\\xi_a$ ({st['xia']:.2f} %)".replace(".", ","))
    ax2.plot(t_min, xir, color="#16A085", lw=1.3, ls=":", label=f"Reiche Lsg. $\\xi_r$ ({st['xir']:.2f} %)".replace(".", ","))
    ax2.set_ylabel("LiBr-Massenanteil $\\xi$ in %", color=C_GREEN)
    ax2.set_ylim(52, 64)
    ax.set_title(f"b) Wärmeströme & LiBr-Konzentrationen ($\\zeta = {st['COP']:.3f}$, $\\Delta T_{{\\mathrm{{Krist}}}} = +{st['dTk']:.1f}\\,$K)".replace(".", "{,}"),
                 loc="left", fontweight="bold", fontsize=10)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7.2, loc="upper right", ncol=2, framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    # --- Panel c: Dühring p,theta-Diagramm mit Kristallisationsgrenze ---
    ax = axs[1, 0]
    t_w = np.linspace(0, 65, 160)
    ax.semilogy(t_w, ps_water_mbar(t_w), color=C_BLUE, lw=1.6, label="Reines Wasser (H$_2$O)")

    tr_grid = np.linspace(-2, 65, 160)
    for Xv in (45, 50, 55, 60, 65):
        tsol = t_solution(Xv, tr_grid)
        ps = ps_water_mbar(tr_grid)
        m = (tsol >= 0) & (tsol <= 120) & (ps >= 4) & (ps <= 300)
        ax.semilogy(tsol[m], ps[m], color="#C8B9A2", lw=0.75)
        if np.any(m):
            k = np.where(m)[0][-1]
            if tsol[k] < 115:
                ax.text(tsol[k] + 0.8, ps[k], f"{Xv}%", fontsize=6.8, color=C_SALT, va="center")

    # Kristallisationsgrenze (Kap. 8)
    t_cr = np.array([0, 20, 40, 60, 80, 100])
    X_cr = np.array([58.8, 61.5, 63.6, 65.5, 67.7, 70.9])
    p_cr = np.array([ps_water_mbar(t_ref_of(x, tc)) for x, tc in zip(X_cr, t_cr)])
    ax.semilogy(t_cr, p_cr, color=C_RED, lw=1.6, ls="--", label="Kristallisationsgrenze")
    ax.fill_between(t_cr, 4, p_cr, color="#FADBD8", alpha=0.45)
    ax.text(92, 6.2, "Kristallisations-\ngebiet", fontsize=7.2, color=C_RED, ha="center")

    # Simulierter Kreisprozess 1 -> 3 -> 4 -> 5 -> 6 -> 1 (inkl. Siedebeginn 3' und Absorptionsbeginn 6')
    p3 = ps_water_mbar(t_ref_of(st["xir"], st["T3"]))
    t_siede = t_solution(st["xir"], st["Tc"])
    p5 = ps_water_mbar(t_ref_of(st["xia"], st["T5"]))
    t_abs_beg = t_solution(st["xia"], st["T0"])

    # Entlang Isostere 1->3->Siedebeginn, Isobare ->4, Isostere 4->5->Absorptionsbeginn, Isobare ->1
    t_13 = np.linspace(st["T1"], t_siede, 30)
    p_13 = ps_water_mbar(t_ref_of(st["xir"], t_13))
    t_46 = np.linspace(st["T4"], t_abs_beg, 30)
    p_46 = ps_water_mbar(t_ref_of(st["xia"], t_46))
    xs_cyc = np.r_[t_13, [st["T4"]], t_46, [st["T1"]]]
    ys_cyc = np.r_[p_13, [st["pc"]], p_46, [st["p0"]]]
    ax.semilogy(xs_cyc, ys_cyc, color=C_ORANGE, lw=2.2, label="Amesim-Lösungskreislauf", zorder=5)

    pts_mark = [
        ("1", st["T1"], st["p0"], -3.5, 0.78),
        ("3", st["T3"], p3, -4.0, 1.15),
        ("4", st["T4"], st["pc"], 3.5, 1.12),
        ("5", st["T5"], p5, 4.0, 0.85),
    ]
    for lbl, xpt, ypt, dx, dy in pts_mark:
        ax.semilogy([xpt], [ypt], "o", color=C_ORANGE, ms=5, zorder=6)
        ax.text(xpt + dx, ypt * dy, lbl, fontsize=8, fontweight="bold", color=C_ORANGE, ha="center", va="center")

    ax.semilogy([st["T0"], st["Tc"]], [st["p0"], st["pc"]], "s", color=C_BLUE, ms=5.5, zorder=6)
    ax.text(st["T0"] + 2.5, st["p0"] * 0.78, "10 (Verdampfer)", fontsize=7.3, color=C_BLUE)
    ax.text(st["Tc"] - 2.5, st["pc"] * 1.18, "8 (Verflüssiger)", fontsize=7.3, color=C_BLUE, ha="right")
    ax.axhline(st["pc"], color="#BDC3C7", lw=0.6, ls=":")
    ax.axhline(st["p0"], color="#BDC3C7", lw=0.6, ls=":")

    ax.set_title("c) Stationärer Kreisprozess im Dühring-$p,\\vartheta$-Diagramm", loc="left", fontweight="bold", fontsize=10)
    ax.set_xlabel("Temperatur $\\vartheta$ in °C")
    ax.set_ylabel("Dampfdruck $p$ in mbar")
    ax.set_xlim(0, 118)
    ax.set_ylim(4, 300)
    ax.set_yticks([5, 10, 20, 50, 100, 200])
    ax.set_yticklabels(["5", "10", "20", "50", "100", "200"])
    ax.grid(True, which="both")
    ax.legend(fontsize=7.4, loc="upper left", framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # --- Panel d: Parameterstudie T_hw_in x T_cw_in ---
    ax = axs[1, 1]
    styles = {
        24.0: (C_BLUE, "o-", "24,0 °C"),
        27.5: (C_GREEN, "s-", "27,5 °C"),
        31.0: (C_RED, "^-", "31,0 °C"),
    }
    ax2 = ax.twinx()
    hs = []
    for tcw, (col, fmt, lab) in styles.items():
        rows = study[tcw]
        xs = [r[0] for r in rows]
        q0s = [r[1] for r in rows]
        cops = [r[3] for r in rows]
        h_q, = ax.plot(xs, q0s, fmt, color=col, lw=1.6, ms=4.5, label=f"$\\dot{{Q}}_0$ ($\\vartheta_{{KW}}={lab}$)")
        ax2.plot(xs, cops, fmt[0] + "--", color=col, lw=1.2, ms=4.0, alpha=0.8)
        hs.append(h_q)
    # Dummy-Linien für Legende (durchgezogen = Q0, gestrichelt = COP)
    h_dash, = ax2.plot([], [], "k--", lw=1.2, label="gestrichelt: COP $\\zeta$ (rechte Achse)")
    ax.set_title("d) Einfluss von Antriebs- & Rückkühltemperatur (Amesim-Studie)", loc="left", fontweight="bold", fontsize=10)
    ax.set_xlabel("Heißwasser-Vorlauftemperatur $\\vartheta_{\\mathrm{HW,ein}}$ in °C")
    ax.set_ylabel("Kälteleistung $\\dot{Q}_0$ in kW", color=C_DARK)
    ax2.set_ylabel("Thermisches Wärmeverhältnis $\\zeta$ (COP)", color=C_DARK)
    ax.set_xlim(73, 112)
    ax.set_ylim(0, 175)
    ax2.set_ylim(0.0, 0.85)
    ax2.yaxis.set_major_formatter(comma_fmt)
    ax.grid(True)
    ax.legend(hs + [h_dash], [h.get_label() for h in hs + [h_dash]], fontsize=7.4, loc="lower right", framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.955])
    plt.savefig(PNG_FILE, dpi=300)
    print(f"\nLiBr-Auswertungsdiagramm gespeichert: {PNG_FILE}")


if __name__ == "__main__":
    main()
