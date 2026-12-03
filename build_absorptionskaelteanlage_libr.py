# -*- coding: utf-8 -*-
"""
Simcenter Amesim 2404 – Modellgenerator für eine einstufige H2O/LiBr-Absorptionskältemaschine
Arbeitsstoffpaar: Wasser (Kältemittel R718) / wässrige Lithiumbromid-Lösung (ASHRAE-Stoffdaten)

Aufbau (angelehnt an Kapitel 9, Kältetechnik, Beispiele 9.1 – 9.3):
- Reale thermohydraulische Wasserkreisläufe (libthh, Reinstwasser TFFD3_PURE_WATER):
    * Heißwasserkreis -> Austreiber (Generator, Hochdruck p_c)
    * Kühlwasserkreis in Reihenschaltung -> Absorber (p_0) -> Verflüssiger (p_c)
    * Kaltwasserkreis -> Verdampfer (Tiefvakuum p_0)
- Reale thermische Behälter-Massen & Sensorik (libth: THC100, THHC0, THTS0, THPOT0).
- Drei modulare, portbeschriftete Superkomponenten (libsig):
    * SC_LiBr_Gleichgewicht  : Exakte ASHRAE-Dühring-Relaxation (xi_r, xi_a) & Dampfdrücke p_0, p_c
    * SC_LiBr_Prozess_LWU    : Massen-/Salzbilanz, Lösungswärmeübertrager (eps_LWU),
                               ASHRAE-Enthalpien h(xi, T), 4 Prozesswärmeströme,
                               Lösungspumpe & Kristallisationsabstand dT_Krist
    * SC_LiBr_Kennzahlen     : Q0, QH, QA, Qc, Rückkühlung, COP (zeta), Heizzahl & Energiebilanz

Ausführung:
  & "C:\\Program Files\\Simcenter\\2404\\Amesim\\python.bat" build_absorptionskaelteanlage_libr.py
"""

import os
import time
import shutil
import ame_apy as a

from diag_module import build_diag_module, set_diag_params

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_NAME = "Absorptionskaelteanlage_LiBr"

_line_counter = 0


def next_line(prefix="ln"):
    global _line_counter
    _line_counter += 1
    return f"{prefix}_{_line_counter}"


def connect(c1, p1, c2, p2, prefix="ln", waypoints=None):
    lname = next_line(prefix)
    if waypoints:
        a.AMEConnectTwoPortsWithLine(c1, p1, c2, p2, lname, tuple(waypoints))
    else:
        a.AMEConnectTwoPortsWithLine(c1, p1, c2, p2, lname)
    return lname


def connect_ortho(c1, p1, c2, p2, prefix="ln", mode="hv", mid_offset=None):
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
    n = a.AMEGetNumberOfPorts(alias)
    pts = [a.AMEGetPortPosition(alias, i) for i in range(n)]
    out_p = max(range(n), key=lambda i: pts[i][0])
    in_ps = sorted([i for i in range(n) if i != out_p], key=lambda i: pts[i][1])
    return out_p, in_ps


def dmux_ports(alias):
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


def name_sc_ports_by_connected_lines(sc_alias, line_to_portname):
    n = a.AMEGetNumberOfPorts(sc_alias)
    for p in range(n):
        try:
            info = a.AMEGetConnectionInfos(sc_alias, p)
        except Exception:
            continue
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


def find_port_by_name(sc_alias, pname):
    for p in range(a.AMEGetNumberOfPorts(sc_alias)):
        if a.AMEGetPortName(sc_alias, p) == pname:
            return p
    raise KeyError(f"Port '{pname}' nicht in Superkomponente '{sc_alias}' gefunden.")


def reroute_external_sc_lines(specs):
    for old_ln, c1, p1, c2, p2, mode in specs:
        i1 = find_port_by_name(c1, p1) if isinstance(p1, str) else p1
        i2 = find_port_by_name(c2, p2) if isinstance(p2, str) else p2
        a.AMERemoveLine(old_ln)
        connect_ortho(c1, i1, c2, i2, prefix="rt", mode=mode)


# ---------------------------------------------------------------------------
# Globale Parameter (orientiert an Kap. 9, Beispiele 9.1 – 9.3, ca. 100 kW)
# ---------------------------------------------------------------------------
def setup_global_parameters():
    g1 = a.AMECreateGPGroup("1_Betriebsbedingungen")
    a.AMEAddGlobalParameter("T_hw_in", "Heisswasser-Vorlauftemperatur (Austreiber)", "ame_real_parameter", "95.0", "95.0", "65.0", "130.0", "degC", g1)
    a.AMEAddGlobalParameter("T_cw_in", "Kuehlwasser-Vorlauftemperatur (Absorber -> Verfluessiger)", "ame_real_parameter", "27.5", "27.5", "15.0", "42.0", "degC", g1)
    a.AMEAddGlobalParameter("T_chw_in", "Kaltwasser-Vorlauftemperatur (Verdampfer)", "ame_real_parameter", "12.0", "12.0", "6.0", "25.0", "degC", g1)
    a.AMEAddGlobalParameter("m_hw", "Heisswasser-Massenstrom Austreiber", "ame_real_parameter", "4.5", "4.5", "0.5", "20.0", "kg/s", g1)
    a.AMEAddGlobalParameter("m_cw", "Kuehlwasser-Massenstrom (Reihenschaltung Abs -> Cond)", "ame_real_parameter", "5.5", "5.5", "1.0", "25.0", "kg/s", g1)
    a.AMEAddGlobalParameter("m_chw", "Kaltwasser-Massenstrom Verdampfer", "ame_real_parameter", "4.8", "4.8", "0.5", "20.0", "kg/s", g1)

    g2 = a.AMECreateGPGroup("2_Loesungskreislauf_LiBr")
    a.AMEAddGlobalParameter("m_sol_r", "Massenstrom reiche Loesung (Loesungspumpe)", "ame_real_parameter", "0.534", "0.534", "0.05", "5.0", "kg/s", g2)
    a.AMEAddGlobalParameter("eps_LWU", "Wirkungsgrad Loesungswaermeuebertrager (0 = ohne LWUe)", "ame_real_parameter", "0.70", "0.70", "0.0", "0.92", "null", g2)
    a.AMEAddGlobalParameter("tau_sol", "Zeitkonstante Konzentrationsangleichung (Verweilzeit)", "ame_real_parameter", "20.0", "20.0", "2.0", "120.0", "s", g2)
    a.AMEAddGlobalParameter("eta_pump", "Wirkungsgrad Loesungspumpe", "ame_real_parameter", "0.50", "0.50", "0.1", "0.95", "null", g2)

    g3 = a.AMECreateGPGroup("3_Apparate_Waermeuebertrager")
    a.AMEAddGlobalParameter("UA_gen", "Waermedurchgangswert Austreiber-WUe", "ame_real_parameter", "35000.0", "35000.0", "5000.0", "200000.0", "W/K", g3)
    a.AMEAddGlobalParameter("UA_cond", "Waermedurchgangswert Verfluessiger-WUe", "ame_real_parameter", "45000.0", "45000.0", "5000.0", "200000.0", "W/K", g3)
    a.AMEAddGlobalParameter("UA_abs", "Waermedurchgangswert Absorber-WUe", "ame_real_parameter", "38000.0", "38000.0", "5000.0", "200000.0", "W/K", g3)
    a.AMEAddGlobalParameter("UA_evap", "Waermedurchgangswert Verdampfer-WUe", "ame_real_parameter", "35000.0", "35000.0", "5000.0", "200000.0", "W/K", g3)
    a.AMEAddGlobalParameter("C_gen", "Thermische Kapazitaet Austreiber (Behaelter + Loesung)", "ame_real_parameter", "250000.0", "250000.0", "20000.0", "2000000.0", "J/degC", g3)
    a.AMEAddGlobalParameter("C_cond", "Thermische Kapazitaet Verfluessiger", "ame_real_parameter", "180000.0", "180000.0", "20000.0", "2000000.0", "J/degC", g3)
    a.AMEAddGlobalParameter("C_abs", "Thermische Kapazitaet Absorber (Behaelter + Loesung)", "ame_real_parameter", "250000.0", "250000.0", "20000.0", "2000000.0", "J/degC", g3)
    a.AMEAddGlobalParameter("C_evap", "Thermische Kapazitaet Verdampfer (inkl. Kaeltemittelsumpf)", "ame_real_parameter", "220000.0", "220000.0", "20000.0", "2000000.0", "J/degC", g3)
    a.AMEAddGlobalParameter("V_hx", "Wasservolumen je Rohrbündel-WUe", "ame_real_parameter", "15.0", "15.0", "2.0", "100.0", "L", g3)

    g4 = a.AMECreateGPGroup("4_Anfangswerte")
    a.AMEAddGlobalParameter("T_gen_init", "Starttemperatur Austreiber (Anfahren)", "ame_real_parameter", "55.0", "55.0", "20.0", "110.0", "degC", g4)
    a.AMEAddGlobalParameter("T_cond_init", "Starttemperatur Verfluessiger", "ame_real_parameter", "32.0", "32.0", "15.0", "60.0", "degC", g4)
    a.AMEAddGlobalParameter("T_abs_init", "Starttemperatur Absorber", "ame_real_parameter", "32.0", "32.0", "15.0", "60.0", "degC", g4)
    a.AMEAddGlobalParameter("T_evap_init", "Starttemperatur Verdampfer", "ame_real_parameter", "12.0", "12.0", "2.0", "30.0", "degC", g4)
    a.AMEAddGlobalParameter("xi_r_init", "Startkonzentration reiche Loesung", "ame_real_parameter", "56.0", "56.0", "45.0", "65.0", "null", g4)
    a.AMEAddGlobalParameter("xi_a_init", "Startkonzentration arme Loesung", "ame_real_parameter", "56.5", "56.5", "45.0", "68.0", "null", g4)


# ---------------------------------------------------------------------------
# Hilfsfunktion: Apparat (Rohrbündel-WÜ + Thermische Masse)
# ---------------------------------------------------------------------------
def build_vessel_hx(prefix, x0, y0, ua_gp, c_gp, t_init_gp, q_gain,
                    with_source=True, with_sink=True, pipe_below=False):
    hx = f"{prefix}_WUe"
    ts_w = f"{prefix}_T_Wasser_Aus"
    res = f"{prefix}_Widerstand"
    qsens = f"{prefix}_Q_Sensor"
    mass = f"{prefix}_Masse"
    t_m = f"{prefix}_T_Sensor"
    q_proc = f"{prefix}_Q_Prozess"
    q_z = f"{prefix}_Q_Verlust"

    y_w = y0 + (125 if pipe_below else 0)
    y_q = y0 + (62 if pipe_below else 65)
    y_m = y0 + (0 if pipe_below else 135)

    src = None
    if with_source:
        src = f"{prefix}_Wasser_Ein"
        a.AMEAddComponent("thf_modulated_mpt_source", src, (x0, y_w))
        a.AMEChangeSubmodel(src, "TFMPT0", "$AME/libthh/submodels")
        a.AMERotateComponent(src, 1)

    a.AMEAddComponent("thf_pipe_heat", hx, (x0 + 130, y_w + (12 if pipe_below else 18)))
    a.AMEChangeSubmodel(hx, "TFPHE00", "$AME/libthh/submodels")
    if not pipe_below:
        a.AMERotateComponent(hx, 2)  # p0 links, p1 unten, p2 rechts

    a.AMEAddComponent("thf_temperature_sensor", ts_w, (x0 + 235, y_w + 12))
    a.AMEChangeSubmodel(ts_w, "TFTS10", "$AME/libthh/submodels")
    a.AMERotateComponent(ts_w, 2)  # p0 links, p2 rechts, p1 unten

    a.AMEAddComponent("hrexpcont", res, (x0 + 325, y_w + 15))
    a.AMEChangeSubmodel(res, "TF230", "$AME/libthh/submodels")
    a.AMERotateComponent(res, 2)  # p0 links, p1 rechts

    sink = None
    if with_sink:
        sink = f"{prefix}_Wasser_Aus"
        a.AMEAddComponent("thf_pressure_source", sink, (x0 + 415, y_w + 12))
        a.AMEChangeSubmodel(sink, "TFPTS", "$AME/libthh/submodels")
        a.AMERotateComponent(sink, 3)

    a.AMEAddComponent("powersensor_thermal", qsens, (x0 + 130, y_q))
    a.AMEChangeSubmodel(qsens, "THPOT0", "$AME/libth/submodels")
    if not pipe_below:
        a.AMERotateComponent(qsens, 3)
        a.AMEFlipComponent(qsens)
    else:
        a.AMERotateComponent(qsens, 1)

    a.AMEAddComponent("th_c", mass, (x0 + 124, y_m))
    a.AMEChangeSubmodel(mass, "THC100", "$AME/libth/submodels")

    a.AMEAddComponent("temperaturesensor", t_m, (x0 + 220, y_m + 6))
    a.AMEChangeSubmodel(t_m, "THTS0", "$AME/libth/submodels")
    a.AMERotateComponent(t_m, 1)

    a.AMEAddComponent("th_heat_flow_converter", q_proc, (x0 + 35, y_m + 6))
    a.AMEChangeSubmodel(q_proc, "THHC0", "$AME/libth/submodels")
    a.AMERotateComponent(q_proc, 1)

    y_z = y_m - 58 if pipe_below else y_m + 65
    a.AMEAddComponent("th_heat_flow_source", q_z, (x0 + 130, y_z))
    a.AMEChangeSubmodel(q_z, "THHS0", "$AME/libth/submodels")
    if pipe_below:
        a.AMERotateComponent(q_z, 2)

    hx_in = 0 if not pipe_below else 2
    hx_out = 2 if not pipe_below else 0
    if src:
        connect_ortho(src, 3, hx, hx_in, f"{prefix}_w1")
    connect_ortho(hx, hx_out, ts_w, 0, f"{prefix}_w2")
    connect_ortho(ts_w, 2, res, 0, f"{prefix}_w3")
    if sink:
        connect_ortho(res, 1, sink, 0, f"{prefix}_w4")

    m_hx_p = 2 if not pipe_below else 0
    m_z_p = 0 if not pipe_below else 2
    connect_ortho(hx, 1, qsens, 0, f"{prefix}_th1")
    connect_ortho(qsens, 2, mass, m_hx_p, f"{prefix}_th2")
    connect_ortho(mass, 1, t_m, 0, f"{prefix}_th3")
    connect_ortho(q_proc, 1, mass, 3, f"{prefix}_th4")
    connect_ortho(q_z, 0, mass, m_z_p, f"{prefix}_th5")

    return {
        "src": src, "hx": hx, "hx_in": hx_in, "ts_w": ts_w, "res": res, "sink": sink,
        "qsens": qsens, "mass": mass, "t_m": t_m, "q_proc": q_proc, "q_z": q_z,
        "ua_gp": ua_gp, "c_gp": c_gp, "t_init_gp": t_init_gp, "q_gain": q_gain,
    }


def set_vessel_params(u):
    a.AMESetParameterValue(f"calcType@{u['hx']}", "2")
    a.AMESetParameterValue(f"cearea@{u['hx']}", "1e6")  # 1.0 m^2 -> hconvImposed == UA [W/K]
    a.AMESetParameterValue(f"hconvImposed@{u['hx']}", u["ua_gp"])
    a.AMESetParameterValue(f"vol@{u['hx']}", "V_hx")
    a.AMESetParameterValue(f"p1@{u['hx']}", "2.0")
    a.AMESetParameterValue(f"t1@{u['hx']}", u["t_init_gp"])

    # Große Rohrdurchmesser (50/55 mm) für ca. 5 kg/s Wasser bei minimalem Druckverlust
    a.AMESetParameterValue(f"diam1@{u['res']}", "50.0")
    a.AMESetParameterValue(f"diam2@{u['res']}", "55.0")

    if u["sink"]:
        a.AMESetParameterValue(f"p1@{u['sink']}", "2.0")
        a.AMESetParameterValue(f"t1@{u['sink']}", u["t_init_gp"])

    a.AMESetParameterValue(f"gainp@{u['qsens']}", u["q_gain"])
    a.AMESetParameterValue(f"thermCapa@{u['mass']}", u["c_gp"])
    a.AMESetParameterValue(f"t1@{u['mass']}", u["t_init_gp"])


# ---------------------------------------------------------------------------
# Superkomponente 1: ASHRAE-Dühring-Gleichgewicht (ODE) & Dampfdrücke
# ---------------------------------------------------------------------------
def build_libr_equilibrium(x0, y0):
    """
    Eingänge: T_1 (Absorber), T_4 (Austreiber), T_0 (Verdampfer), T_c (Verflüssiger)
    Ausgänge: xi_r [%], xi_a [%], p_0 [mbar], p_c [mbar]
    Löst die exakte kubische ASHRAE-Dühring-Beziehung T_sol(xi, T_ref) = A(xi)*T_ref + B(xi)
    über zwei dynamische Konzentrations-Integratoren (ohne algebraische Schleife!).
    """
    tag = "eq"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    int_r = f"{tag}_int_xir"
    int_a = f"{tag}_int_xia"
    sp_r = f"{tag}_sp_xir"
    sp_a = f"{tag}_sp_xia"

    a.AMEAddDynamicComponent("dynamic_mux2", mux, "6,1,1,1", (x0, y0))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "6,4,2", (x0 + 100, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "4,1,1,1", (x0 + 210, y0 + 5))
    a.AMEAddComponent("integrator", int_r, (x0 + 100, y0 - 75))
    a.AMERotateComponent(int_r, 2)
    a.AMEAddComponent("integrator", int_a, (x0 + 100, y0 - 125))
    a.AMERotateComponent(int_a, 2)
    a.AMEAddComponent("splitter2p", sp_r, (x0 + 15, y0 - 75))
    a.AMERotateComponent(sp_r, 2)
    a.AMEAddComponent("splitter2p", sp_a, (x0 + 15, y0 - 125))
    a.AMERotateComponent(sp_a, 2)

    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)

    ls = []
    ls.append(connect(mux, m_out, fn, 1, tag))
    ls.append(connect(fn, 0, dmux, d_in, tag))
    ls.append(connect_ortho(dmux, d_outs[0], int_r, 1, tag, mode="vh"))
    ls.append(connect_ortho(dmux, d_outs[1], int_a, 1, tag, mode="vh"))
    ls.append(connect(int_r, 0, sp_r, 2, tag))
    ls.append(connect(int_a, 0, sp_a, 2, tag))
    ls.append(connect_ortho(sp_r, 1, mux, m_ins[4], tag, mode="vh"))
    ls.append(connect_ortho(sp_a, 1, mux, m_ins[5], tag, mode="vh"))

    return {
        "internals": [mux, fn, dmux, int_r, int_a, sp_r, sp_a] + ls,
        "fn": fn, "int_r": int_r, "int_a": int_a,
        "in_T1": (mux, m_ins[0]),
        "in_T4": (mux, m_ins[1]),
        "in_T0": (mux, m_ins[2]),
        "in_Tc": (mux, m_ins[3]),
        "out_xir": (sp_r, 0),
        "out_xia": (sp_a, 0),
        "out_p0": (dmux, d_outs[2]),
        "out_pc": (dmux, d_outs[3]),
    }


def set_libr_equilibrium_params(eq):
    fn = eq["fn"]
    # x1=T_1, x2=T_4, x3=T_0, x4=T_c, x5=xi_r [%], x6=xi_a [%]
    # p1 = tau_sol [s]
    a.AMESetParameterValue(f"p1@{fn}", "tau_sol")
    a.AMESetParameterValue(f"p2@{fn}", "1.0")

    # Exakte ASHRAE Dühring-Polynome (vgl. librlib.py):
    # A(X) = -2.00755 + 0.16976*X - 3.133362e-3*X^2 + 1.97668e-5*X^3
    # B(X) = 124.937 - 7.71649*X + 0.152286*X^2 - 7.95090e-4*X^3
    def t_sol_expr(x, tref):
        A = f"(-2.00755 + 0.16976*{x} - 3.133362e-3*({x})^2 + 1.97668e-5*({x})^3)"
        B = f"(124.937 - 7.71649*{x} + 0.152286*({x})^2 - 7.95090e-4*({x})^3)"
        return f"({A}*{tref} + {B})"

    def dt_dxi_expr(x, tref):
        dA = f"(0.16976 - 6.266724e-3*{x} + 5.93004e-5*({x})^2)"
        dB = f"(-7.71649 + 0.304572*{x} - 2.38527e-3*({x})^2)"
        s = f"({dA}*{tref} + {dB})"
        # Glatte untere Schranke >= 0.5 K/% für garantierte globale Stabilität
        return f"(0.5*({s} + 0.5 + sqrt(({s} - 0.5)^2 + 0.01)))"

    # f1: d(xi_r)/dt [%/s]
    a.AMESetParameterValue(f"fstr1@{fn}", f"(x1 - {t_sol_expr('x5', 'x3')})/(p1*{dt_dxi_expr('x5', 'x3')})")
    # f2: d(xi_a)/dt [%/s]
    a.AMESetParameterValue(f"fstr2@{fn}", f"(x2 - {t_sol_expr('x6', 'x4')})/(p1*{dt_dxi_expr('x6', 'x4')})")
    # f3: p_0 = p_s(T_0) [mbar]
    a.AMESetParameterValue(f"fstr3@{fn}", "exp(18.89578 - 3999.26/(234.0437 + x3))")
    # f4: p_c = p_s(T_c) [mbar]
    a.AMESetParameterValue(f"fstr4@{fn}", "exp(18.89578 - 3999.26/(234.0437 + x4))")

    a.AMESetParameterValue(f"smin@{eq['int_r']}", "42.0")
    a.AMESetParameterValue(f"smax@{eq['int_r']}", "70.0")
    a.AMESetParameterValue(f"output@{eq['int_r']}", "xi_r_init")

    a.AMESetParameterValue(f"smin@{eq['int_a']}", "42.0")
    a.AMESetParameterValue(f"smax@{eq['int_a']}", "70.0")
    a.AMESetParameterValue(f"output@{eq['int_a']}", "xi_a_init")


# ---------------------------------------------------------------------------
# Superkomponente 2: Massen-/Energiebilanz, LWÜ, Enthalpien & Kristallisation
# ---------------------------------------------------------------------------
def build_libr_process_lwu(x0, y0):
    """
    Eingänge (6): x1=T_1, x2=T_4, x3=T_0, x4=T_c, x5=xi_r [%], x6=xi_a [%]
    Ausgänge (10):
      f1: Q_gen_proc [W]   (an Austreiber THHC0, negativ)
      f2: Q_abs_proc [W]   (an Absorber THHC0, positiv)
      f3: Q_cond_proc [W]  (an Verflüssiger THHC0, positiv)
      f4: Q_evap_proc [W]  (an Verdampfer THHC0, negativ)
      f5: m_D [kg/s]       (Kältemitteldampf-Massenstrom)
      f6: f_umlauf [-]     (Lösungsumlaufverhältnis)
      f7: T_5 [degC]       (Temperatur arme Lösung nach LWÜ)
      f8: Q_LWU [kW]       (Wärmeleistung Lösungswärmeübertrager)
      f9: dT_Krist [K]     (Sicherheitsabstand zur Kristallisation bei Punkt 5)
      f10: P_Pumpe [W]     (Elektrische Leistung Lösungspumpe)
    """
    tag = "prc"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    a.AMEAddDynamicComponent("dynamic_mux2", mux, "6,1,1,1", (x0, y0))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "6,10,3", (x0 + 105, y0 + 15))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "10,1,1,1", (x0 + 215, y0))
    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)
    l1 = connect(mux, m_out, fn, 1, tag)
    l2 = connect(fn, 0, dmux, d_in, tag)
    return {
        "internals": [mux, fn, dmux, l1, l2],
        "fn": fn,
        "in_T1": (mux, m_ins[0]),
        "in_T4": (mux, m_ins[1]),
        "in_T0": (mux, m_ins[2]),
        "in_Tc": (mux, m_ins[3]),
        "in_xir": (mux, m_ins[4]),
        "in_xia": (mux, m_ins[5]),
        "out_Qgen": (dmux, d_outs[0]),
        "out_Qabs": (dmux, d_outs[1]),
        "out_Qcond": (dmux, d_outs[2]),
        "out_Qevap": (dmux, d_outs[3]),
        "out_mD": (dmux, d_outs[4]),
        "out_f": (dmux, d_outs[5]),
        "out_T5": (dmux, d_outs[6]),
        "out_QLWU": (dmux, d_outs[7]),
        "out_dTkrist": (dmux, d_outs[8]),
        "out_Ppump": (dmux, d_outs[9]),
    }


def set_libr_process_lwu_params(pr):
    fn = pr["fn"]
    # p1 = m_sol_r [kg/s], p2 = eps_LWU [-], p3 = eta_pump [-]
    a.AMESetParameterValue(f"p1@{fn}", "m_sol_r")
    a.AMESetParameterValue(f"p2@{fn}", "eps_LWU")
    a.AMESetParameterValue(f"p3@{fn}", "eta_pump")

    # Exakte ASHRAE-Enthalpie der LiBr-Lösung in kJ/kg (vgl. librlib.py):
    def h_sol(x, t):
        HA = f"(-2024.33 + 163.309*{x} - 4.88161*({x})^2 + 6.302948e-2*({x})^3 - 2.913705e-4*({x})^4)"
        HB = f"(18.2829 - 1.1691757*{x} + 3.248041e-2*({x})^2 - 4.034184e-4*({x})^3 + 1.8520569e-6*({x})^4)"
        HC = f"(-3.7008214e-2 + 2.8877666e-3*{x} - 8.1313015e-5*({x})^2 + 9.9116628e-7*({x})^3 - 4.4441207e-9*({x})^4)"
        return f"({HA} + ({t})*{HB} + ({t})^2*{HC})"

    # Entgasungsbreite dxi >= 0 (glatt)
    dxi = "(0.5*((x6 - x5) + sqrt((x6 - x5)^2 + 1e-6)))"
    mD = f"(p1*{dxi}/x6)"
    ma = f"(p1 - {mD})"

    # Lösungswärmeübertrager (LWÜ): T_5 = T_4 - eps_LWU * (T_4 - T_1)
    T5 = "(x2 - p2*(x2 - x1))"
    h1 = h_sol("x5", "x1")
    h4 = h_sol("x6", "x2")
    h5 = h_sol("x6", T5)
    # Exakte Energiebilanz im LWÜ: m_r * (h3 - h1) = m_a * (h4 - h5)
    h3 = f"({h1} + ({ma}/p1)*({h4} - {h5}))"

    # Wasser/Dampf-Enthalpien in kJ/kg (Bezug h'(0°C) = 0, konsistent mit librlib.py)
    h10 = "(2501.0 + 1.86*x3)"
    h8 = "(4.186*x4)"
    h7 = "(2501.0 + 1.86*x4 + 1.90*(x2 - x4))"

    # 4 Prozesswärmeströme in W (exakte 1.-Hauptsatz-Summe == 0 zu jedem Zeitpunkt!)
    a.AMESetParameterValue(f"fstr1@{fn}", f"-1000.0*({mD}*{h7} + {ma}*{h4} - p1*{h3})")
    a.AMESetParameterValue(f"fstr2@{fn}", f"1000.0*({mD}*{h10} + {ma}*{h5} - p1*{h1})")
    a.AMESetParameterValue(f"fstr3@{fn}", f"1000.0*{mD}*({h7} - {h8})")
    a.AMESetParameterValue(f"fstr4@{fn}", f"-1000.0*{mD}*({h10} - {h8})")

    # Diagnose- & Auslegungsgrößen
    a.AMESetParameterValue(f"fstr5@{fn}", mD)
    f_den = "(0.5*((x6 - x5) + 0.1 + sqrt(((x6 - x5) - 0.1)^2 + 1e-4)))"
    a.AMESetParameterValue(f"fstr6@{fn}", f"x6/{f_den}")
    a.AMESetParameterValue(f"fstr7@{fn}", T5)
    a.AMESetParameterValue(f"fstr8@{fn}", f"{ma}*({h4} - {h5})")
    # Kristallisationstemperatur T_krist(xi_a) nach Kap. 8 (kubischer Fit, Fehler < 0,4 K)
    Tkrist = "(-0.052774*(x6)^3 + 10.183565*(x6)^2 - 644.786886*x6 + 13433.237124)"
    a.AMESetParameterValue(f"fstr9@{fn}", f"{T5} - ({Tkrist})")
    # Lösungspumpenleistung P_P = m_r * (p_c - p_0)[Pa] / (rho * eta_P), rho ~ 1600 kg/m^3
    p0 = "exp(18.89578 - 3999.26/(234.0437 + x3))"
    pc = "exp(18.89578 - 3999.26/(234.0437 + x4))"
    a.AMESetParameterValue(f"fstr10@{fn}", f"p1*(({pc} - {p0})*100.0)/(1600.0*p3)")


# ---------------------------------------------------------------------------
# Superkomponente 3: Kennzahlen & Globale Energiebilanz
# ---------------------------------------------------------------------------
def build_libr_kpi(x0, y0):
    tag = "lkpi"
    mux = f"{tag}_mux"
    fn = f"{tag}_fn"
    dmux = f"{tag}_dmux"
    a.AMEAddDynamicComponent("dynamic_mux2", mux, "4,1,1,1", (x0, y0))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn, "4,8,2", (x0 + 95, y0 + 10))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux, "8,1,1,1", (x0 + 195, y0))
    m_out, m_ins = mux_ports(mux)
    d_in, d_outs = dmux_ports(dmux)
    l1 = connect(mux, m_out, fn, 1, tag)
    l2 = connect(fn, 0, dmux, d_in, tag)
    return {
        "internals": [mux, fn, dmux, l1, l2],
        "fn": fn,
        "in_Q0": (mux, m_ins[0]),
        "in_QH": (mux, m_ins[1]),
        "in_QA": (mux, m_ins[2]),
        "in_Qc": (mux, m_ins[3]),
        "out_Q0": (dmux, d_outs[0]),
        "out_QH": (dmux, d_outs[1]),
        "out_QA": (dmux, d_outs[2]),
        "out_Qc": (dmux, d_outs[3]),
        "out_Qrk": (dmux, d_outs[4]),
        "out_COP": (dmux, d_outs[5]),
        "out_COP_WP": (dmux, d_outs[6]),
        "out_Ebal": (dmux, d_outs[7]),
    }


def set_libr_kpi_params(k):
    fn = k["fn"]
    # x1=Q0[W], x2=QH[W], x3=QA[W], x4=Qc[W]
    a.AMESetParameterValue(f"p1@{fn}", "1000.0")
    a.AMESetParameterValue(f"p2@{fn}", "1.0")
    a.AMESetParameterValue(f"fstr1@{fn}", "x1/p1")
    a.AMESetParameterValue(f"fstr2@{fn}", "x2/p1")
    a.AMESetParameterValue(f"fstr3@{fn}", "x3/p1")
    a.AMESetParameterValue(f"fstr4@{fn}", "x4/p1")
    a.AMESetParameterValue(f"fstr5@{fn}", "(x3 + x4)/p1")
    den = "(0.5*(x2/p1 + 0.5 + sqrt((x2/p1 - 0.5)^2 + 1e-4)))"
    a.AMESetParameterValue(f"fstr6@{fn}", f"(x1/p1)/{den}")
    a.AMESetParameterValue(f"fstr7@{fn}", f"((x3 + x4)/p1)/{den}")
    a.AMESetParameterValue(f"fstr8@{fn}", "(x1 + x2 - x3 - x4)/p1")


# ---------------------------------------------------------------------------
# Gesamtmodell aufbauen, kompilieren & verifizieren
# ---------------------------------------------------------------------------
def build_model():
    for ext in [".ame", "_.results", "_.c", "_.exe", "_.data", "_.err", "_.msg", "_.simlog", "_.var"]:
        fp = os.path.join(OUT_DIR, MODEL_NAME + ext)
        if os.path.exists(fp):
            try:
                os.remove(fp)
            except OSError:
                pass

    a.AMEInitAPI()
    try:
        a.AMECreateCircuit(MODEL_NAME, OUT_DIR)
        setup_global_parameters()

        add_title("Absorptionskältemaschine (H2O / LiBr-Lösung) – Einstufige Anlage mit LWÜ (~100 kW)", (40, 18), size=16, bold=True, color="#1B4F72")
        add_title("Dynamisches Modell nach Kap. 9 (Kältetechnik, ASHRAE-Stoffdaten) | Reihenschaltung Kühlwasser (Absorber -> Verflüssiger) | Kristallisationsüberwachung", (40, 46), size=9, bold=False, color="#566573")

        a.AMEAddComponent("thf_fluid_data_10", "Wasser_Stoffdaten", (22, 235))
        a.AMEChangeSubmodel("Wasser_Stoffdaten", "TFFD3_PURE_WATER", "$AME/libthh/submodels")
        add_title("Reinstwasser\n(TFFD3)", (14, 280), size=8, bold=False, color="#2E86C1")

        # --- 1. AUSTREIBER (oben links, Hochdruck p_c) ---
        add_title("AUSTREIBER / GENERATOR (Hochdruck p_c, Antriebswärme)", (170, 95), size=11, bold=True, color="#922B21")
        gen_u = build_vessel_hx("Austreiber", 170, 130, "UA_gen", "C_gen", "T_gen_init", q_gain="-1", with_source=True, with_sink=True, pipe_below=False)
        a.AMEAddComponent("constant", "c_mhw", (80, 118))
        a.AMEAddComponent("constant", "c_phw", (80, 152))
        a.AMEAddComponent("constant", "c_Thw", (80, 186))
        connect_ortho("c_mhw", 0, gen_u["src"], 0, "hw")
        connect_ortho("c_phw", 0, gen_u["src"], 1, "hw")
        connect_ortho("c_Thw", 0, gen_u["src"], 2, "hw")
        add_sink("T_Heisswasser_Aus", (485, 185))
        connect_ortho(gen_u["ts_w"], 1, "T_Heisswasser_Aus", 0, "hw")

        # --- 2. VERFLÜSSIGER (oben rechts, Hochdruck p_c – Kühlwasser kommt aus Absorber!) ---
        add_title("VERFLÜSSIGER / KONDENSATOR (Hochdruck p_c, Kühlwasser in Reihe)", (930, 95), size=11, bold=True, color="#B9770E")
        cond_u = build_vessel_hx("Verfluessiger", 930, 130, "UA_cond", "C_cond", "T_cond_init", q_gain="1", with_source=False, with_sink=True, pipe_below=False)
        add_sink("T_Kuehlwasser_Aus", (1245, 185))
        connect_ortho(cond_u["ts_w"], 1, "T_Kuehlwasser_Aus", 0, "cw")

        # --- 3. ABSORBER (unten links, Niederdruck p_0 – Kühlwasser-Eintritt!) ---
        add_title("ABSORBER (Niederdruck p_0, Kühlwasser-Eintritt -> Verflüssiger)", (170, 712), size=11, bold=True, color="#1F618D")
        abs_u = build_vessel_hx("Absorber", 170, 805, "UA_abs", "C_abs", "T_abs_init", q_gain="1", with_source=True, with_sink=False, pipe_below=True)
        a.AMEAddComponent("constant", "c_mcw", (80, 915))
        a.AMEAddComponent("constant", "c_pcw", (80, 949))
        a.AMEAddComponent("constant", "c_Tcw", (80, 983))
        connect_ortho("c_mcw", 0, abs_u["src"], 0, "cw")
        connect_ortho("c_pcw", 0, abs_u["src"], 1, "cw")
        connect_ortho("c_Tcw", 0, abs_u["src"], 2, "cw")
        add_sink("T_Kuehlwasser_Mitte", (485, 1005))
        connect_ortho(abs_u["ts_w"], 1, "T_Kuehlwasser_Mitte", 0, "cw")

        # Reihenschaltung Kühlwasser (echte libthh-Rohrleitung!): Absorber-Widerstand -> Verflüssiger-WÜ!
        connect_ortho(abs_u["res"], 1, cond_u["hx"], cond_u["hx_in"], "cw_serie", mode="hvh", mid_offset=895)

        # --- 4. VERDAMPFER (unten rechts, Tiefvakuum p_0, Kaltwasser 12 -> 7 °C) ---
        add_title("VERDAMPFER (Tiefvakuum p_0, Kaltwasser 12 / 7 °C)", (930, 712), size=11, bold=True, color="#117864")
        evap_u = build_vessel_hx("Verdampfer", 930, 805, "UA_evap", "C_evap", "T_evap_init", q_gain="-1", with_source=True, with_sink=True, pipe_below=True)
        a.AMEAddComponent("constant", "c_mchw", (840, 915))
        a.AMEAddComponent("constant", "c_pchw", (840, 949))
        a.AMEAddComponent("constant", "c_Tchw", (840, 983))
        connect_ortho("c_mchw", 0, evap_u["src"], 0, "chw")
        connect_ortho("c_pchw", 0, evap_u["src"], 1, "chw")
        connect_ortho("c_Tchw", 0, evap_u["src"], 2, "chw")
        add_sink("T_Kaltwasser_Aus", (1245, 1005))
        connect_ortho(evap_u["ts_w"], 1, "T_Kaltwasser_Aus", 0, "chw")

        # --- 5. INTERNE SUPERKOMPONENTEN-MODULE (vorübergehend bei y=1400) ---
        eq = build_libr_equilibrium(100, 1400)
        prc = build_libr_process_lwu(650, 1400)
        kpi = build_libr_kpi(1200, 1400)
        dg = build_diag_module(1200, 1750, n_des=1, connect_fn=connect)

        # Splitter für T_1, T_4, T_0, T_c, xi_r, xi_a
        a.AMEAddComponent("splitter3p", "sp_T4", (455, 265))
        a.AMEAddComponent("splitter3p", "sp_Tc", (1215, 265))
        a.AMEAddComponent("splitter2p", "sp_T1", (455, 805))
        a.AMEAddComponent("splitter3p", "sp_T0", (1215, 805))
        a.AMEAddComponent("splitter2p", "sp_xir", (560, 485))
        a.AMEAddComponent("splitter2p", "sp_xia", (560, 540))

        # Prozess-Monitore (Mitte)
        add_title("LÖSUNGSKREISLAUF, LWÜ & KRISTALLISATION", (315, 425), size=11, bold=True, color="#6C3483")
        mid_sinks = [
            ("xi_reiche_Lsg_Prozent", (490, 580)),
            ("xi_arme_Lsg_Prozent", (490, 612)),
            ("p_Verdampfer_mbar", (490, 644)),
            ("p_Verfluessiger_mbar", (490, 676)),
            ("m_Dampf_kg_s", (1050, 480)),
            ("f_Umlaufverhaeltnis", (1050, 518)),
            ("T5_nach_LWU_degC", (1050, 556)),
            ("Q_LWU_kW", (1050, 594)),
            ("dT_Kristallisation_K", (1050, 632)),
            ("P_Loesungspumpe_W", (1050, 670)),
        ]
        for sname, spos in mid_sinks:
            add_sink(sname, spos)

        # KPI-Monitore (rechts)
        add_title("KENNZAHLEN & ENERGIEBILANZ", (1435, 360), size=11, bold=True, color="#196F3D")
        kpi_sinks = [
            ("Q0_Kaelteleistung_kW", (1685, 415)),
            ("QH_Antriebsleistung_kW", (1685, 460)),
            ("QA_Absorber_kW", (1685, 505)),
            ("Qc_Verfluessiger_kW", (1685, 550)),
            ("Q_Rueckkuehlung_ges_kW", (1685, 595)),
            ("COP_zeta", (1685, 640)),
            ("Heizzahl_WP", (1685, 685)),
            ("Energiebilanz_Fehler_kW", (1685, 730)),
        ]
        for sname, spos in kpi_sinks:
            add_sink(sname, spos)

        # Zustandsdiagramm-Monitore (log p,h · T,s · log p,log v) rechts unten
        add_title("ZUSTANDSDIAGRAMME (log p,h · T,s · p,v)", (1435, 768), size=10, bold=True, color="#2874A6")
        diag_sinks = [
            ("Diag_p_mbar", (1685, 805)),
            ("Diag_h_kJ_kg", (1685, 836)),
            ("Diag_T_degC", (1685, 867)),
            ("Diag_s_kJ_kgK", (1685, 898)),
            ("Diag_v_m3_kg", (1685, 929)),
        ]
        for sname, spos in diag_sinks:
            add_sink(sname, spos)

        # --- 6. VERBINDUNGEN ---
        reroute_specs = []

        def wire_ext(c1, p1, c2, p2, prefix, sc1=None, sc1_port=None, sc2=None, sc2_port=None, mode="hvh"):
            ln = connect(c1, p1, c2, p2, prefix)
            end1 = (sc1, sc1_port) if sc1 else (c1, p1)
            end2 = (sc2, sc2_port) if sc2 else (c2, p2)
            reroute_specs.append((ln, end1[0], end1[1], end2[0], end2[1], mode))
            return ln

        connect_ortho(gen_u["t_m"], 1, "sp_T4", 3, "t4")
        connect_ortho(cond_u["t_m"], 1, "sp_Tc", 3, "tc")
        connect_ortho(abs_u["t_m"], 1, "sp_T1", 2, "t1")
        connect_ortho(evap_u["t_m"], 1, "sp_T0", 3, "t0")

        # SC_LiBr_Gleichgewicht
        eq_ports = {}
        eq_ports[wire_ext("sp_T1", 1, *eq["in_T1"], "eq_t1", sc2="SC_LiBr_Gleichgewicht", sc2_port="T_1", mode="vh")] = "T_1"
        eq_ports[wire_ext("sp_T4", 0, *eq["in_T4"], "eq_t4", sc2="SC_LiBr_Gleichgewicht", sc2_port="T_4", mode="vh")] = "T_4"
        eq_ports[wire_ext("sp_T0", 1, *eq["in_T0"], "eq_t0", sc2="SC_LiBr_Gleichgewicht", sc2_port="T_0", mode="vh")] = "T_0"
        eq_ports[wire_ext("sp_Tc", 0, *eq["in_Tc"], "eq_tc", sc2="SC_LiBr_Gleichgewicht", sc2_port="T_c", mode="vh")] = "T_c"
        eq_ports[wire_ext(*eq["out_xir"], "sp_xir", 2, "eq_xr", sc1="SC_LiBr_Gleichgewicht", sc1_port="xi_r", mode="hvh")] = "xi_r"
        eq_ports[wire_ext(*eq["out_xia"], "sp_xia", 2, "eq_xa", sc1="SC_LiBr_Gleichgewicht", sc1_port="xi_a", mode="hvh")] = "xi_a"
        eq_ports[wire_ext(*eq["out_p0"], "p_Verdampfer_mbar", 0, "eq_p0", sc1="SC_LiBr_Gleichgewicht", sc1_port="p_0_mbar", mode="hvh")] = "p_0_mbar"
        eq_ports[wire_ext(*eq["out_pc"], "p_Verfluessiger_mbar", 0, "eq_pc", sc1="SC_LiBr_Gleichgewicht", sc1_port="p_c_mbar", mode="hvh")] = "p_c_mbar"

        connect_ortho("sp_xir", 0, "xi_reiche_Lsg_Prozent", 0, "xr_m")
        connect_ortho("sp_xia", 0, "xi_arme_Lsg_Prozent", 0, "xa_m")

        # SC_LiBr_Prozess_LWU
        prc_ports = {}
        prc_ports[wire_ext("sp_T1", 0, *prc["in_T1"], "pr_t1", sc2="SC_LiBr_Prozess_LWU", sc2_port="T_1", mode="vh")] = "T_1"
        prc_ports[wire_ext("sp_T4", 1, *prc["in_T4"], "pr_t4", sc2="SC_LiBr_Prozess_LWU", sc2_port="T_4", mode="vh")] = "T_4"
        prc_ports[wire_ext("sp_T0", 0, *prc["in_T0"], "pr_t0", sc2="SC_LiBr_Prozess_LWU", sc2_port="T_0", mode="vh")] = "T_0"
        prc_ports[wire_ext("sp_Tc", 1, *prc["in_Tc"], "pr_tc", sc2="SC_LiBr_Prozess_LWU", sc2_port="T_c", mode="vh")] = "T_c"
        prc_ports[wire_ext("sp_xir", 1, *prc["in_xir"], "pr_xr", sc2="SC_LiBr_Prozess_LWU", sc2_port="xi_r", mode="hvh")] = "xi_r"
        prc_ports[wire_ext("sp_xia", 1, *prc["in_xia"], "pr_xa", sc2="SC_LiBr_Prozess_LWU", sc2_port="xi_a", mode="hvh")] = "xi_a"

        prc_ports[wire_ext(*prc["out_Qgen"], gen_u["q_proc"], 0, "pr_qg", sc1="SC_LiBr_Prozess_LWU", sc1_port="Q_gen_W", mode="vh")] = "Q_gen_W"
        prc_ports[wire_ext(*prc["out_Qabs"], abs_u["q_proc"], 0, "pr_qa", sc1="SC_LiBr_Prozess_LWU", sc1_port="Q_abs_W", mode="vh")] = "Q_abs_W"
        prc_ports[wire_ext(*prc["out_Qcond"], cond_u["q_proc"], 0, "pr_qc", sc1="SC_LiBr_Prozess_LWU", sc1_port="Q_cond_W", mode="vh")] = "Q_cond_W"
        prc_ports[wire_ext(*prc["out_Qevap"], evap_u["q_proc"], 0, "pr_qe", sc1="SC_LiBr_Prozess_LWU", sc1_port="Q_evap_W", mode="vh")] = "Q_evap_W"

        prc_ports[wire_ext(*prc["out_mD"], "m_Dampf_kg_s", 0, "pr_md", sc1="SC_LiBr_Prozess_LWU", sc1_port="m_D", mode="hvh")] = "m_D"
        prc_ports[wire_ext(*prc["out_f"], "f_Umlaufverhaeltnis", 0, "pr_f", sc1="SC_LiBr_Prozess_LWU", sc1_port="f", mode="hvh")] = "f"
        prc_ports[wire_ext(*prc["out_T5"], "T5_nach_LWU_degC", 0, "pr_t5", sc1="SC_LiBr_Prozess_LWU", sc1_port="T_5", mode="hvh")] = "T_5"
        prc_ports[wire_ext(*prc["out_QLWU"], "Q_LWU_kW", 0, "pr_ql", sc1="SC_LiBr_Prozess_LWU", sc1_port="Q_LWU", mode="hvh")] = "Q_LWU"
        prc_ports[wire_ext(*prc["out_dTkrist"], "dT_Kristallisation_K", 0, "pr_dk", sc1="SC_LiBr_Prozess_LWU", sc1_port="dT_Krist", mode="hvh")] = "dT_Krist"
        prc_ports[wire_ext(*prc["out_Ppump"], "P_Loesungspumpe_W", 0, "pr_pp", sc1="SC_LiBr_Prozess_LWU", sc1_port="P_Pumpe", mode="hvh")] = "P_Pumpe"

        # SC_LiBr_Kennzahlen
        kpi_ports = {}
        kpi_ports[wire_ext(evap_u["qsens"], 1, *kpi["in_Q0"], "k_q0", sc2="SC_LiBr_Kennzahlen", sc2_port="Q_0_W", mode="hv")] = "Q_0_W"
        kpi_ports[wire_ext(gen_u["qsens"], 1, *kpi["in_QH"], "k_qh", sc2="SC_LiBr_Kennzahlen", sc2_port="Q_H_W", mode="hv")] = "Q_H_W"
        kpi_ports[wire_ext(abs_u["qsens"], 1, *kpi["in_QA"], "k_qa", sc2="SC_LiBr_Kennzahlen", sc2_port="Q_A_W", mode="hv")] = "Q_A_W"
        kpi_ports[wire_ext(cond_u["qsens"], 1, *kpi["in_Qc"], "k_qc", sc2="SC_LiBr_Kennzahlen", sc2_port="Q_c_W", mode="hv")] = "Q_c_W"

        kpi_ports[wire_ext(*kpi["out_Q0"], "Q0_Kaelteleistung_kW", 0, "k_o1", sc1="SC_LiBr_Kennzahlen", sc1_port="Q0_kW", mode="hvh")] = "Q0_kW"
        kpi_ports[wire_ext(*kpi["out_QH"], "QH_Antriebsleistung_kW", 0, "k_o2", sc1="SC_LiBr_Kennzahlen", sc1_port="QH_kW", mode="hvh")] = "QH_kW"
        kpi_ports[wire_ext(*kpi["out_QA"], "QA_Absorber_kW", 0, "k_o3", sc1="SC_LiBr_Kennzahlen", sc1_port="QA_kW", mode="hvh")] = "QA_kW"
        kpi_ports[wire_ext(*kpi["out_Qc"], "Qc_Verfluessiger_kW", 0, "k_o4", sc1="SC_LiBr_Kennzahlen", sc1_port="Qc_kW", mode="hvh")] = "Qc_kW"
        kpi_ports[wire_ext(*kpi["out_Qrk"], "Q_Rueckkuehlung_ges_kW", 0, "k_o5", sc1="SC_LiBr_Kennzahlen", sc1_port="Qrk_kW", mode="hvh")] = "Qrk_kW"
        kpi_ports[wire_ext(*kpi["out_COP"], "COP_zeta", 0, "k_o6", sc1="SC_LiBr_Kennzahlen", sc1_port="COP", mode="hvh")] = "COP"
        kpi_ports[wire_ext(*kpi["out_COP_WP"], "Heizzahl_WP", 0, "k_o7", sc1="SC_LiBr_Kennzahlen", sc1_port="COP_WP", mode="hvh")] = "COP_WP"
        kpi_ports[wire_ext(*kpi["out_Ebal"], "Energiebilanz_Fehler_kW", 0, "k_o8", sc1="SC_LiBr_Kennzahlen", sc1_port="E_bal", mode="hvh")] = "E_bal"

        # SC_Zustandsdiagramme (log p,h · T,s · log p,log v für Kältemittel R718)
        dg_ports = {}
        dg_ports[wire_ext("sp_T0", 2, *dg["in_T0"], "dg_t0", sc2="SC_Zustandsdiagramme", sc2_port="T_0", mode="vh")] = "T_0"
        dg_ports[wire_ext("sp_Tc", 2, *dg["in_Tc"], "dg_tc", sc2="SC_Zustandsdiagramme", sc2_port="T_c", mode="vh")] = "T_c"
        dg_ports[wire_ext("sp_T4", 2, *dg["in_Tdes"], "dg_t4", sc2="SC_Zustandsdiagramme", sc2_port="T_des", mode="vh")] = "T_des"
        dg_ports[wire_ext(*dg["out_p"], "Diag_p_mbar", 0, "dg_op", sc1="SC_Zustandsdiagramme", sc1_port="p_mbar", mode="hvh")] = "p_mbar"
        dg_ports[wire_ext(*dg["out_h"], "Diag_h_kJ_kg", 0, "dg_oh", sc1="SC_Zustandsdiagramme", sc1_port="h_kJ_kg", mode="hvh")] = "h_kJ_kg"
        dg_ports[wire_ext(*dg["out_T"], "Diag_T_degC", 0, "dg_oT", sc1="SC_Zustandsdiagramme", sc1_port="T_degC", mode="hvh")] = "T_degC"
        dg_ports[wire_ext(*dg["out_s"], "Diag_s_kJ_kgK", 0, "dg_os", sc1="SC_Zustandsdiagramme", sc1_port="s_kJ_kgK", mode="hvh")] = "s_kJ_kgK"
        dg_ports[wire_ext(*dg["out_v"], "Diag_v_m3_kg", 0, "dg_ov", sc1="SC_Zustandsdiagramme", sc1_port="v_m3_kg", mode="hvh")] = "v_m3_kg"

        # --- 7. SUBMODELLE & PARAMETER ---
        a.AMEPremierSubmodel()
        issues = a.AMECheckCircuitSubmodels()
        if issues:
            print("WARNUNG CheckCircuitSubmodels:", issues)

        a.AMESetParameterValue("k@c_mhw", "m_hw")
        a.AMESetParameterValue("k@c_phw", "2.0")
        a.AMESetParameterValue("k@c_Thw", "T_hw_in")
        a.AMESetParameterValue("k@c_mcw", "m_cw")
        a.AMESetParameterValue("k@c_pcw", "2.0")
        a.AMESetParameterValue("k@c_Tcw", "T_cw_in")
        a.AMESetParameterValue("k@c_mchw", "m_chw")
        a.AMESetParameterValue("k@c_pchw", "2.0")
        a.AMESetParameterValue("k@c_Tchw", "T_chw_in")

        set_vessel_params(gen_u)
        set_vessel_params(cond_u)
        set_vessel_params(abs_u)
        set_vessel_params(evap_u)
        set_libr_equilibrium_params(eq)
        set_libr_process_lwu_params(prc)
        set_libr_kpi_params(kpi)
        set_diag_params(dg, t_sweep=60.0)

        # --- 8. SUPERKOMPONENTEN KAPSELN & SAUBER ROUTEN ---
        a.AMECreateSupercomponent(tuple(eq["internals"]), "sc_libr_gleichgewicht", "SC_LiBr_Gleichgewicht", "SC_LiBr_Gleichgewicht", "keep", (280, 480))
        name_sc_ports_by_connected_lines("SC_LiBr_Gleichgewicht", eq_ports)

        a.AMECreateSupercomponent(tuple(prc["internals"]), "sc_libr_prozess_lwu", "SC_LiBr_Prozess_LWU", "SC_LiBr_Prozess_LWU", "keep", (710, 470))
        name_sc_ports_by_connected_lines("SC_LiBr_Prozess_LWU", prc_ports)

        a.AMECreateSupercomponent(tuple(kpi["internals"]), "sc_libr_kennzahlen", "SC_LiBr_Kennzahlen", "SC_LiBr_Kennzahlen", "keep", (1450, 460))
        name_sc_ports_by_connected_lines("SC_LiBr_Kennzahlen", kpi_ports)

        a.AMECreateSupercomponent(tuple(dg["internals"]), "sc_zustandsdiagramme", "SC_Zustandsdiagramme", "SC_Zustandsdiagramme", "keep", (1450, 800))
        name_sc_ports_by_connected_lines("SC_Zustandsdiagramme", dg_ports)

        reroute_external_sc_lines(reroute_specs)
        a.AMEPremierSubmodel()

        add_title(
            "Bedienung:\n"
            "• Parameter unter 'Global Parameters' anpassen | Ohne LWÜ (Bsp. 9.3): eps_LWU = 0 setzen\n"
            "• Kristallisationssicherheit: dT_Kristallisation_K > 0 K (Warnung bei < 5 K)\n"
            "• log p,h / T,s / p,v: Diag_p_mbar vs. Diag_h_kJ_kg | Diag_T_degC vs. Diag_s_kJ_kgK | Diag_p_mbar vs. Diag_v_m3_kg",
            (40, 1060), size=8, bold=False, color="#34495E"
        )

        # --- 9. SIMULATIONSPARAMETER, SPEICHERN, KOMPILIEREN & TESTEN ---
        a.AMESetRunParameter("start_time_s", "0")
        a.AMESetRunParameter("stop_time_s", "1800")   # 30 min Anfahr- und Stationärlauf
        a.AMESetRunParameter("interval_s", "1.0")
        a.AMESetRunParameter("tolerance", "1e-6")
        a.AMESaveCircuit()
        print(f"Modell gespeichert: {os.path.join(OUT_DIR, MODEL_NAME + '.ame')}")

        t0 = time.time()
        a.AMEGenerateCode()
        t1 = time.time()
        print(f"Kompilierung erfolgreich in {t1 - t0:.2f} s!")

        a.AMERunSimulation()
        t2 = time.time()
        print(f"Simulation (1800 s = 30 min) erfolgreich in {t2 - t1:.2f} s!")

        def report(label):
            def fv(p):
                return a.AMEGetVariableValues(p, "")[-1][1]
            T4 = fv("t1@Austreiber_Masse")
            Tc = fv("t1@Verfluessiger_Masse")
            T1 = fv("t1@Absorber_Masse")
            T0 = fv("t1@Verdampfer_Masse")
            Tchw_o = fv("sink@T_Kaltwasser_Aus")
            Tcw_m = fv("sink@T_Kuehlwasser_Mitte")
            Tcw_o = fv("sink@T_Kuehlwasser_Aus")
            Thw_o = fv("sink@T_Heisswasser_Aus")
            xir = fv("sink@xi_reiche_Lsg_Prozent")
            xia = fv("sink@xi_arme_Lsg_Prozent")
            p0 = fv("sink@p_Verdampfer_mbar")
            pc = fv("sink@p_Verfluessiger_mbar")
            mD = fv("sink@m_Dampf_kg_s")
            f_u = fv("sink@f_Umlaufverhaeltnis")
            T5 = fv("sink@T5_nach_LWU_degC")
            qlwu = fv("sink@Q_LWU_kW")
            dtk = fv("sink@dT_Kristallisation_K")
            pp = fv("sink@P_Loesungspumpe_W")
            q0 = fv("sink@Q0_Kaelteleistung_kW")
            qh = fv("sink@QH_Antriebsleistung_kW")
            qa = fv("sink@QA_Absorber_kW")
            qc = fv("sink@Qc_Verfluessiger_kW")
            qrk = fv("sink@Q_Rueckkuehlung_ges_kW")
            cop = fv("sink@COP_zeta")
            eb = fv("sink@Energiebilanz_Fehler_kW")
            print(f"\n================ ERGEBNISSE H2O/LiBr ({label}) ================")
            print(f"  Austreiber T4 / HW-Aus : {T4:5.2f} °C  | HW: 95,0 -> {Thw_o:5.2f} °C")
            print(f"  Verflüssiger Tc / pc   : {Tc:5.2f} °C  | pc = {pc:5.2f} mbar | KW-Aus: {Tcw_o:5.2f} °C")
            print(f"  Absorber T1 / KW-Mitte : {T1:5.2f} °C  | KW: 27,5 -> {Tcw_m:5.2f} -> {Tcw_o:5.2f} °C")
            print(f"  Verdampfer T0 / p0     : {T0:5.2f} °C  | p0 = {p0:5.2f} mbar | ChW: 12,0 -> {Tchw_o:5.2f} °C")
            print(f"  Konzentrationen        : xi_r = {xir:5.2f} %, xi_a = {xia:5.2f} % (dxi = {xia-xir:4.2f} %), f = {f_u:5.2f}")
            print(f"  Dampfstrom / LWÜ       : m_D = {mD*1000:5.2f} g/s | T5 = {T5:5.2f} °C | Q_LWU = {qlwu:5.2f} kW")
            print(f"  Kristallisationsabstand: dT_Krist = {dtk:+5.2f} K | P_Pumpe = {pp:4.2f} W")
            print(f"  Leistungen             : Q0 = {q0:6.2f} kW | QH = {qh:6.2f} kW | QA = {qa:6.2f} kW | Qc = {qc:6.2f} kW (QR = {qrk:6.2f} kW)")
            print(f"  COP zeta               : {cop:.3f}  | Energiebilanz-Fehler: {eb:+.5f} kW ({eb/max(q0+qh,1e-6)*100:+.4f} %)")

        report("Referenz mit LWÜ, eps_LWU = 0,70")

        # Gegentest ohne LWÜ (wie Beispiel 9.3!)
        a.AMESetGlobalParameterValue("eps_LWU", "0.0")
        a.AMERunSimulation()
        report("Ohne LWÜ (Beispiel 9.3), eps_LWU = 0,00")

        # Zurück auf Referenz & speichern
        a.AMESetGlobalParameterValue("eps_LWU", "0.70")
        a.AMERunSimulation()
        a.AMESaveCircuit()
        print("\nFertig! LiBr-Modell und Simulationsergebnisse gespeichert.")

    finally:
        a.AMECloseCircuit(False)
        a.AMECloseAPI()

    # Maßgeschneiderte Amesim-Superkomponenten-Icons (SVG) direkt ins .ame-Archiv einbetten
    from sc_icons import embed_supercomponent_icons
    embed_supercomponent_icons(os.path.join(OUT_DIR, MODEL_NAME + ".ame"))


if __name__ == "__main__":
    build_model()
