# -*- coding: utf-8 -*-
"""
Simcenter Amesim 2404 – Modellgenerator für eine 2-Adsorber-Adsorptionskältemaschine
Arbeitsstoffpaar: Wasser (R718) / Silicagel (Modellisotherme nach Kap. 10, Kältetechnik)

Aufbau:
- Reale thermohydraulische Wasserkreisläufe (libthh, Reinstwasser TFFD3_PURE_WATER)
  für Adsorber 1, Adsorber 2, Verflüssiger und Verdampfer mit Wärmeübertragerrohren
  (TFPHE00), Wasseraustrittssensoren (TFTS10) und Druckrandbedingungen (TFPTS).
- Reale thermische Massen und Wärmestromsensoren (libth: THC100, THHC0, THTS0, THPOT0).
- Modulare Superkomponenten (libsig + libth):
    * SC_Zyklussteuerung       : 4-Wege-Umschaltung mit optionaler Wärmerückgewinnung (t_HR)
    * SC_Sorption_Ads1 / Ads2  : LDF-Kinetik, Gleichgewichtsisotherme, Dampfklappen-Logik,
                                 Isosterendruck und Sorptionswärme
    * SC_Verfluessiger_Physik  : Sättigungsdruck p_c(T_c) und Kondensationswärme
    * SC_Verdampfer_Physik     : Sättigungsdruck p_0(T_0) und Verdampfungskälte
    * SC_Kennzahlen_KPI        : Momentan- und Zyklusmittelwerte (Q0, QH, QA, Qc, COP, SCP)

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" build_adsorptionskaelteanlage_silicagel.py
"""

import os
import sys
import time
import shutil
import ame_apy as a


from diag_module import build_diag_module, set_diag_params

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_NAME = "Adsorptionskaelteanlage_Silicagel"


# ---------------------------------------------------------------------------
# Hilfsfunktionen für sauberes Routing, Port-Zuordnung und Beschriftung
# ---------------------------------------------------------------------------
_line_counter = 0


def next_line(prefix="ln"):
    global _line_counter
    _line_counter += 1
    return f"{prefix}_{_line_counter}"


def connect(c1, p1, c2, p2, prefix="ln", waypoints=None):
    """Verbindet zwei Ports optional über explizite orthogonale Wegpunkte."""
    lname = next_line(prefix)
    if waypoints:
        a.AMEConnectTwoPortsWithLine(c1, p1, c2, p2, lname, tuple(waypoints))
    else:
        a.AMEConnectTwoPortsWithLine(c1, p1, c2, p2, lname)
    return lname


def connect_ortho(c1, p1, c2, p2, prefix="ln", mode="hv", mid_offset=None):
    """Erzeugt eine saubere horizontale/vertikale Linienführung zwischen zwei Ports."""
    x1, y1 = a.AMEGetPortPosition(c1, p1)
    x2, y2 = a.AMEGetPortPosition(c2, p2)
    if x1 == x2 or y1 == y2:
        return connect(c1, p1, c2, p2, prefix)
    if mode == "hv":
        wp = ((x2, y1),)
    elif mode == "vh":
        wp = ((x1, y2),)
    elif mode == "hvh":
        xm = int(mid_offset) if mid_offset is not None else (x1 + x2) // 2
        wp = ((xm, y1), (xm, y2))
    elif mode == "vhv":
        ym = int(mid_offset) if mid_offset is not None else (y1 + y2) // 2
        wp = ((x1, ym), (x2, ym))
    else:
        wp = None
    return connect(c1, p1, c2, p2, prefix, wp)


def mux_ports(alias):
    """Liefert (out_port, [in_port_1, in_port_2, ...]) eines DYNMUX2 nach Y sortiert."""
    n = a.AMEGetNumberOfPorts(alias)
    pts = [a.AMEGetPortPosition(alias, i) for i in range(n)]
    out_p = max(range(n), key=lambda i: pts[i][0])
    in_ps = sorted([i for i in range(n) if i != out_p], key=lambda i: pts[i][1])
    return out_p, in_ps


def dmux_ports(alias):
    """Liefert (in_port, [out_port_1, out_port_2, ...]) eines DYNDMUX2 nach Y sortiert."""
    n = a.AMEGetNumberOfPorts(alias)
    pts = [a.AMEGetPortPosition(alias, i) for i in range(n)]
    in_p = min(range(n), key=lambda i: pts[i][0])
    out_ps = sorted([i for i in range(n) if i != in_p], key=lambda i: pts[i][1])
    return in_p, out_ps


def add_sink(alias, pos):
    a.AMEAddComponent("signalsink", alias, pos)
    add_title(alias, (pos[0] + 14, pos[1] - 3), size=8, bold=False, color="#1C2833")


def add_title(text, pos, size=14, bold=True, color="#1B4F72"):
    t = a.AMETextInsertItem(text, pos, "ame_text_left")
    weight = 75 if bold else 50
    a.AMETextSetFont(t, "Arial", weight, size, 0, 0, 0)
    a.AMETextSetColor(t, color)
    return t


def find_port_by_name(sc_alias, pname):
    """Findet die Port-Nummer einer Superkomponente anhand ihres Portnamens."""
    for p in range(a.AMEGetNumberOfPorts(sc_alias)):
        if a.AMEGetPortName(sc_alias, p) == pname:
            return p
    raise KeyError(f"Port '{pname}' nicht in Superkomponente '{sc_alias}' gefunden.")


def reroute_external_sc_lines(specs):
    """
    Entfernt die beim Kapseln entstandenen Umweg-Linien und routet alle
    Superkomponenten-Verbindungen sauber orthogonal zwischen den Endpositionen.
    specs: Liste von (old_line_name, c1, p1_or_name, c2, p2_or_name, mode)
    """
    for old_ln, c1, p1, c2, p2, mode in specs:
        i1 = find_port_by_name(c1, p1) if isinstance(p1, str) else p1
        i2 = find_port_by_name(c2, p2) if isinstance(p2, str) else p2
        a.AMERemoveLine(old_ln)
        connect_ortho(c1, i1, c2, i2, prefix="rt", mode=mode)


def name_sc_ports_by_connected_lines(sc_alias, line_to_portname):
    """Benennt Superkomponenten-Ports zuverlässig anhand der angeschlossenen externen Linien."""
    n = a.AMEGetNumberOfPorts(sc_alias)
    for p in range(n):
        try:
            info = a.AMEGetConnectionInfos(sc_alias, p)
        except Exception:
            continue
        # info ist i. d. R. (alias_path, port_idx) oder Liste davon
        candidates = []
        if isinstance(info, (list, tuple)):
            for item in info:
                if isinstance(item, str):
                    candidates.append(item)
                elif isinstance(item, (list, tuple)) and len(item) > 0 and isinstance(item[0], str):
                    candidates.append(item[0])
        elif isinstance(info, str):
            candidates.append(info)
        for cand in candidates:
            if cand in line_to_portname:
                a.AMESetPortName(sc_alias, p, line_to_portname[cand], True)
                break


# ---------------------------------------------------------------------------
# Globale Parameter anlegen
# ---------------------------------------------------------------------------
def setup_global_parameters():
    g1 = a.AMECreateGPGroup("1_Betriebsbedingungen")
    a.AMEAddGlobalParameter("T_hw_in", "Heisswasser-Vorlauftemperatur (Antrieb)", "ame_real_parameter", "85.0", "85.0", "50.0", "110.0", "degC", g1)
    a.AMEAddGlobalParameter("T_cw_in", "Kuehlwasser-Vorlauftemperatur (Rueckkuehlung)", "ame_real_parameter", "27.0", "27.0", "10.0", "45.0", "degC", g1)
    a.AMEAddGlobalParameter("T_chw_in", "Kaltwasser-Vorlauftemperatur (Verdampfer)", "ame_real_parameter", "12.0", "12.0", "6.0", "25.0", "degC", g1)
    a.AMEAddGlobalParameter("m_hw", "Heisswasser-Massenstrom", "ame_real_parameter", "1.0", "1.0", "0.1", "5.0", "kg/s", g1)
    a.AMEAddGlobalParameter("m_cw_ads", "Kuehlwasser-Massenstrom Adsorber", "ame_real_parameter", "1.2", "1.2", "0.1", "5.0", "kg/s", g1)
    a.AMEAddGlobalParameter("m_cw_cond", "Kuehlwasser-Massenstrom Verfluessiger", "ame_real_parameter", "1.2", "1.2", "0.1", "5.0", "kg/s", g1)
    a.AMEAddGlobalParameter("m_chw", "Kaltwasser-Massenstrom Verdampfer", "ame_real_parameter", "0.65", "0.65", "0.1", "5.0", "kg/s", g1)

    g2 = a.AMECreateGPGroup("2_Zyklussteuerung")
    a.AMEAddGlobalParameter("t_half", "Halbzyklusdauer (Standard 420 s = 7 min)", "ame_real_parameter", "420.0", "420.0", "60.0", "1800.0", "s", g2)
    a.AMEAddGlobalParameter("t_HR", "Waermerueckgewinnungsdauer je Halbzyklus (0 = aus)", "ame_real_parameter", "0.0", "0.0", "0.0", "120.0", "s", g2)
    a.AMEAddGlobalParameter("tau_valve", "Umschaltzeitkonstante 4-Wege-Ventile", "ame_real_parameter", "3.0", "3.0", "0.5", "30.0", "s", g2)

    g3 = a.AMECreateGPGroup("3_Adsorber_Silicagel")
    a.AMEAddGlobalParameter("m_ads", "Masse trockenes Silicagel je Adsorber", "ame_real_parameter", "40.0", "40.0", "5.0", "500.0", "kg", g3)
    a.AMEAddGlobalParameter("c_ads", "Spez. Waermekapazitaet Silicagel", "ame_real_parameter", "920.0", "920.0", "500.0", "1500.0", "J/kg/K", g3)
    a.AMEAddGlobalParameter("m_hx", "Masse Metall-Waermeuebertrager je Adsorber", "ame_real_parameter", "25.0", "25.0", "1.0", "500.0", "kg", g3)
    a.AMEAddGlobalParameter("c_hx", "Spez. Waermekapazitaet Waermeuebertrager (Al)", "ame_real_parameter", "900.0", "900.0", "300.0", "1200.0", "J/kg/K", g3)
    a.AMEAddGlobalParameter("dh_ads", "Isostere Adsorptionsenthalpie (2800 kJ/kg)", "ame_real_parameter", "2800000.0", "2800000.0", "2200000.0", "3600000.0", "J/kg", g3)
    a.AMEAddGlobalParameter("X0_iso", "Modellisotherme Faktor X0 (X = X0 * phi^n)", "ame_real_parameter", "0.45", "0.45", "0.1", "1.0", "null", g3)
    a.AMEAddGlobalParameter("n_iso", "Modellisotherme Exponent n", "ame_real_parameter", "0.90", "0.90", "0.3", "1.5", "null", g3)
    a.AMEAddGlobalParameter("k0_ldf", "LDF-Stoffuebergangsfaktor k0 = 15*Ds0/Rp^2", "ame_real_parameter", "200000.0", "200000.0", "5000.0", "2000000.0", "1/s", g3)
    a.AMEAddGlobalParameter("Ea_R", "Aktivierungsenergie Ea/R (Silicagel/H2O)", "ame_real_parameter", "5051.7", "5051.7", "3000.0", "7000.0", "K", g3)

    g4 = a.AMECreateGPGroup("4_Waermeuebertrager")
    a.AMEAddGlobalParameter("UA_bed", "Waermedurchgangswert Adsorber-WUe (bei A=1 m^2)", "ame_real_parameter", "3500.0", "3500.0", "500.0", "20000.0", "W/K", g4)
    a.AMEAddGlobalParameter("UA_cond", "Waermedurchgangswert Verfluessiger-WUe", "ame_real_parameter", "4500.0", "4500.0", "500.0", "20000.0", "W/K", g4)
    a.AMEAddGlobalParameter("UA_evap", "Waermedurchgangswert Verdampfer-WUe", "ame_real_parameter", "3800.0", "3800.0", "500.0", "20000.0", "W/K", g4)
    a.AMEAddGlobalParameter("C_cond", "Thermische Kapazitaet Verfluessiger", "ame_real_parameter", "20000.0", "20000.0", "2000.0", "200000.0", "J/degC", g4)
    a.AMEAddGlobalParameter("C_evap", "Thermische Kapazitaet Verdampfer (inkl. Sumpf)", "ame_real_parameter", "45000.0", "45000.0", "5000.0", "300000.0", "J/degC", g4)
    a.AMEAddGlobalParameter("V_hx_bed", "Wasservolumen im Adsorber-WUe", "ame_real_parameter", "3.0", "3.0", "0.5", "30.0", "L", g4)
    a.AMEAddGlobalParameter("V_hx_cond", "Wasservolumen im Verfluessiger-WUe", "ame_real_parameter", "2.0", "2.0", "0.5", "30.0", "L", g4)
    a.AMEAddGlobalParameter("V_hx_evap", "Wasservolumen im Verdampfer-WUe", "ame_real_parameter", "2.5", "2.5", "0.5", "30.0", "L", g4)

    g5 = a.AMECreateGPGroup("5_Anfangswerte")
    a.AMEAddGlobalParameter("T_ads1_init", "Anfangstemperatur Adsorber 1 (kalt/beladen)", "ame_real_parameter", "30.0", "30.0", "15.0", "95.0", "degC", g5)
    a.AMEAddGlobalParameter("X_ads1_init", "Anfangsbeladung Adsorber 1", "ame_real_parameter", "0.100", "0.100", "0.01", "0.35", "null", g5)
    a.AMEAddGlobalParameter("T_ads2_init", "Anfangstemperatur Adsorber 2 (heiss/trocken)", "ame_real_parameter", "80.0", "80.0", "15.0", "95.0", "degC", g5)
    a.AMEAddGlobalParameter("X_ads2_init", "Anfangsbeladung Adsorber 2", "ame_real_parameter", "0.055", "0.055", "0.01", "0.35", "null", g5)
    a.AMEAddGlobalParameter("T_cond_init", "Anfangstemperatur Verfluessiger", "ame_real_parameter", "29.0", "29.0", "15.0", "50.0", "degC", g5)
    a.AMEAddGlobalParameter("T_evap_init", "Anfangstemperatur Verdampfer", "ame_real_parameter", "6.0", "6.0", "1.0", "25.0", "degC", g5)


# ---------------------------------------------------------------------------
# Hilfsfunktion: Thermohydraulischer Wärmeübertrager-Strang + Thermische Masse
# ---------------------------------------------------------------------------
def build_hx_unit(prefix, x0, y0, ua_gp, vol_gp, c_expr, t_init_gp,
                  q_gain="-1", pipe_below_mass=False):
    """
    Erzeugt eine physikalische Wärmeübertrager-Einheit:
      Wasser-Einlass (TFMPT0) -> Wärmeübertragerrohr (TFPHE00) -> T-Sensor (TFTS10)
      -> Rohr-Widerstand (TF230) -> Drucksenke (TFPTS)
    und gekoppelt über Wärmestromsensor (THPOT0) an thermische Masse (THC100)
    mit Temperatursensor (THTS0) und Sorptions-/Phasenwechsel-Wärmequelle (THHC0).

    Rückgabe: dict mit allen Komponenten-Aliasen und wichtigen Port-Nummern.
    """
    src = f"{prefix}_Wasser_Ein"
    hx = f"{prefix}_WUe"
    ts_w = f"{prefix}_T_Wasser_Aus"
    res = f"{prefix}_Widerstand"
    sink = f"{prefix}_Wasser_Aus"
    qsens = f"{prefix}_Q_Sensor"
    mass = f"{prefix}_Masse"
    t_m = f"{prefix}_T_Sensor"
    q_ref = f"{prefix}_Q_Kaeltemittel"
    q_z = f"{prefix}_Q_Verlust"

    # Y-Layout: entweder Wasser oben / Masse unten (Standard) oder Masse oben / Wasser unten (Verdampfer)
    y_w = y0 + (120 if pipe_below_mass else 0)
    y_q = y0 + (60 if pipe_below_mass else 65)
    y_m = y0 + (0 if pipe_below_mass else 135)

    # 1. Wasser-Quelle TFMPT0 (rotiert +90° CW -> Auslass Port 3 rechts, Eingänge 0,1,2 links)
    a.AMEAddComponent("thf_modulated_mpt_source", src, (x0, y_w))
    a.AMEChangeSubmodel(src, "TFMPT0", "$AME/libthh/submodels")
    a.AMERotateComponent(src, 1)

    # 2. Wärmeübertragerrohr TFPHE00 (horizontal ausgerichtet auf y_w + 24)
    a.AMEAddComponent("thf_pipe_heat", hx, (x0 + 130, y_w + (12 if pipe_below_mass else 18)))
    a.AMEChangeSubmodel(hx, "TFPHE00", "$AME/libthh/submodels")
    if not pipe_below_mass:
        # 180° drehen: p0 links, p1 unten, p2 rechts
        a.AMERotateComponent(hx, 2)

    # 3. Wasseraustritt-Temperatursensor TFTS10 (p0 links, p2 rechts, p1 unten; y_w + 12 -> Ports auf y_w + 24)
    a.AMEAddComponent("thf_temperature_sensor", ts_w, (x0 + 235, y_w + 12))
    a.AMEChangeSubmodel(ts_w, "TFTS10", "$AME/libthh/submodels")
    a.AMERotateComponent(ts_w, 2)

    # 4. Hydraulischer Widerstand TF230 (180° drehen: p0 links, p1 rechts; y_w + 15 -> Ports auf y_w + 24)
    a.AMEAddComponent("hrexpcont", res, (x0 + 325, y_w + 15))
    a.AMEChangeSubmodel(res, "TF230", "$AME/libthh/submodels")
    a.AMERotateComponent(res, 2)

    # 5. Drucksenke TFPTS (rot=3 -> p0 zeigt nach links; y_w + 12 -> Port auf y_w + 24)
    a.AMEAddComponent("thf_pressure_source", sink, (x0 + 415, y_w + 12))
    a.AMEChangeSubmodel(sink, "TFPTS", "$AME/libthh/submodels")
    a.AMERotateComponent(sink, 3)

    # 6. Thermischer Wärmestromsensor THPOT0 (p0 an hx, p2 an mass, p1 Signal rechts)
    a.AMEAddComponent("powersensor_thermal", qsens, (x0 + 130, y_q))
    a.AMEChangeSubmodel(qsens, "THPOT0", "$AME/libth/submodels")
    if not pipe_below_mass:
        a.AMERotateComponent(qsens, 3)
        a.AMEFlipComponent(qsens)
    else:
        a.AMERotateComponent(qsens, 1)

    # 7. Thermische Kapazität THC100 (4 Ports: p0 unten, p1 rechts, p2 oben, p3 links)
    a.AMEAddComponent("th_c", mass, (x0 + 124, y_m))
    a.AMEChangeSubmodel(mass, "THC100", "$AME/libth/submodels")

    # 8. Temperatur-Sensor THTS0 (rechts an Masse p1: rot=1 -> p0 links an Masse, p1 rechts Signal)
    a.AMEAddComponent("temperaturesensor", t_m, (x0 + 220, y_m + 6))
    a.AMEChangeSubmodel(t_m, "THTS0", "$AME/libth/submodels")
    a.AMERotateComponent(t_m, 1)

    # 9. Kältemittel-/Sorptions-Wärmequelle THHC0 (links an Masse p3: rot=1 -> p0 links Signal, p1 rechts thermisch)
    a.AMEAddComponent("th_heat_flow_converter", q_ref, (x0 + 35, y_m + 6))
    a.AMEChangeSubmodel(q_ref, "THHC0", "$AME/libth/submodels")
    a.AMERotateComponent(q_ref, 1)

    # 10. Ungenutzter 4. Port der Masse (0 W adiabat / optional Verlust)
    y_z = y_m - 60 if pipe_below_mass else y_m + 65
    a.AMEAddComponent("th_heat_flow_source", q_z, (x0 + 130, y_z))
    a.AMEChangeSubmodel(q_z, "THHS0", "$AME/libth/submodels")
    if not pipe_below_mass:
        # p0 oben an mass p0 (unten)
        pass
    else:
        a.AMERotateComponent(q_z, 2)  # p0 unten an mass p2 (oben)

    # Verbindungen innerhalb der HX-Einheit
    hx_in_port = 0 if not pipe_below_mass else 2
    hx_out_port = 2 if not pipe_below_mass else 0
    connect_ortho(src, 3, hx, hx_in_port, f"{prefix}_w1")
    connect_ortho(hx, hx_out_port, ts_w, 0, f"{prefix}_w2")
    connect_ortho(ts_w, 2, res, 0, f"{prefix}_w3")
    connect_ortho(res, 1, sink, 0, f"{prefix}_w4")

    mass_hx_port = 2 if not pipe_below_mass else 0
    mass_z_port = 0 if not pipe_below_mass else 2
    connect_ortho(hx, 1, qsens, 0, f"{prefix}_th1")
    connect_ortho(qsens, 2, mass, mass_hx_port, f"{prefix}_th2")
    connect_ortho(mass, 1, t_m, 0, f"{prefix}_th3")
    connect_ortho(q_ref, 1, mass, 3, f"{prefix}_th4")
    connect_ortho(q_z, 0, mass, mass_z_port, f"{prefix}_th5")

    return {
        "src": src, "hx": hx, "ts_w": ts_w, "res": res, "sink": sink,
        "qsens": qsens, "mass": mass, "t_m": t_m, "q_ref": q_ref, "q_z": q_z,
        "ua_gp": ua_gp, "vol_gp": vol_gp, "c_expr": c_expr,
        "t_init_gp": t_init_gp, "q_gain": q_gain,
    }


def set_hx_params(u):
    """Setzt alle Parameter einer HX-Einheit (nach PremierSubmodel)."""
    a.AMESetParameterValue(f"calcType@{u['hx']}", "2")
    a.AMESetParameterValue(f"cearea@{u['hx']}", "1e6")  # 1.0 m^2 -> hconvImposed == UA [W/K]
    a.AMESetParameterValue(f"hconvImposed@{u['hx']}", u["ua_gp"])
    a.AMESetParameterValue(f"vol@{u['hx']}", u["vol_gp"])
    a.AMESetParameterValue(f"p1@{u['hx']}", "2.0")
    a.AMESetParameterValue(f"t1@{u['hx']}", u["t_init_gp"])

    # Große Durchmesser im Widerstand -> minimaler Druckverlust (~0.01 bar), kein numerisches Steifheitsproblem
    a.AMESetParameterValue(f"diam1@{u['res']}", "25.0")
    a.AMESetParameterValue(f"diam2@{u['res']}", "28.0")

    a.AMESetParameterValue(f"p1@{u['sink']}", "2.0")
    a.AMESetParameterValue(f"t1@{u['sink']}", u["t_init_gp"])

    a.AMESetParameterValue(f"gainp@{u['qsens']}", u["q_gain"])
    a.AMESetParameterValue(f"thermCapa@{u['mass']}", u["c_expr"])
    a.AMESetParameterValue(f"t1@{u['mass']}", u["t_init_gp"])


# ---------------------------------------------------------------------------
# Superkomponente: Adsorber-Sorptionsphysik (LDF + Isotherme + Dampfklappen)
# ---------------------------------------------------------------------------
def build_sorption_module(tag, x0, y0, x_init_gp):
    """
    Erzeugt die Komponenten für die Sorptionsphysik eines Adsorbers:
      Eingänge (mux in_ps[0..4]): x1=T_bed, x2=X_bed (intern), x3=p_evap, x4=p_cond, x5=T_evap
      Ausgänge (dmux out_ps[0..5]): f1=dX_dt (intern), f2=m_ads_dot, f3=m_des_dot,
                                     f4=Q_sorp, f5=p_chamber, f6=H_des_dot
    Externe Schnittstellen:
      In:  T_bed (mux p_in0), p_evap (mux p_in2), p_cond (mux p_in3), T_evap (mux p_in4)
      Out: X_bed (sp_X p0), p_chamber (dmux out4), m_ads_dot (dmux out1),
           m_des_dot (dmux out2), H_des_dot (dmux out5), Q_sorp (dmux out3)
    """
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    integ = f"{tag}_int_X"
    sp_x = f"{tag}_sp_X"

    a.AMEAddDynamicComponent("dynamic_mux2", mux, "5,1,1,1", (x0, y0))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "5,6,6", (x0 + 110, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "6,1,1,1", (x0 + 230, y0))
    a.AMEAddComponent("integrator", integ, (x0 + 110, y0 - 75))
    a.AMERotateComponent(integ, 2)  # Eingabe rechts (von dmux), Ausgabe links (zu sp_X)
    a.AMEAddComponent("splitter2p", sp_x, (x0 + 20, y0 - 75))
    a.AMERotateComponent(sp_x, 2)

    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)

    l1 = connect(mux, m_out, fn, 1, f"{tag}_i")
    l2 = connect(fn, 0, dmux, d_in, f"{tag}_i")
    l3 = connect_ortho(dmux, d_outs[0], integ, 1, f"{tag}_i", mode="vh")
    l4 = connect(integ, 0, sp_x, 2, f"{tag}_i")
    l5 = connect_ortho(sp_x, 1, mux, m_ins[1], f"{tag}_i", mode="vh")

    internals = [mux, fn, dmux, integ, sp_x, l1, l2, l3, l4, l5]
    return {
        "tag": tag, "fn": fn, "integ": integ, "x_init_gp": x_init_gp,
        "internals": internals,
        "in_T_bed": (mux, m_ins[0]),
        "in_p_evap": (mux, m_ins[2]),
        "in_p_cond": (mux, m_ins[3]),
        "in_T_evap": (mux, m_ins[4]),
        "out_X": (sp_x, 0),
        "out_m_ads": (dmux, d_outs[1]),
        "out_m_des": (dmux, d_outs[2]),
        "out_Q_sorp": (dmux, d_outs[3]),
        "out_p_ch": (dmux, d_outs[4]),
        "out_H_des": (dmux, d_outs[5]),
    }


def set_sorption_params(m):
    fn = m["fn"]
    integ = m["integ"]

    # Parameter des DYNFUNC00 an Globale Parameter binden
    a.AMESetParameterValue(f"p1@{fn}", "m_ads")
    a.AMESetParameterValue(f"p2@{fn}", "dh_ads")
    a.AMESetParameterValue(f"p3@{fn}", "X0_iso")
    a.AMESetParameterValue(f"p4@{fn}", "n_iso")
    a.AMESetParameterValue(f"p5@{fn}", "k0_ldf")
    a.AMESetParameterValue(f"p6@{fn}", "Ea_R")

    # Gemeinsame physikalische Teilausdrücke:
    # x1 = T_bed [°C], x2 = X [kg/kg], x3 = p_evap [mbar], x4 = p_cond [mbar], x5 = T_evap [°C]
    ps = "exp(18.89578 - 3999.26/(234.0437 + x1))"
    kldf = "(p5*exp(-p6/(x1 + 273.15)))"
    x_ads = f"(p3*((x3/({ps}))^p4))"
    x_des = f"(p3*((x4/({ps}))^p4))"
    # Glatte positive Rampe pos(u) = 0.5*(u + sqrt(u^2 + 1e-12)) -> C^infty, exakt auf 1e-6
    u_ads = f"({x_ads} - x2)"
    u_des = f"(x2 - {x_des})"
    dX_ads = f"({kldf}*0.5*({u_ads} + sqrt(({u_ads})^2 + 1e-12)))"
    dX_des = f"({kldf}*0.5*({u_des} + sqrt(({u_des})^2 + 1e-12)))"

    # Gleichgewichtsdruck des Bettes p_bed(T, X) geklemmt auf [p_evap, p_cond] -> Kammerdruck
    p_bed = f"(({ps})*((0.5*(x2 + 1e-5 + sqrt((x2 - 1e-5)^2 + 1e-12)))/p3)^(1.0/p4))"
    p_lo = f"(0.5*({p_bed} + x3 + sqrt(({p_bed} - x3)^2 + 1e-6)))"
    p_ch = f"(0.5*({p_lo} + x4 - sqrt(({p_lo} - x4)^2 + 1e-6)))"

    # f1: dX/dt [1/s]
    a.AMESetParameterValue(f"fstr1@{fn}", f"{dX_ads} - {dX_des}")
    # f2: m_ads_dot [kg/s] (Dampf vom Verdampfer)
    a.AMESetParameterValue(f"fstr2@{fn}", f"p1*{dX_ads}")
    # f3: m_des_dot [kg/s] (Dampf zum Verflüssiger)
    a.AMESetParameterValue(f"fstr3@{fn}", f"p1*{dX_des}")
    # f4: Q_sorp [W] (positiv = Wärmefreisetzung im Bett bei Adsorption; negativ = Desorptionswärme inkl. Dampfüberhitzung)
    a.AMESetParameterValue(f"fstr4@{fn}", f"p1*{dX_ads}*p2 - p1*{dX_des}*(p2 + 1860.0*(x1 - x5))")
    # f5: p_chamber [mbar] (Kammerdruck für Isosterendiagramm)
    a.AMESetParameterValue(f"fstr5@{fn}", p_ch)
    # f6: H_des_dot [W] (Enthalpiestrom des ausgetriebenen Dampfes zum Verflüssiger)
    a.AMESetParameterValue(f"fstr6@{fn}", f"p1*{dX_des}*(2501000.0 + 1860.0*x1)")

    # Integrator für Beladung X
    a.AMESetParameterValue(f"smin@{integ}", "0.001")
    a.AMESetParameterValue(f"smax@{integ}", "0.45")
    a.AMESetParameterValue(f"output@{integ}", m["x_init_gp"])


# ---------------------------------------------------------------------------
# Superkomponente: Zyklussteuerung & 4-Wege-Umschaltung inkl. WRG
# ---------------------------------------------------------------------------
def build_controller_module(x0, y0):
    tag = "ctrl"
    clk = f"{tag}_clk"
    sp_c = f"{tag}_sp_clk"
    mod_f = f"{tag}_mod_full"
    mod_h = f"{tag}_mod_half"
    c_th = f"{tag}_c_thalf"
    c_hr = f"{tag}_c_tHR"
    cmp_h1 = f"{tag}_cmp_h1"
    cmp_hr = f"{tag}_cmp_hr"
    lag_o1 = f"{tag}_lag_out1"
    lag_o2 = f"{tag}_lag_out2"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    lag_t1 = f"{tag}_lag_T1"
    lag_t2 = f"{tag}_lag_T2"

    a.AMEAddComponent("clock", clk, (x0, y0))
    a.AMEAddComponent("splitter2p", sp_c, (x0 + 60, y0))
    a.AMEAddComponent("modulo", mod_f, (x0 + 115, y0 - 40))
    a.AMEAddComponent("modulo", mod_h, (x0 + 115, y0 + 30))
    a.AMEAddComponent("constant", c_th, (x0 + 115, y0 - 95))
    a.AMEAddComponent("constant", c_hr, (x0 + 115, y0 + 85))
    a.AMEAddComponent("comparison", cmp_h1, (x0 + 195, y0 - 55))
    a.AMEAddComponent("comparison", cmp_hr, (x0 + 195, y0 + 25))
    a.AMEAddComponent("firstorderlag", lag_o1, (x0 + 195, y0 + 110))
    a.AMEAddComponent("firstorderlag", lag_o2, (x0 + 195, y0 + 155))

    a.AMEAddDynamicComponent("dynamic_mux2", mux, "4,1,1,1", (x0 + 285, y0 + 20))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "4,5,4", (x0 + 365, y0 + 30))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "5,1,1,1", (x0 + 455, y0 + 10))
    a.AMEAddComponent("firstorderlag", lag_t1, (x0 + 530, y0 - 15))
    a.AMEAddComponent("firstorderlag", lag_t2, (x0 + 530, y0 + 55))

    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)

    ls = []
    ls.append(connect(clk, 0, sp_c, 2, tag))
    ls.append(connect_ortho(sp_c, 1, mod_f, 1, tag))
    ls.append(connect_ortho(sp_c, 0, mod_h, 1, tag))
    ls.append(connect_ortho(mod_f, 0, cmp_h1, 2, tag))   # x = tau_full
    ls.append(connect_ortho(c_th, 0, cmp_h1, 0, tag))    # y = t_half
    ls.append(connect_ortho(mod_h, 0, cmp_hr, 2, tag))   # x = tau_half
    ls.append(connect_ortho(c_hr, 0, cmp_hr, 0, tag))    # y = t_HR

    ls.append(connect_ortho(cmp_h1, 1, mux, m_ins[0], tag))
    ls.append(connect_ortho(cmp_hr, 1, mux, m_ins[1], tag))
    ls.append(connect_ortho(lag_o1, 0, mux, m_ins[2], tag))
    ls.append(connect_ortho(lag_o2, 0, mux, m_ins[3], tag))
    ls.append(connect(mux, m_out, fn, 1, tag))
    ls.append(connect(fn, 0, dmux, d_in, tag))
    ls.append(connect_ortho(dmux, d_outs[0], lag_t1, 1, tag))
    ls.append(connect_ortho(dmux, d_outs[2], lag_t2, 1, tag))

    internals = [
        clk, sp_c, mod_f, mod_h, c_th, c_hr, cmp_h1, cmp_hr,
        lag_o1, lag_o2, mux, fn, dmux, lag_t1, lag_t2,
    ] + ls

    return {
        "internals": internals,
        "mod_f": mod_f, "mod_h": mod_h, "c_th": c_th, "c_hr": c_hr,
        "cmp_h1": cmp_h1, "cmp_hr": cmp_hr,
        "lag_o1": lag_o1, "lag_o2": lag_o2, "lag_t1": lag_t1, "lag_t2": lag_t2,
        "fn": fn,
        "in_Tw1_out": (lag_o1, 1),
        "in_Tw2_out": (lag_o2, 1),
        "out_Tw1_in": (lag_t1, 0),
        "out_mw1": (dmux, d_outs[1]),
        "out_Tw2_in": (lag_t2, 0),
        "out_mw2": (dmux, d_outs[3]),
        "out_mode": (dmux, d_outs[4]),
    }


def set_controller_params(c):
    a.AMESetParameterValue(f"tetmin@{c['mod_f']}", "0")
    a.AMESetParameterValue(f"tetmax@{c['mod_f']}", "2*t_half")
    a.AMESetParameterValue(f"tetmin@{c['mod_h']}", "0")
    a.AMESetParameterValue(f"tetmax@{c['mod_h']}", "t_half")
    a.AMESetParameterValue(f"k@{c['c_th']}", "t_half")
    a.AMESetParameterValue(f"k@{c['c_hr']}", "t_HR")
    # operator = 3: 'x less than y' -> h1 = 1 für tau_full < t_half; hr = 1 für tau_half < t_HR
    a.AMESetParameterValue(f"operator@{c['cmp_h1']}", "3")
    a.AMESetParameterValue(f"operator@{c['cmp_hr']}", "3")

    # Filter für Wasserrückführung (WRG) und Ventil-Stellzeit (initMode=2 -> 'auto' = Anfangseingangswert)
    for lg in (c["lag_o1"], c["lag_o2"]):
        a.AMESetParameterValue(f"tau@{lg}", "2.0")
        a.AMESetParameterValue(f"initMode@{lg}", "2")
    for lg in (c["lag_t1"], c["lag_t2"]):
        a.AMESetParameterValue(f"tau@{lg}", "tau_valve")
        a.AMESetParameterValue(f"initMode@{lg}", "2")

    fn = c["fn"]
    # x1 = h1 (0/1), x2 = hr (0/1), x3 = T_w1_out, x4 = T_w2_out
    # p1 = T_hw_in, p2 = T_cw_in, p3 = m_hw, p4 = m_cw_ads
    a.AMESetParameterValue(f"p1@{fn}", "T_hw_in")
    a.AMESetParameterValue(f"p2@{fn}", "T_cw_in")
    a.AMESetParameterValue(f"p3@{fn}", "m_hw")
    a.AMESetParameterValue(f"p4@{fn}", "m_cw_ads")

    a.AMESetParameterValue(f"fstr1@{fn}", "x2*x4 + (1.0 - x2)*(x1*p1 + (1.0 - x1)*p2)")   # T_w1_in
    a.AMESetParameterValue(f"fstr2@{fn}", "x2*p3 + (1.0 - x2)*(x1*p3 + (1.0 - x1)*p4)")   # m_w1
    a.AMESetParameterValue(f"fstr3@{fn}", "x2*x3 + (1.0 - x2)*((1.0 - x1)*p1 + x1*p2)")   # T_w2_in
    a.AMESetParameterValue(f"fstr4@{fn}", "x2*p3 + (1.0 - x2)*((1.0 - x1)*p3 + x1*p4)")   # m_w2
    a.AMESetParameterValue(f"fstr5@{fn}", "(1.0 - x2)*(2.0*x1 - 1.0)")                    # mode (+1 / 0 / -1)


# ---------------------------------------------------------------------------
# Superkomponente: Verflüssiger-Physik & Verdampfer-Physik
# ---------------------------------------------------------------------------
def build_condenser_physics(x0, y0):
    tag = "cph"
    sp_t = f"{tag}_sp_Tc"
    ps_fn = f"{tag}_ps_fn"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    a.AMEAddComponent("splitter2p", sp_t, (x0 - 55, y0 - 20))
    # Separater Block für p_c = p_s(T_c), damit keine algebraische Schleife mit m_des entsteht!
    a.AMEAddDynamicComponent("dynamic_expressions2", ps_fn, "1,1,2", (x0 + 95, y0 - 50))
    a.AMEAddDynamicComponent("dynamic_mux2", mux, "5,1,1,1", (x0, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "5,2,2", (x0 + 95, y0 + 20))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "2,1,1,1", (x0 + 195, y0 + 15))
    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)
    l0 = connect_ortho(sp_t, 1, ps_fn, 1, tag)
    l1 = connect_ortho(sp_t, 0, mux, m_ins[0], tag)
    l2 = connect(mux, m_out, fn, 1, tag)
    l3 = connect(fn, 0, dmux, d_in, tag)
    return {
        "internals": [sp_t, ps_fn, mux, fn, dmux, l0, l1, l2, l3],
        "ps_fn": ps_fn, "fn": fn,
        "in_Tc": (sp_t, 2),
        "in_md1": (mux, m_ins[1]),
        "in_md2": (mux, m_ins[2]),
        "in_Hd1": (mux, m_ins[3]),
        "in_Hd2": (mux, m_ins[4]),
        "out_pc": (ps_fn, 0),
        "out_md_tot": (dmux, d_outs[0]),
        "out_Q_cond": (dmux, d_outs[1]),
    }


def set_condenser_physics_params(cp):
    ps_fn, fn = cp["ps_fn"], cp["fn"]
    a.AMESetParameterValue(f"fstr@{ps_fn}", "exp(18.89578 - 3999.26/(234.0437 + x1))")
    # x1 = T_c, x2 = m_des_1, x3 = m_des_2, x4 = H_des_1, x5 = H_des_2
    a.AMESetParameterValue(f"p1@{fn}", "4186.0")
    a.AMESetParameterValue(f"fstr1@{fn}", "x2 + x3")
    a.AMESetParameterValue(f"fstr2@{fn}", "(x4 + x5) - (x2 + x3)*p1*x1")


def build_evaporator_physics(x0, y0):
    tag = "eph"
    sp_t = f"{tag}_sp_T0"
    ps_fn = f"{tag}_ps_fn"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    a.AMEAddComponent("splitter2p", sp_t, (x0 - 55, y0 - 20))
    # Separater Block für p_0 = p_s(T_0), damit keine algebraische Schleife mit m_ads entsteht!
    a.AMEAddDynamicComponent("dynamic_expressions2", ps_fn, "1,1,2", (x0 + 95, y0 - 50))
    a.AMEAddDynamicComponent("dynamic_mux2", mux, "4,1,1,1", (x0, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "4,2,2", (x0 + 95, y0 + 20))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "2,1,1,1", (x0 + 195, y0 + 15))
    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)
    l0 = connect_ortho(sp_t, 1, ps_fn, 1, tag)
    l1 = connect_ortho(sp_t, 0, mux, m_ins[0], tag)
    l2 = connect(mux, m_out, fn, 1, tag)
    l3 = connect(fn, 0, dmux, d_in, tag)
    return {
        "internals": [sp_t, ps_fn, mux, fn, dmux, l0, l1, l2, l3],
        "ps_fn": ps_fn, "fn": fn,
        "in_T0": (sp_t, 2),
        "in_Tc": (mux, m_ins[1]),
        "in_ma1": (mux, m_ins[2]),
        "in_ma2": (mux, m_ins[3]),
        "out_p0": (ps_fn, 0),
        "out_ma_tot": (dmux, d_outs[0]),
        "out_Q_evap": (dmux, d_outs[1]),
    }


def set_evaporator_physics_params(ep):
    ps_fn, fn = ep["ps_fn"], ep["fn"]
    a.AMESetParameterValue(f"fstr@{ps_fn}", "exp(18.89578 - 3999.26/(234.0437 + x1))")
    # x1 = T_0, x2 = T_c, x3 = m_ads_1, x4 = m_ads_2
    a.AMESetParameterValue(f"p1@{fn}", "2501000.0")
    a.AMESetParameterValue(f"fstr1@{fn}", "x3 + x4")
    # Negativ = Wärmeentzug aus Verdampfer-Masse (Verdampfungskälte)
    a.AMESetParameterValue(f"fstr2@{fn}", "-(x3 + x4)*(p1 + 1860.0*x1 - 4186.0*x2)")


# ---------------------------------------------------------------------------
# Superkomponente: Kennzahlen & Energiebilanz (KPIs)
# ---------------------------------------------------------------------------
def build_kpi_module(x0, y0):
    tag = "kpi"
    mux1 = f"{tag}_mux1"
    fn1 = f"{tag}_fn1"
    dmux1 = f"{tag}_dmux1"
    sp_q0i = f"{tag}_sp_q0i"
    sp_qhi = f"{tag}_sp_qhi"
    ma_q0 = f"{tag}_mavg_Q0"
    ma_qh = f"{tag}_mavg_QH"
    ma_qa = f"{tag}_mavg_QA"
    ma_qc = f"{tag}_mavg_Qc"
    sp_q0a = f"{tag}_sp_q0a"
    sp_qha = f"{tag}_sp_qha"
    mux2 = f"{tag}_mux2"
    fn2 = f"{tag}_fn2"
    dmux2 = f"{tag}_dmux2"

    a.AMEAddDynamicComponent("dynamic_mux2", mux1, "5,1,1,1", (x0, y0))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn1, "5,4,2", (x0 + 85, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux1, "4,1,1,1", (x0 + 175, y0))
    a.AMEAddComponent("splitter2p", sp_q0i, (x0 + 255, y0 - 45))
    a.AMEAddComponent("splitter2p", sp_qhi, (x0 + 255, y0 + 10))
    a.AMEAddComponent("cmovingavg", ma_q0, (x0 + 325, y0 - 45))
    a.AMEAddComponent("cmovingavg", ma_qh, (x0 + 325, y0 + 10))
    a.AMEAddComponent("cmovingavg", ma_qa, (x0 + 325, y0 + 65))
    a.AMEAddComponent("cmovingavg", ma_qc, (x0 + 325, y0 + 120))
    a.AMEAddComponent("splitter2p", sp_q0a, (x0 + 405, y0 - 45))
    a.AMEAddComponent("splitter2p", sp_qha, (x0 + 405, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_mux2", mux2, "4,1,1,1", (x0 + 475, y0 + 20))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn2, "4,4,2", (x0 + 555, y0 + 30))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux2, "4,1,1,1", (x0 + 645, y0 + 20))

    m1_o, m1_i = mux_ports(mux1)
    d1_i, d1_o = dmux_ports(dmux1)
    m2_o, m2_i = mux_ports(mux2)
    d2_i, d2_o = dmux_ports(dmux2)

    ls = []
    ls.append(connect(mux1, m1_o, fn1, 1, tag))
    ls.append(connect(fn1, 0, dmux1, d1_i, tag))
    ls.append(connect_ortho(dmux1, d1_o[0], sp_q0i, 2, tag))
    ls.append(connect_ortho(dmux1, d1_o[1], sp_qhi, 2, tag))
    ls.append(connect_ortho(sp_q0i, 0, ma_q0, 1, tag))
    ls.append(connect_ortho(sp_qhi, 0, ma_qh, 1, tag))
    ls.append(connect_ortho(dmux1, d1_o[2], ma_qa, 1, tag))
    ls.append(connect_ortho(dmux1, d1_o[3], ma_qc, 1, tag))
    ls.append(connect(ma_q0, 0, sp_q0a, 2, tag))
    ls.append(connect(ma_qh, 0, sp_qha, 2, tag))
    ls.append(connect_ortho(sp_q0a, 0, mux2, m2_i[0], tag))
    ls.append(connect_ortho(sp_qha, 0, mux2, m2_i[1], tag))
    ls.append(connect_ortho(ma_qa, 0, mux2, m2_i[2], tag))
    ls.append(connect_ortho(ma_qc, 0, mux2, m2_i[3], tag))
    ls.append(connect(mux2, m2_o, fn2, 1, tag))
    ls.append(connect(fn2, 0, dmux2, d2_i, tag))

    internals = [
        mux1, fn1, dmux1, sp_q0i, sp_qhi, ma_q0, ma_qh, ma_qa, ma_qc,
        sp_q0a, sp_qha, mux2, fn2, dmux2,
    ] + ls

    return {
        "internals": internals,
        "fn1": fn1, "fn2": fn2,
        "mavgs": [ma_q0, ma_qh, ma_qa, ma_qc],
        "in_Qw1": (mux1, m1_i[0]),
        "in_Qw2": (mux1, m1_i[1]),
        "in_Q0": (mux1, m1_i[2]),
        "in_Qc": (mux1, m1_i[3]),
        "in_mode": (mux1, m1_i[4]),
        "out_Q0_inst": (sp_q0i, 1),
        "out_QH_inst": (sp_qhi, 1),
        "out_Q0_avg": (sp_q0a, 1),
        "out_QH_avg": (sp_qha, 1),
        "out_COP": (dmux2, d2_o[0]),
        "out_SCP": (dmux2, d2_o[1]),
        "out_Qrk_avg": (dmux2, d2_o[2]),
        "out_Ebal": (dmux2, d2_o[3]),
    }


def set_kpi_params(k):
    fn1, fn2 = k["fn1"], k["fn2"]
    # fn1: x1=Q_w1[W], x2=Q_w2[W], x3=Q_0[W], x4=Q_c[W], x5=mode (+1, 0, -1)
    # Exakte Schaltpolynome für mode in {-1, 0, +1}:
    #   H1 aktiv = 0.5*(x5 + x5^2), H2 aktiv = 0.5*(-x5 + x5^2)
    a.AMESetParameterValue(f"p1@{fn1}", "1000.0")
    a.AMESetParameterValue(f"fstr1@{fn1}", "x3/p1")
    a.AMESetParameterValue(f"fstr2@{fn1}", "(0.5*(x5 + x5^2)*x1 + 0.5*(-x5 + x5^2)*x2)/p1")
    a.AMESetParameterValue(f"fstr3@{fn1}", "(0.5*(x5 + x5^2)*(-x2) + 0.5*(-x5 + x5^2)*(-x1))/p1")
    a.AMESetParameterValue(f"fstr4@{fn1}", "x4/p1")

    for ma in k["mavgs"]:
        a.AMESetParameterValue(f"period@{ma}", "2*t_half")
        a.AMESetParameterValue(f"startval@{ma}", "2")

    # fn2: x1=Q0_avg[kW], x2=QH_avg[kW], x3=QA_avg[kW], x4=Qc_avg[kW]; p1=m_ads
    a.AMESetParameterValue(f"p1@{fn2}", "m_ads")
    denom = "(0.5*(x2 + 0.05 + sqrt((x2 - 0.05)^2 + 1e-6)))"
    a.AMESetParameterValue(f"fstr1@{fn2}", f"x1/{denom}")            # COP zeta [-]
    a.AMESetParameterValue(f"fstr2@{fn2}", "1000.0*x1/(2.0*p1)")      # SCP [W/kg]
    a.AMESetParameterValue(f"fstr3@{fn2}", "x3 + x4")                 # Rückkühlleistung [kW]
    a.AMESetParameterValue(f"fstr4@{fn2}", "x1 + x2 - x3 - x4")       # Energiebilanz-Residuum [kW]


# ---------------------------------------------------------------------------
# Gesamtes Amesim-Modell aufbauen, kompilieren & simulieren
# ---------------------------------------------------------------------------
def build_model():
    # Alte Ergebnis-/Temp-Dateien des Modells sauber entfernen, damit ein sauberer Neuaufbau erfolgt
    for ext in [".ame", "_.results", "_.c", "_.exe", "_.data", "_.err", "_.msg", "_.simlog", "_.var"]:
        fp = os.path.join(OUT_DIR, MODEL_NAME + ext)
        if os.path.exists(fp):
            try:
                os.remove(fp)
            except OSError:
                pass
    bak_dir = os.path.join(OUT_DIR, MODEL_NAME + "_")
    if os.path.isdir(bak_dir):
        shutil.rmtree(bak_dir, ignore_errors=True)

    a.AMEInitAPI()
    try:
        a.AMECreateCircuit(MODEL_NAME, OUT_DIR)
        setup_global_parameters()

        # --- Kopfzeile & Stoffdaten ---
        add_title("Adsorptionskältemaschine (Silicagel / Wasser R718) – Zwei-Adsorber-System", (40, 18), size=16, bold=True, color="#1B4F72")
        add_title("Dynamisches Modell nach Kap. 10 (Kältetechnik) | 4-Wege-Umschaltung mit optionaler Wärmerückgewinnung (t_HR) | Parameter in Global Parameters", (40, 46), size=9, bold=False, color="#566573")

        a.AMEAddComponent("thf_fluid_data_10", "Wasser_Stoffdaten", (45, 95))
        a.AMEChangeSubmodel("Wasser_Stoffdaten", "TFFD3_PURE_WATER", "$AME/libthh/submodels")
        add_title("Reinstwasser\n(TFFD3)", (35, 140), size=8, bold=False, color="#2E86C1")

        # --- 1. VERFLÜSSIGER (oben Mitte) ---
        add_title("VERFLÜSSIGER (Kondensator, Hochdruck p_c)", (600, 90), size=11, bold=True, color="#922B21")
        cond_u = build_hx_unit(
            "Verfluessiger", 600, 125,
            ua_gp="UA_cond", vol_gp="V_hx_cond", c_expr="C_cond",
            t_init_gp="T_cond_init", q_gain="1", pipe_below_mass=False,
        )
        # Konstante Kühlwasser-Eingänge für Verflüssiger
        a.AMEAddComponent("constant", "c_mcw_c", (510, 115))
        a.AMEAddComponent("constant", "c_pcw_c", (510, 148))
        a.AMEAddComponent("constant", "c_Tcw_c", (510, 181))
        connect_ortho("c_mcw_c", 0, cond_u["src"], 0, "cw_c")
        connect_ortho("c_pcw_c", 0, cond_u["src"], 1, "cw_c")
        connect_ortho("c_Tcw_c", 0, cond_u["src"], 2, "cw_c")
        add_sink("T_Kuehlwasser_Cond_Aus", (910, 175))
        connect_ortho(cond_u["ts_w"], 1, "T_Kuehlwasser_Cond_Aus", 0, "cw_c")

        # --- 2. ADSORBER 1 (Mitte links) ---
        add_title("ADSORBER 1 (Silicagel / Wasser)", (460, 415), size=11, bold=True, color="#AF601A")
        ads1_u = build_hx_unit(
            "Adsorber1", 460, 450,
            ua_gp="UA_bed", vol_gp="V_hx_bed", c_expr="m_ads*c_ads + m_hx*c_hx",
            t_init_gp="T_ads1_init", q_gain="-1", pipe_below_mass=False,
        )
        a.AMEAddComponent("constant", "c_p_ads1", (385, 470))
        connect_ortho("c_p_ads1", 0, ads1_u["src"], 1, "a1_p")

        # --- 3. ADSORBER 2 (Mitte rechts) ---
        add_title("ADSORBER 2 (Silicagel / Wasser)", (1040, 415), size=11, bold=True, color="#AF601A")
        ads2_u = build_hx_unit(
            "Adsorber2", 1040, 450,
            ua_gp="UA_bed", vol_gp="V_hx_bed", c_expr="m_ads*c_ads + m_hx*c_hx",
            t_init_gp="T_ads2_init", q_gain="-1", pipe_below_mass=False,
        )
        a.AMEAddComponent("constant", "c_p_ads2", (965, 470))
        connect_ortho("c_p_ads2", 0, ads2_u["src"], 1, "a2_p")

        # --- 4. VERDAMPFER (unten Mitte) ---
        add_title("VERDAMPFER (Kälteerzeugung, Tiefvakuum p_0)", (560, 905), size=11, bold=True, color="#1F618D")
        evap_u = build_hx_unit(
            "Verdampfer", 600, 995,
            ua_gp="UA_evap", vol_gp="V_hx_evap", c_expr="C_evap",
            t_init_gp="T_evap_init", q_gain="-1", pipe_below_mass=True,
        )
        a.AMEAddComponent("constant", "c_mchw", (510, 1100))
        a.AMEAddComponent("constant", "c_pchw", (510, 1133))
        a.AMEAddComponent("constant", "c_Tchw", (510, 1166))
        connect_ortho("c_mchw", 0, evap_u["src"], 0, "chw")
        connect_ortho("c_pchw", 0, evap_u["src"], 1, "chw")
        connect_ortho("c_Tchw", 0, evap_u["src"], 2, "chw")
        add_sink("T_Kaltwasser_Aus", (910, 1195))
        connect_ortho(evap_u["ts_w"], 1, "T_Kaltwasser_Aus", 0, "chw")

        # --- 5. INTERNE MODULE (werden anschließend zu Superkomponenten gekapselt) ---
        # Wir platzieren sie vorübergehend außerhalb (y > 1400), verdrahten alles sauber und
        # verpacken sie dann als Superkomponenten an ihre endgültigen Zielpositionen auf dem Sketch!
        ctrl = build_controller_module(50, 1500)
        sorp1 = build_sorption_module("s1", 750, 1500, "X_ads1_init")
        sorp2 = build_sorption_module("s2", 1200, 1500, "X_ads2_init")
        cph = build_condenser_physics(1650, 1500)
        eph = build_evaporator_physics(1650, 1750)
        kpi = build_kpi_module(50, 1850)
        dg = build_diag_module(750, 1850, n_des=2, connect_fn=connect)

        # --- 6. SIGNAL-VERTEILER & MONITOR-SENKEN AUF DEM HAUPTSKETCH ---
        # Splitter für gemeinsame Prozessgrößen
        a.AMEAddComponent("splitter3p", "sp_Tc", (915, 255))
        a.AMEAddComponent("splitter3p", "sp_pc", (1345, 215))
        a.AMEAddComponent("splitter2p", "sp_T0_d", (875, 995))
        a.AMEAddComponent("splitter3p", "sp_T0", (920, 995))
        a.AMEAddComponent("splitter3p", "sp_p0", (1345, 1020))
        a.AMEAddComponent("splitter2p", "sp_Ta1", (730, 588))
        a.AMEAddComponent("splitter2p", "sp_Ta2", (1310, 588))

        # Prozess-Monitore direkt sichtbar auf dem Sketch
        add_sink("p_Verfluessiger_mbar", (1430, 165))
        add_sink("m_Desorption_kg_s", (1430, 255))
        add_sink("p_Verdampfer_mbar", (1430, 1095))
        add_sink("m_Adsorption_kg_s", (1430, 995))

        add_sink("X_Adsorber1", (770, 740))
        add_sink("p_Adsorber1_mbar", (770, 785))
        add_sink("X_Adsorber2", (1350, 740))
        add_sink("p_Adsorber2_mbar", (1350, 785))

        # KPI-Monitore rechts auf dem Sketch
        add_title("KENNZAHLEN & ENERGIEBILANZ (Zyklusmittel)", (1550, 415), size=11, bold=True, color="#196F3D")
        kpi_sinks = [
            ("Q0_momentan_kW", (1815, 470)),
            ("QH_momentan_kW", (1815, 515)),
            ("Q0_mittel_kW", (1815, 565)),
            ("QH_mittel_kW", (1815, 610)),
            ("COP_zeta", (1815, 660)),
            ("SCP_W_pro_kg", (1815, 705)),
            ("Q_rueckkuehl_mittel_kW", (1815, 755)),
            ("Energiebilanz_Fehler_kW", (1815, 800)),
        ]
        for sname, spos in kpi_sinks:
            add_sink(sname, spos)

        # Zustandsdiagramm-Monitore (log p,h · T,s · log p,log v) rechts unten
        add_title("ZUSTANDSDIAGRAMME (log p,h · T,s · p,v)", (1550, 855), size=10, bold=True, color="#2874A6")
        diag_sinks = [
            ("Diag_p_mbar", (1815, 895)),
            ("Diag_h_kJ_kg", (1815, 926)),
            ("Diag_T_degC", (1815, 957)),
            ("Diag_s_kJ_kgK", (1815, 988)),
            ("Diag_v_m3_kg", (1815, 1019)),
        ]
        for sname, spos in diag_sinks:
            add_sink(sname, spos)

        # --- 7. ALLE VERBINDUNGEN ZWISCHEN ANLAGE UND MODULEN ---
        # (Merken der Liniennamen für automatische Portbenennung & sauberes Re-Routing)
        reroute_specs = []

        def wire_ext(c1, p1, c2, p2, prefix, sc1=None, sc1_port=None, sc2=None, sc2_port=None, mode="hvh"):
            ln = connect(c1, p1, c2, p2, prefix)
            end1 = (sc1, sc1_port) if sc1 else (c1, p1)
            end2 = (sc2, sc2_port) if sc2 else (c2, p2)
            reroute_specs.append((ln, end1[0], end1[1], end2[0], end2[1], mode))
            return ln

        ctrl_ports = {}
        ctrl_ports[wire_ext(ads1_u["ts_w"], 1, *ctrl["in_Tw1_out"], "c_i1", sc2="SC_Zyklussteuerung", sc2_port="T_w1_out", mode="vh")] = "T_w1_out"
        ctrl_ports[wire_ext(ads2_u["ts_w"], 1, *ctrl["in_Tw2_out"], "c_i2", sc2="SC_Zyklussteuerung", sc2_port="T_w2_out", mode="vh")] = "T_w2_out"
        ctrl_ports[wire_ext(*ctrl["out_Tw1_in"], ads1_u["src"], 2, "c_o1", sc1="SC_Zyklussteuerung", sc1_port="T_w1_in", mode="hvh")] = "T_w1_in"
        ctrl_ports[wire_ext(*ctrl["out_mw1"], ads1_u["src"], 0, "c_o2", sc1="SC_Zyklussteuerung", sc1_port="m_w1", mode="hvh")] = "m_w1"
        ctrl_ports[wire_ext(*ctrl["out_Tw2_in"], ads2_u["src"], 2, "c_o3", sc1="SC_Zyklussteuerung", sc1_port="T_w2_in", mode="vh")] = "T_w2_in"
        ctrl_ports[wire_ext(*ctrl["out_mw2"], ads2_u["src"], 0, "c_o4", sc1="SC_Zyklussteuerung", sc1_port="m_w2", mode="vh")] = "m_w2"
        l_mode = wire_ext(*ctrl["out_mode"], *kpi["in_mode"], "c_mode", sc1="SC_Zyklussteuerung", sc1_port="mode", sc2="SC_Kennzahlen_KPI", sc2_port="mode", mode="vhv")
        ctrl_ports[l_mode] = "mode"

        # Verflüssiger-Physik
        connect_ortho(cond_u["t_m"], 1, "sp_Tc", 3, "tc_s")
        cph_ports = {}
        cph_ports[wire_ext("sp_Tc", 1, *cph["in_Tc"], "cp_tc", sc2="SC_Verfluessiger_Physik", sc2_port="T_c", mode="hvh")] = "T_c"
        l_md1 = wire_ext(*sorp1["out_m_des"], *cph["in_md1"], "md1", sc1="SC_Sorption_Ads1", sc1_port="m_des_1", sc2="SC_Verfluessiger_Physik", sc2_port="m_des_1", mode="vh")
        l_md2 = wire_ext(*sorp2["out_m_des"], *cph["in_md2"], "md2", sc1="SC_Sorption_Ads2", sc1_port="m_des_2", sc2="SC_Verfluessiger_Physik", sc2_port="m_des_2", mode="vh")
        l_hd1 = wire_ext(*sorp1["out_H_des"], *cph["in_Hd1"], "hd1", sc1="SC_Sorption_Ads1", sc1_port="H_des_1", sc2="SC_Verfluessiger_Physik", sc2_port="H_des_1", mode="vh")
        l_hd2 = wire_ext(*sorp2["out_H_des"], *cph["in_Hd2"], "hd2", sc1="SC_Sorption_Ads2", sc1_port="H_des_2", sc2="SC_Verfluessiger_Physik", sc2_port="H_des_2", mode="vh")
        cph_ports[l_md1] = "m_des_1"
        cph_ports[l_md2] = "m_des_2"
        cph_ports[l_hd1] = "H_des_1"
        cph_ports[l_hd2] = "H_des_2"
        cph_ports[wire_ext(*cph["out_pc"], "sp_pc", 3, "pc_o", sc1="SC_Verfluessiger_Physik", sc1_port="p_cond", mode="hvh")] = "p_cond"
        cph_ports[wire_ext(*cph["out_md_tot"], "m_Desorption_kg_s", 0, "mdt", sc1="SC_Verfluessiger_Physik", sc1_port="m_des_ges", mode="hvh")] = "m_des_ges"
        cph_ports[wire_ext(*cph["out_Q_cond"], cond_u["q_ref"], 0, "qc_r", sc1="SC_Verfluessiger_Physik", sc1_port="Q_cond_W", mode="vh")] = "Q_cond_W"
        connect_ortho("sp_pc", 2, "p_Verfluessiger_mbar", 0, "pc_m")

        # Verdampfer-Physik
        connect_ortho(evap_u["t_m"], 1, "sp_T0_d", 2, "t0_sd")
        connect_ortho("sp_T0_d", 1, "sp_T0", 3, "t0_s")
        eph_ports = {}
        eph_ports[wire_ext("sp_T0", 2, *eph["in_T0"], "ep_t0", sc2="SC_Verdampfer_Physik", sc2_port="T_0", mode="hvh")] = "T_0"
        eph_ports[wire_ext("sp_Tc", 0, *eph["in_Tc"], "ep_tc", sc2="SC_Verdampfer_Physik", sc2_port="T_c", mode="vh")] = "T_c"
        l_ma1 = wire_ext(*sorp1["out_m_ads"], *eph["in_ma1"], "ma1", sc1="SC_Sorption_Ads1", sc1_port="m_ads_1", sc2="SC_Verdampfer_Physik", sc2_port="m_ads_1", mode="vh")
        l_ma2 = wire_ext(*sorp2["out_m_ads"], *eph["in_ma2"], "ma2", sc1="SC_Sorption_Ads2", sc1_port="m_ads_2", sc2="SC_Verdampfer_Physik", sc2_port="m_ads_2", mode="vh")
        eph_ports[l_ma1] = "m_ads_1"
        eph_ports[l_ma2] = "m_ads_2"
        eph_ports[wire_ext(*eph["out_p0"], "sp_p0", 3, "p0_o", sc1="SC_Verdampfer_Physik", sc1_port="p_evap", mode="hvh")] = "p_evap"
        eph_ports[wire_ext(*eph["out_ma_tot"], "m_Adsorption_kg_s", 0, "mat", sc1="SC_Verdampfer_Physik", sc1_port="m_ads_ges", mode="hvh")] = "m_ads_ges"
        eph_ports[wire_ext(*eph["out_Q_evap"], evap_u["q_ref"], 0, "qe_r", sc1="SC_Verdampfer_Physik", sc1_port="Q_evap_W", mode="vh")] = "Q_evap_W"
        connect_ortho("sp_p0", 0, "p_Verdampfer_mbar", 0, "p0_m")

        # Sorption Adsorber 1
        connect_ortho(ads1_u["t_m"], 1, "sp_Ta1", 2, "ta1_s")
        s1_ports = {l_md1: "m_des_1", l_hd1: "H_des_1", l_ma1: "m_ads_1"}
        s1_ports[wire_ext("sp_Ta1", 0, *sorp1["in_T_bed"], "s1_tb", sc2="SC_Sorption_Ads1", sc2_port="T_bed1", mode="vh")] = "T_bed1"
        s1_ports[wire_ext("sp_p0", 2, *sorp1["in_p_evap"], "s1_p0", sc2="SC_Sorption_Ads1", sc2_port="p_evap", mode="vh")] = "p_evap"
        s1_ports[wire_ext("sp_pc", 1, *sorp1["in_p_cond"], "s1_pc", sc2="SC_Sorption_Ads1", sc2_port="p_cond", mode="vh")] = "p_cond"
        s1_ports[wire_ext("sp_T0", 1, *sorp1["in_T_evap"], "s1_t0", sc2="SC_Sorption_Ads1", sc2_port="T_evap", mode="vh")] = "T_evap"
        s1_ports[wire_ext(*sorp1["out_X"], "X_Adsorber1", 0, "s1_x", sc1="SC_Sorption_Ads1", sc1_port="X_1", mode="hvh")] = "X_1"
        s1_ports[wire_ext(*sorp1["out_p_ch"], "p_Adsorber1_mbar", 0, "s1_pch", sc1="SC_Sorption_Ads1", sc1_port="p_Ads1", mode="hvh")] = "p_Ads1"
        s1_ports[wire_ext(*sorp1["out_Q_sorp"], ads1_u["q_ref"], 0, "s1_qs", sc1="SC_Sorption_Ads1", sc1_port="Q_sorp1_W", mode="hv")] = "Q_sorp1_W"

        # Sorption Adsorber 2
        connect_ortho(ads2_u["t_m"], 1, "sp_Ta2", 2, "ta2_s")
        s2_ports = {l_md2: "m_des_2", l_hd2: "H_des_2", l_ma2: "m_ads_2"}
        s2_ports[wire_ext("sp_Ta2", 0, *sorp2["in_T_bed"], "s2_tb", sc2="SC_Sorption_Ads2", sc2_port="T_bed2", mode="vh")] = "T_bed2"
        s2_ports[wire_ext("sp_p0", 1, *sorp2["in_p_evap"], "s2_p0", sc2="SC_Sorption_Ads2", sc2_port="p_evap", mode="vh")] = "p_evap"
        s2_ports[wire_ext("sp_pc", 0, *sorp2["in_p_cond"], "s2_pc", sc2="SC_Sorption_Ads2", sc2_port="p_cond", mode="vh")] = "p_cond"
        s2_ports[wire_ext("sp_T0", 0, *sorp2["in_T_evap"], "s2_t0", sc2="SC_Sorption_Ads2", sc2_port="T_evap", mode="vh")] = "T_evap"
        s2_ports[wire_ext(*sorp2["out_X"], "X_Adsorber2", 0, "s2_x", sc1="SC_Sorption_Ads2", sc1_port="X_2", mode="hvh")] = "X_2"
        s2_ports[wire_ext(*sorp2["out_p_ch"], "p_Adsorber2_mbar", 0, "s2_pch", sc1="SC_Sorption_Ads2", sc1_port="p_Ads2", mode="hvh")] = "p_Ads2"
        s2_ports[wire_ext(*sorp2["out_Q_sorp"], ads2_u["q_ref"], 0, "s2_qs", sc1="SC_Sorption_Ads2", sc1_port="Q_sorp2_W", mode="hv")] = "Q_sorp2_W"

        # KPI-Modul
        kpi_ports = {l_mode: "mode"}
        kpi_ports[wire_ext(ads1_u["qsens"], 1, *kpi["in_Qw1"], "k_qw1", sc2="SC_Kennzahlen_KPI", sc2_port="Q_w1_W", mode="vh")] = "Q_w1_W"
        kpi_ports[wire_ext(ads2_u["qsens"], 1, *kpi["in_Qw2"], "k_qw2", sc2="SC_Kennzahlen_KPI", sc2_port="Q_w2_W", mode="vh")] = "Q_w2_W"
        kpi_ports[wire_ext(evap_u["qsens"], 1, *kpi["in_Q0"], "k_q0", sc2="SC_Kennzahlen_KPI", sc2_port="Q_0_W", mode="hv")] = "Q_0_W"
        kpi_ports[wire_ext(cond_u["qsens"], 1, *kpi["in_Qc"], "k_qc", sc2="SC_Kennzahlen_KPI", sc2_port="Q_c_W", mode="hv")] = "Q_c_W"
        kpi_ports[wire_ext(*kpi["out_Q0_inst"], "Q0_momentan_kW", 0, "k_o1", sc1="SC_Kennzahlen_KPI", sc1_port="Q0_inst", mode="hvh")] = "Q0_inst"
        kpi_ports[wire_ext(*kpi["out_QH_inst"], "QH_momentan_kW", 0, "k_o2", sc1="SC_Kennzahlen_KPI", sc1_port="QH_inst", mode="hvh")] = "QH_inst"
        kpi_ports[wire_ext(*kpi["out_Q0_avg"], "Q0_mittel_kW", 0, "k_o3", sc1="SC_Kennzahlen_KPI", sc1_port="Q0_avg", mode="hvh")] = "Q0_avg"
        kpi_ports[wire_ext(*kpi["out_QH_avg"], "QH_mittel_kW", 0, "k_o4", sc1="SC_Kennzahlen_KPI", sc1_port="QH_avg", mode="hvh")] = "QH_avg"
        kpi_ports[wire_ext(*kpi["out_COP"], "COP_zeta", 0, "k_o5", sc1="SC_Kennzahlen_KPI", sc1_port="COP", mode="hvh")] = "COP"
        kpi_ports[wire_ext(*kpi["out_SCP"], "SCP_W_pro_kg", 0, "k_o6", sc1="SC_Kennzahlen_KPI", sc1_port="SCP", mode="hvh")] = "SCP"
        kpi_ports[wire_ext(*kpi["out_Qrk_avg"], "Q_rueckkuehl_mittel_kW", 0, "k_o7", sc1="SC_Kennzahlen_KPI", sc1_port="Q_rk_avg", mode="hvh")] = "Q_rk_avg"
        kpi_ports[wire_ext(*kpi["out_Ebal"], "Energiebilanz_Fehler_kW", 0, "k_o8", sc1="SC_Kennzahlen_KPI", sc1_port="E_bal", mode="hvh")] = "E_bal"

        # Zustandsdiagramm-Modul (log p,h · T,s · log p,log v)
        dg_ports = {}
        dg_ports[wire_ext("sp_T0_d", 0, *dg["in_T0"], "dg_t0", sc2="SC_Zustandsdiagramme", sc2_port="T_0", mode="vh")] = "T_0"
        dg_ports[wire_ext("sp_Tc", 2, *dg["in_Tc"], "dg_tc", sc2="SC_Zustandsdiagramme", sc2_port="T_c", mode="vh")] = "T_c"
        dg_ports[wire_ext("sp_Ta1", 1, *dg["in_Tads1"], "dg_ta1", sc2="SC_Zustandsdiagramme", sc2_port="T_ads1", mode="vh")] = "T_ads1"
        dg_ports[wire_ext("sp_Ta2", 1, *dg["in_Tads2"], "dg_ta2", sc2="SC_Zustandsdiagramme", sc2_port="T_ads2", mode="vh")] = "T_ads2"
        dg_ports[wire_ext(*dg["out_p"], "Diag_p_mbar", 0, "dg_op", sc1="SC_Zustandsdiagramme", sc1_port="p_mbar", mode="hvh")] = "p_mbar"
        dg_ports[wire_ext(*dg["out_h"], "Diag_h_kJ_kg", 0, "dg_oh", sc1="SC_Zustandsdiagramme", sc1_port="h_kJ_kg", mode="hvh")] = "h_kJ_kg"
        dg_ports[wire_ext(*dg["out_T"], "Diag_T_degC", 0, "dg_oT", sc1="SC_Zustandsdiagramme", sc1_port="T_degC", mode="hvh")] = "T_degC"
        dg_ports[wire_ext(*dg["out_s"], "Diag_s_kJ_kgK", 0, "dg_os", sc1="SC_Zustandsdiagramme", sc1_port="s_kJ_kgK", mode="hvh")] = "s_kJ_kgK"
        dg_ports[wire_ext(*dg["out_v"], "Diag_v_m3_kg", 0, "dg_ov", sc1="SC_Zustandsdiagramme", sc1_port="v_m3_kg", mode="hvh")] = "v_m3_kg"

        # --- 8. SUBMODELLE ZUWEISEN & PARAMETER SETZEN (vor Superkomponenten-Erstellung) ---
        a.AMEPremierSubmodel()
        issues = a.AMECheckCircuitSubmodels()
        if issues:
            print("WARNUNG CheckCircuitSubmodels:", issues)

        # Konstanten
        a.AMESetParameterValue("k@c_mcw_c", "m_cw_cond")
        a.AMESetParameterValue("k@c_pcw_c", "2.0")
        a.AMESetParameterValue("k@c_Tcw_c", "T_cw_in")
        a.AMESetParameterValue("k@c_mchw", "m_chw")
        a.AMESetParameterValue("k@c_pchw", "2.0")
        a.AMESetParameterValue("k@c_Tchw", "T_chw_in")
        a.AMESetParameterValue("k@c_p_ads1", "2.0")
        a.AMESetParameterValue("k@c_p_ads2", "2.0")

        # HX-Einheiten
        set_hx_params(cond_u)
        set_hx_params(ads1_u)
        set_hx_params(ads2_u)
        set_hx_params(evap_u)

        # Physik- & Steuerungsmodule
        set_controller_params(ctrl)
        set_sorption_params(sorp1)
        set_sorption_params(sorp2)
        set_condenser_physics_params(cph)
        set_evaporator_physics_params(eph)
        set_kpi_params(kpi)
        set_diag_params(dg, t_sweep=60.0)

        # --- 9. SUPERKOMPONENTEN AN ÜBERSICHTLICHEN POSITIONEN ERZEUGEN ---
        add_title("ZYKLUSSTEUERUNG\n4-Wege-Ventile & WRG", (40, 480), size=10, bold=True, color="#6C3483")
        a.AMECreateSupercomponent(tuple(ctrl["internals"]), "sc_zyklussteuerung", "SC_Zyklussteuerung", "SC_Zyklussteuerung", "keep", (75, 535))
        name_sc_ports_by_connected_lines("SC_Zyklussteuerung", ctrl_ports)

        a.AMECreateSupercomponent(tuple(sorp1["internals"]), "sc_sorption_ads1", "SC_Sorption_Ads1", "SC_Sorption_Ads1", "keep", (560, 710))
        name_sc_ports_by_connected_lines("SC_Sorption_Ads1", s1_ports)

        a.AMECreateSupercomponent(tuple(sorp2["internals"]), "sc_sorption_ads2", "SC_Sorption_Ads2", "SC_Sorption_Ads2", "keep", (1140, 710))
        name_sc_ports_by_connected_lines("SC_Sorption_Ads2", s2_ports)

        a.AMECreateSupercomponent(tuple(cph["internals"]), "sc_verfluessiger_physik", "SC_Verfluessiger_Physik", "SC_Verfluessiger_Physik", "keep", (1125, 195))
        name_sc_ports_by_connected_lines("SC_Verfluessiger_Physik", cph_ports)

        a.AMECreateSupercomponent(tuple(eph["internals"]), "sc_verdampfer_physik", "SC_Verdampfer_Physik", "SC_Verdampfer_Physik", "keep", (1125, 985))
        name_sc_ports_by_connected_lines("SC_Verdampfer_Physik", eph_ports)

        a.AMECreateSupercomponent(tuple(kpi["internals"]), "sc_kennzahlen_kpi", "SC_Kennzahlen_KPI", "SC_Kennzahlen_KPI", "keep", (1580, 520))
        name_sc_ports_by_connected_lines("SC_Kennzahlen_KPI", kpi_ports)

        a.AMECreateSupercomponent(tuple(dg["internals"]), "sc_zustandsdiagramme", "SC_Zustandsdiagramme", "SC_Zustandsdiagramme", "keep", (1580, 890))
        name_sc_ports_by_connected_lines("SC_Zustandsdiagramme", dg_ports)

        # Alle externen Linien zu den Superkomponenten sauber orthogonal neu routen (keine Umweg-Stützpunkte!)
        reroute_external_sc_lines(reroute_specs)
        a.AMEPremierSubmodel()

        # Beschreibende Hinweise auf dem Sketch
        add_title(
            "Bedienung:\n"
            "• Parameter unter 'Global Parameters' | WRG: t_HR = 35 s\n"
            "• Isosterendiagramm: p_Adsorber1_mbar über Adsorber1_Masse (t1)\n"
            "• log p,h / T,s / p,v: Diag_p_mbar, Diag_h_kJ_kg,\n"
            "  Diag_T_degC, Diag_s_kJ_kgK, Diag_v_m3_kg (letzte 60 s)",
            (40, 1080), size=8, bold=False, color="#34495E"
        )

        # --- 10. SIMULATIONSPARAMETER & SPEICHERN ---
        a.AMESetRunParameter("start_time_s", "0")
        a.AMESetRunParameter("stop_time_s", "3360")   # 8 Halbzyklen = 4 Vollzyklen = 56 min
        a.AMESetRunParameter("interval_s", "1.0")
        a.AMESetRunParameter("tolerance", "1e-6")
        a.AMESaveCircuit()
        print(f"Modell gespeichert: {os.path.join(OUT_DIR, MODEL_NAME + '.ame')}")

        # --- 11. KOMPILIEREN & REFERENZSIMULATION (t_HR = 0 s) ---
        t0 = time.time()
        a.AMEGenerateCode()
        t1 = time.time()
        print(f"Kompilierung erfolgreich in {t1 - t0:.2f} s!")

        a.AMERunSimulation()
        t2 = time.time()
        print(f"Simulation (3360 s = 4 Vollzyklen, t_HR = 0 s) erfolgreich in {t2 - t1:.2f} s!")

        def report_kpis(label):
            def final_val(path):
                vals = a.AMEGetVariableValues(path, "")
                return vals[-1][1]
            def last_cycle_range(path):
                vals = a.AMEGetVariableValues(path, "")
                yc = [v for t, v in vals if t >= 2520.0]
                return min(yc), max(yc), sum(yc) / len(yc)

            q0 = final_val("sink@Q0_mittel_kW")
            qh = final_val("sink@QH_mittel_kW")
            cop = final_val("sink@COP_zeta")
            scp = final_val("sink@SCP_W_pro_kg")
            qrk = final_val("sink@Q_rueckkuehl_mittel_kW")
            eb = final_val("sink@Energiebilanz_Fehler_kW")
            t1_mn, t1_mx, _ = last_cycle_range("t1@Adsorber1_Masse")
            x1_mn, x1_mx, _ = last_cycle_range("sink@X_Adsorber1")
            t0_mn, t0_mx, t0_av = last_cycle_range("t1@Verdampfer_Masse")
            tc_mn, tc_mx, tc_av = last_cycle_range("t1@Verfluessiger_Masse")
            tchw_mn, tchw_mx, tchw_av = last_cycle_range("sink@T_Kaltwasser_Aus")
            p0_mn, p0_mx, p0_av = last_cycle_range("sink@p_Verdampfer_mbar")
            pc_mn, pc_mx, pc_av = last_cycle_range("sink@p_Verfluessiger_mbar")

            print(f"\n================ ERGEBNISSE ({label}) ================")
            print(f"  Adsorber 1 Temp.    : {t1_mn:5.1f} .. {t1_mx:5.1f} °C")
            print(f"  Adsorber 1 Beladung : {x1_mn:.4f} .. {x1_mx:.4f} kg/kg  (Delta X = {x1_mx - x1_mn:.4f} kg/kg)")
            print(f"  Verdampfer T_0 / p_0: {t0_mn:5.2f} .. {t0_mx:5.2f} °C (Mittel {t0_av:.2f} °C) | p_0 = {p0_av:.2f} mbar")
            print(f"  Kaltwasser Austritt : {tchw_mn:5.2f} .. {tchw_mx:5.2f} °C (Mittel {tchw_av:.2f} °C bei 12,0 °C Ein)")
            print(f"  Verflüssiger T_c/p_c: {tc_mn:5.2f} .. {tc_mx:5.2f} °C (Mittel {tc_av:.2f} °C) | p_c = {pc_av:.2f} mbar")
            print(f"  Mittl. Kälteleistung: {q0:6.2f} kW")
            print(f"  Mittl. Antriebsleist: {qh:6.2f} kW")
            print(f"  Mittl. Rückkühlung  : {qrk:6.2f} kW")
            print(f"  Wärmeverhältnis COP : {cop:6.3f}")
            print(f"  Spez. Kälteleist SCP: {scp:6.1f} W/kg")
            print(f"  Energiebilanz-Fehler: {eb:+6.4f} kW ({eb / max(q0 + qh, 1e-6) * 100:+.3f} %)")

        report_kpis("Referenz ohne WRG, t_HR = 0 s")

        # --- 12. GEGENTEST MIT WÄRMERÜCKGEWINNUNG (t_HR = 35 s), DANN ZURÜCK AUF REFERENZ ---
        a.AMESetGlobalParameterValue("t_HR", "35.0")
        a.AMERunSimulation()
        report_kpis("Mit Wärmerückgewinnung, t_HR = 35 s")

        # Zurück auf Referenz-Standardwerte (t_HR = 0 s) und frisch simulieren + speichern
        a.AMESetGlobalParameterValue("t_HR", "0.0")
        a.AMERunSimulation()
        a.AMESaveCircuit()
        print("\nFertig! Referenz-Modell und Simulationsergebnisse gespeichert.")

    finally:
        a.AMECloseCircuit(False)
        a.AMECloseAPI()

    # Maßgeschneiderte Amesim-Superkomponenten-Icons (SVG) direkt ins .ame-Archiv einbetten
    from sc_icons import embed_supercomponent_icons
    embed_supercomponent_icons(os.path.join(OUT_DIR, MODEL_NAME + ".ame"))


if __name__ == "__main__":
    build_model()
