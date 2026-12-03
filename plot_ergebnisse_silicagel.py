# -*- coding: utf-8 -*-
"""
Auswertung und Parameterstudie für das Simcenter-Amesim-Modell
'Adsorptionskaelteanlage_Silicagel.ame' (Silicagel / Wasser R718).

Erzeugt 'Adsorptionskaelteanlage_Silicagel_Auswertung.png' (300 dpi) mit:
  1. Temperaturverläufen (Adsorber 1 & 2, Verflüssiger, Verdampfer, Kaltwasser-Austritt)
  2. Beladungen X_1(t), X_2(t) und Kälte-/Antriebsleistung Q_0(t), Q_H(t)
  3. Dynamischem Isosterendiagramm (log p über T) im Vergleich zu den Isosteren
  4. Zykluszeitstudie (mittlere Kälteleistung und COP über t_half, ohne vs. mit WRG)

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" plot_ergebnisse_silicagel.py
"""

import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import ame_apy as a

WORK_DIR = os.path.dirname(os.path.abspath(__file__))
AME_FILE = os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel.ame")
PNG_FILE = os.path.join(WORK_DIR, "Adsorptionskaelteanlage_Silicagel_Auswertung.png")


def get_series(path):
    vals = a.AMEGetVariableValues(path, "")
    t = np.array([v[0] for v in vals])
    y = np.array([v[1] for v in vals])
    return t, y


def ps_water_mbar(T):
    return np.exp(18.89578 - 3999.26 / (234.0437 + T))


def main():
    a.AMEInitAPI()
    try:
        a.AMEOpenAmeFile(AME_FILE)
        a.AMEGenerateCode()

        # --- 1. Referenzlauf (t_half = 420 s, t_HR = 0 s) ---
        a.AMESetGlobalParameterValue("t_half", "420.0")
        a.AMESetGlobalParameterValue("t_HR", "0.0")
        a.AMESetRunParameter("stop_time_s", "3360")
        a.AMESetRunParameter("interval_s", "2.0")
        a.AMERunSimulation()

        t, T1 = get_series("t1@Adsorber1_Masse")
        _, T2 = get_series("t1@Adsorber2_Masse")
        _, Tc = get_series("t1@Verfluessiger_Masse")
        _, T0 = get_series("t1@Verdampfer_Masse")
        _, Tchw_out = get_series("sink@T_Kaltwasser_Aus")
        _, X1 = get_series("sink@X_Adsorber1")
        _, X2 = get_series("sink@X_Adsorber2")
        _, p1 = get_series("sink@p_Adsorber1_mbar")
        _, p0 = get_series("sink@p_Verdampfer_mbar")
        _, pc = get_series("sink@p_Verfluessiger_mbar")
        _, Q0_i = get_series("sink@Q0_momentan_kW")
        _, QH_i = get_series("sink@QH_momentan_kW")
        _, Q0_m = get_series("sink@Q0_mittel_kW")
        _, QH_m = get_series("sink@QH_mittel_kW")
        _, COP_m = get_series("sink@COP_zeta")
        _, SCP_m = get_series("sink@SCP_W_pro_kg")

        # --- 2. Zykluszeitstudie (ohne WRG vs. mit WRG t_HR = 30 s) ---
        th_list = [180, 240, 300, 420, 600, 900]
        study = {0: [], 30: []}
        print("\n=== Zykluszeitstudie (Simcenter Amesim) ===")
        for hr in (0, 30):
            a.AMESetGlobalParameterValue("t_HR", str(float(hr)))
            for th in th_list:
                a.AMESetGlobalParameterValue("t_half", str(float(th)))
                # Mindestens 4 Vollzyklen (= 8 Halbzyklen) simulieren
                t_stop = max(8 * th, 2400)
                a.AMESetRunParameter("stop_time_s", str(t_stop))
                a.AMESetRunParameter("interval_s", "2.0")
                a.AMERunSimulation()
                q0 = a.AMEGetVariableValues("sink@Q0_mittel_kW", "")[-1][1]
                qh = a.AMEGetVariableValues("sink@QH_mittel_kW", "")[-1][1]
                cop = a.AMEGetVariableValues("sink@COP_zeta", "")[-1][1]
                scp = a.AMEGetVariableValues("sink@SCP_W_pro_kg", "")[-1][1]
                study[hr].append((th / 60.0, q0, qh, cop, scp))
                print(f"  t_HR={hr:2d}s | t_half={th/60:4.1f} min -> Q0={q0:5.2f} kW, QH={qh:5.2f} kW, COP={cop:.3f}, SCP={scp:5.1f} W/kg")

        # --- 3. Zurücksetzen auf Referenzwerte & frisch simulieren + speichern ---
        a.AMESetGlobalParameterValue("t_half", "420.0")
        a.AMESetGlobalParameterValue("t_HR", "0.0")
        a.AMESetRunParameter("stop_time_s", "3360")
        a.AMESetRunParameter("interval_s", "2.0")
        a.AMERunSimulation()
        a.AMESaveCircuit()
    finally:
        a.AMECloseCircuit(False)
        a.AMECloseAPI()

    # -----------------------------------------------------------------------
    # 4-Panel Auswertungs-Abbildung erstellen (300 dpi, Deutsch, Dezimalkomma)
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
        "Simcenter Amesim – Dynamische Simulation der Adsorptionskältemaschine (Silicagel / H$_2$O)",
        fontsize=12.5, fontweight="bold", color=C_DARK, y=0.975
    )

    # Zeitraum für die letzten 2 Vollzyklen (eingeschwungener Zustand: 1680..3360 s = 28..56 min)
    m2 = t >= 1680.0
    t_min = (t[m2] - 1680.0) / 60.0  # 0..28 min (= 4 Halbzyklen)

    # --- Panel 1: Temperaturen ---
    ax = axs[0, 0]
    ax.plot(t_min, T1[m2], color=C_RED, lw=1.6, label="Adsorber 1 ($\\vartheta_{Ads,1}$)")
    ax.plot(t_min, T2[m2], color=C_ORANGE, lw=1.5, ls="--", label="Adsorber 2 ($\\vartheta_{Ads,2}$)")
    ax.plot(t_min, Tc[m2], color=C_SALT, lw=1.2, label="Verflüssiger ($\\vartheta_c$)")
    ax.plot(t_min, Tchw_out[m2], color=C_CYAN, lw=1.4, label="Kaltwasser Aus ($\\vartheta_{KW,aus}$)")
    ax.plot(t_min, T0[m2], color=C_BLUE, lw=1.3, ls=":", label="Verdampfer ($\\vartheta_0$)")
    for k in range(1, 4):
        ax.axvline(k * 7.0, color="#AAB7B8", lw=0.7, ls=":")
    ax.set_title("a) Temperaturen im eingeschwungenen Betrieb ($t_{1/2} = 7\\,$min)", loc="left", fontweight="bold", fontsize=10)
    ax.set_xlabel("Zeit (ab Zyklus 3) in min")
    ax.set_ylabel("Temperatur $\\vartheta$ in °C")
    ax.set_xlim(0, 28)
    ax.set_ylim(0, 92)
    ax.grid(True)
    ax.legend(fontsize=7.6, loc="upper right", ncol=2, framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # --- Panel 2: Beladung & Leistungen ---
    ax = axs[0, 1]
    ax.plot(t_min, Q0_i[m2], color=C_BLUE, lw=1.5, label="$\\dot{Q}_0(t)$ Kälteleistung")
    ax.axhline(Q0_m[-1], color=C_BLUE, lw=1.0, ls="--", label=f"$\\overline{{\\dot{{Q}}}}_0 = {Q0_m[-1]:.2f}\\,$kW".replace(".", "{,}"))
    ax.plot(t_min, QH_i[m2], color=C_RED, lw=1.2, alpha=0.75, label="$\\dot{Q}_H(t)$ Antriebsleistung")
    ax.axhline(QH_m[-1], color=C_RED, lw=1.0, ls=":", label=f"$\\overline{{\\dot{{Q}}}}_H = {QH_m[-1]:.2f}\\,$kW".replace(".", "{,}"))
    ax.set_ylabel("Wärmestrom in kW", color=C_DARK)
    ax.set_ylim(0, max(QH_i[m2]) * 1.12)
    ax.set_xlim(0, 28)
    ax.set_xlabel("Zeit (ab Zyklus 3) in min")
    for k in range(1, 4):
        ax.axvline(k * 7.0, color="#AAB7B8", lw=0.7, ls=":")
    ax.grid(True)
    ax2 = ax.twinx()
    ax2.plot(t_min, X1[m2], color=C_GREEN, lw=1.3, ls="-.", label="Beladung $X_1(t)$")
    ax2.plot(t_min, X2[m2], color=C_SALT, lw=1.1, ls=":", label="Beladung $X_2(t)$")
    ax2.set_ylabel("Beladung $X$ in kg/kg", color=C_GREEN)
    ax2.set_ylim(0.03, 0.13)
    ax2.yaxis.set_major_formatter(comma_fmt)
    ax.set_title(f"b) Leistungen & Beladung ($\\zeta = {COP_m[-1]:.3f}$, SCP = {SCP_m[-1]:.0f} W/kg)".replace(".", "{,}"),
                 loc="left", fontweight="bold", fontsize=10)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7.3, loc="upper right", ncol=2, framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    # --- Panel 3: Dynamisches Isosterendiagramm ---
    ax = axs[1, 0]
    T_grid = np.linspace(0, 100, 200)
    ax.semilogy(T_grid, ps_water_mbar(T_grid), color=C_BLUE, lw=1.4, label="Dampfdruckkurve H$_2$O")
    for Xv in (0.04, 0.06, 0.08, 0.10, 0.12):
        phi = (Xv / 0.45) ** (1.0 / 0.9)
        pp = phi * ps_water_mbar(T_grid)
        msk = (pp >= 4) & (pp <= 300)
        ax.semilogy(T_grid[msk], pp[msk], color="#C8B9A2", lw=0.75)
        t_lab = 92.0
        p_lab = phi * ps_water_mbar(t_lab)
        if 5 <= p_lab <= 260:
            ax.text(t_lab, p_lab * 1.04, f"X={Xv:.2f}".replace(".", ","), fontsize=6.5, color=C_SALT, ha="center", va="bottom", rotation=23)

    # Letzter Vollzyklus der realen Amesim-Simulation
    m1 = t >= 2520.0
    ax.semilogy(T1[m1], p1[m1], color=C_ORANGE, lw=2.1, label="Amesim-Zyklus Adsorber 1", zorder=5)
    # Mittlerer Verdampfer- & Verflüssigerpunkt
    ax.semilogy([np.mean(T0[m1])], [np.mean(p0[m1])], "s", color=C_BLUE, ms=5.5, zorder=6)
    ax.semilogy([np.mean(Tc[m1])], [np.mean(pc[m1])], "s", color=C_RED, ms=5.5, zorder=6)
    ax.text(np.mean(T0[m1]) + 2, np.mean(p0[m1]) * 0.78, "Verdampfer", fontsize=7.5, color=C_BLUE)
    ax.text(np.mean(Tc[m1]) - 2, np.mean(pc[m1]) * 1.18, "Verflüssiger", fontsize=7.5, color=C_RED, ha="right")
    ax.annotate("1: isostere\nAufheizung", xy=(46, 20), xytext=(22, 16), fontsize=7.2, color=C_DARK,
                arrowprops=dict(arrowstyle="->", color=C_DARK, lw=0.7))
    ax.annotate("2: isobare Desorption", xy=(70, 50), xytext=(56, 85), fontsize=7.2, color=C_DARK,
                arrowprops=dict(arrowstyle="->", color=C_DARK, lw=0.7))
    ax.annotate("3: isostere\nAbkühlung", xy=(63, 20), xytext=(75, 16), fontsize=7.2, color=C_DARK,
                arrowprops=dict(arrowstyle="->", color=C_DARK, lw=0.7))
    ax.annotate("4: isobare Adsorption", xy=(40, 8.5), xytext=(42, 5.0), fontsize=7.2, color=C_DARK,
                arrowprops=dict(arrowstyle="->", color=C_DARK, lw=0.7))
    ax.set_title("c) Dynamischer Prozess im Isosterendiagramm (Adsorber 1)", loc="left", fontweight="bold", fontsize=10)
    ax.set_xlabel("Adsorbenstemperatur $\\vartheta$ in °C")
    ax.set_ylabel("Wasserdampfdruck $p$ in mbar")
    ax.set_xlim(0, 100)
    ax.set_ylim(4, 300)
    ax.set_yticks([5, 10, 20, 50, 100, 200])
    ax.set_yticklabels(["5", "10", "20", "50", "100", "200"])
    ax.grid(True, which="both")
    ax.legend(fontsize=7.6, loc="upper left", framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # --- Panel 4: Zykluszeitstudie (ohne WRG vs. mit WRG 30 s) ---
    ax = axs[1, 1]
    th0 = [r[0] for r in study[0]]
    q0_0 = [r[1] for r in study[0]]
    cop_0 = [r[3] for r in study[0]]
    th30 = [r[0] for r in study[30]]
    q0_30 = [r[1] for r in study[30]]
    cop_30 = [r[3] for r in study[30]]

    l_a, = ax.plot(th0, q0_0, "o-", color=C_BLUE, lw=1.6, ms=5, label="$\\overline{\\dot{Q}}_0$ (ohne WRG)")
    l_b, = ax.plot(th30, q0_30, "s--", color=C_CYAN, lw=1.4, ms=4.5, label="$\\overline{\\dot{Q}}_0$ (mit WRG 30 s)")
    ax.set_xlabel("Halbzyklusdauer $t_{1/2}$ in min")
    ax.set_ylabel("Mittlere Kälteleistung $\\overline{\\dot{Q}}_0$ in kW", color=C_BLUE)
    ax.tick_params(axis="y", colors=C_BLUE)
    ax.set_ylim(4, 15)
    ax.set_xlim(2.5, 15.5)
    ax.grid(True)

    ax2 = ax.twinx()
    l_c, = ax2.plot(th0, cop_0, "o-", color=C_RED, lw=1.6, ms=5, label="COP $\\zeta$ (ohne WRG)")
    l_d, = ax2.plot(th30, cop_30, "s--", color=C_ORANGE, lw=1.4, ms=4.5, label="COP $\\zeta$ (mit WRG 30 s)")
    ax2.set_ylabel("Thermisches Wärmeverhältnis $\\zeta$ (COP)", color=C_RED)
    ax2.tick_params(axis="y", colors=C_RED)
    ax2.set_ylim(0.35, 0.72)
    ax2.yaxis.set_major_formatter(comma_fmt)

    ax.set_title("d) Einfluss von Halbzyklusdauer & Wärmerückgewinnung (Amesim-Studie)", loc="left", fontweight="bold", fontsize=10)
    ax.legend([l_a, l_b, l_c, l_d], [h.get_label() for h in (l_a, l_b, l_c, l_d)],
              fontsize=7.6, loc="lower right", framealpha=0.92)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.955])
    plt.savefig(PNG_FILE, dpi=300)
    print(f"\nAuswertungsdiagramm gespeichert: {PNG_FILE}")


if __name__ == "__main__":
    main()
