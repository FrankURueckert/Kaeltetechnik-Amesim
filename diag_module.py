# -*- coding: utf-8 -*-
"""
Wiederverwendbares Simcenter-Amesim-Superkomponenten-Modul 'SC_Zustandsdiagramme'
für Kältemittel Wasser (R718) in Sorptionskältemaschinen.

Erzeugt 5 direkt plottbare Ausgangssignale für einen geschlossenen, periodisch
durchfahrenen Kältemittel-Kreisprozess (4 -> 1 -> 2 -> 2' -> 3 -> 4, T_sweep = 60 s):
  - Diag_p_mbar     : Druck p [mbar]
  - Diag_h_kJ_kg    : Spezifische Enthalpie h [kJ/kg]  (Bezug h'(0 °C) = 0 kJ/kg, IAPWS-95)
  - Diag_T_degC     : Temperatur theta [°C]
  - Diag_s_kJ_kgK   : Spezifische Entropie s [kJ/(kg·K)]
  - Diag_v_m3_kg    : Spezifisches Volumen v [m³/kg]

Damit lassen sich direkt in Simcenter Amesim per X-Y-Plot erzeugen:
  * log p,h-Diagramm  : X = Diag_h_kJ_kg,  Y = Diag_p_mbar (Y logarithmisch)
  * T,s-Diagramm      : X = Diag_s_kJ_kgK, Y = Diag_T_degC
  * log p,log v-Diagr.: X = Diag_v_m3_kg,  Y = Diag_p_mbar (beide Achsen logarithmisch)
"""

import ame_apy as a


def _mux_ports(alias):
    n = a.AMEGetNumberOfPorts(alias)
    pts = [a.AMEGetPortPosition(alias, i) for i in range(n)]
    out_p = max(range(n), key=lambda i: pts[i][0])
    in_ps = sorted([i for i in range(n) if i != out_p], key=lambda i: pts[i][1])
    return out_p, in_ps


def _dmux_ports(alias):
    n = a.AMEGetNumberOfPorts(alias)
    pts = [a.AMEGetPortPosition(alias, i) for i in range(n)]
    in_p = min(range(n), key=lambda i: pts[i][0])
    out_ps = sorted([i for i in range(n) if i != in_p], key=lambda i: pts[i][1])
    return in_p, out_ps


def build_diag_module(x0, y0, n_des=1, connect_fn=None):
    """
    Baut die internen Blöcke für SC_Zustandsdiagramme (rein algebraisch, 0 Zustände, 0 Schleifen).
    n_des = 1 (LiBr: T_0, T_c, T_des) oder n_des = 2 (Adsorption: T_0, T_c, T_ads1, T_ads2).
    """
    p = "dg"
    clk = f"{p}_clk"
    mod = f"{p}_mod"
    mux1 = f"{p}_mux1"
    fn1 = f"{p}_fn1"
    fn2 = f"{p}_fn2"
    dmux2 = f"{p}_dmux2"

    n_in = 3 + n_des  # (T_0, T_c, T_des[, T_ads2], t_mod)

    a.AMEAddComponent("clock", clk, (x0, y0 + 100))
    a.AMEAddComponent("modulo", mod, (x0 + 85, y0 + 100))

    a.AMEAddDynamicComponent("dynamic_mux2", mux1, f"{n_in},1,1,1", (x0 + 185, y0 + 25))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn1, f"{n_in},3,0", (x0 + 285, y0 + 35))
    a.AMEAddDynamicComponent("dynamic_expressions2", fn2, "3,5,0", (x0 + 385, y0 + 35))
    a.AMEAddDynamicComponent("dynamic_dmux2", dmux2, "5,1,1,1", (x0 + 485, y0 + 20))

    m1_out, m1_ins = _mux_ports(mux1)
    d2_in, d2_outs = _dmux_ports(dmux2)

    ls = []
    # Taktgeber (mod 60 s) -> letzter Eingang von mux1
    ls.append(connect_fn(clk, 0, mod, 1, f"{p}_c1"))
    ls.append(connect_fn(mod, 0, mux1, m1_ins[-1], f"{p}_c2"))

    # Kaskade mux1 -> fn1 (p, h, T) -> fn2 (p, h, T, s, v) -> dmux2
    ls.append(connect_fn(mux1, m1_out, fn1, 1, f"{p}_m1"))
    ls.append(connect_fn(fn1, 0, fn2, 1, f"{p}_m2"))
    ls.append(connect_fn(fn2, 0, dmux2, d2_in, f"{p}_m3"))

    res = {
        "internals": [clk, mod, mux1, fn1, fn2, dmux2] + ls,
        "mod": mod, "fn1": fn1, "fn2": fn2, "n_des": n_des,
        "in_T0": (mux1, m1_ins[0]),
        "in_Tc": (mux1, m1_ins[1]),
        "out_p": (dmux2, d2_outs[0]),
        "out_h": (dmux2, d2_outs[1]),
        "out_T": (dmux2, d2_outs[2]),
        "out_s": (dmux2, d2_outs[3]),
        "out_v": (dmux2, d2_outs[4]),
    }
    if n_des == 1:
        res["in_Tdes"] = (mux1, m1_ins[2])
    else:
        res["in_Tads1"] = (mux1, m1_ins[2])
        res["in_Tads2"] = (mux1, m1_ins[3])
    return res


def set_diag_params(dg, t_sweep=60.0):
    """Setzt die exakten IAPWS-95-kalibrierten R718-Zustandsgleichungen in fn1 und fn2."""
    a.AMESetParameterValue(f"tetmin@{dg['mod']}", "0")
    a.AMESetParameterValue(f"tetmax@{dg['mod']}", f"{float(t_sweep):.1f}")

    fn1 = dg["fn1"]
    fn2 = dg["fn2"]

    if dg["n_des"] == 1:
        Tdes_raw = "x3"
        u_expr = f"(x4/{float(t_sweep):.1f})"
    else:
        Tdes_raw = "max(x3,x4)"
        u_expr = f"(x5/{float(t_sweep):.1f})"

    T0 = "max(0.5,x1)"
    Tc = f"max({T0}+2.0,x2)"
    Tdes = f"max({Tc}+2.0,{Tdes_raw})"

    # 5 monotone Rampen r1..r5 in [0, 1] mit exakten ganzzahligen Eck-Sekunden (0, 15, 30, 36, 48, 60 s)
    r1 = f"min(1.0,max(0.0,{u_expr}/0.25))"
    r2 = f"min(1.0,max(0.0,({u_expr}-0.25)/0.25))"
    r3 = f"min(1.0,max(0.0,({u_expr}-0.50)/0.10))"
    r4 = f"min(1.0,max(0.0,({u_expr}-0.60)/0.20))"
    r5 = f"min(1.0,max(0.0,({u_expr}-0.80)/0.20))"

    lnp0 = f"(18.89578-3999.26/(234.0437+{T0}))"
    lnpc = f"(18.89578-3999.26/(234.0437+{Tc}))"
    lnp = f"({lnp0}+({lnpc}-{lnp0})*({r2}-{r5}))"

    h1 = f"(2501.0+1.86*{T0})"
    h2p = f"(2501.0+1.86*{Tc})"
    h2 = f"({h2p}+1.90*({Tdes}-{Tc}))"
    h3 = f"(4.186*{Tc})"

    # fn1 Ausgänge: y1 = p [mbar], y2 = h [kJ/kg], y3 = T [°C]
    a.AMESetParameterValue(f"fstr1@{fn1}", f"exp({lnp})")
    a.AMESetParameterValue(
        f"fstr2@{fn1}",
        f"{h3}+({h1}-{h3})*{r1}+({h2}-{h1})*{r2}+({h2p}-{h2})*{r3}+({h3}-{h2p})*{r4}"
    )
    a.AMESetParameterValue(
        f"fstr3@{fn1}",
        f"(3999.26/(18.89578-{lnp})-234.0437)+({Tdes}-{Tc})*({r2}-{r3})"
    )

    # fn2 Eingänge: x1 = p [mbar], x2 = h [kJ/kg], x3 = T [°C]
    # fn2 Ausgänge: y1 = p, y2 = h, y3 = T, y4 = s [kJ/(kg·K)], y5 = v [m³/kg]
    Ts = "(3999.26/(18.89578-log(max(1.0,x1)))-234.0437)"
    TsK = f"({Ts}+273.15)"
    hl = f"(4.186*{Ts})"
    hv = f"(2501.0+1.86*{Ts})"
    xq = f"min(1.0,max(0.0,(x2-{hl})/max(1.0,{hv}-{hl})))"
    TK = f"({TsK}+max(0.0,x3-{Ts}))"

    a.AMESetParameterValue(f"fstr1@{fn2}", "x1")
    a.AMESetParameterValue(f"fstr2@{fn2}", "x2")
    a.AMESetParameterValue(f"fstr3@{fn2}", "x3")
    a.AMESetParameterValue(
        f"fstr4@{fn2}",
        f"4.186*log({TsK}/273.15)+{xq}*({hv}-{hl})/{TsK}+1.86*log({TK}/{TsK})"
    )
    a.AMESetParameterValue(
        f"fstr5@{fn2}",
        f"0.001005+{xq}*(461.52*{TK}/(max(1.0,x1)*100.0)-0.001005)"
    )
