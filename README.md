# Simcenter Amesim-Modelle: Thermische Sorptionskältemaschinen

> **Projekt-Webseite (GitHub Pages):** [https://frankurueckert.github.io/Kaeltetechnik-Amesim/](https://frankurueckert.github.io/Kaeltetechnik-Amesim/)  
> Begleitende Simulationsmodelle und Dokumentation zum Lehr- und Übungsbuch **„Kältetechnik“** (Prof. Dr.-Ing. Frank Ulrich Rückert, ISBN 978-3-6957-3674-4).

Dynamische Systemmodelle für **Simcenter Amesim 2404** (ausschließlich Standardbibliotheken `libthh`, `libth`, `libsig` – vollständig selbstständig lauffähig ohne externe Benutzerbibliotheken):

1. **Adsorptionskältemaschine (Silicagel / Wasser R718)** – 2-Adsorber-System (~11 kW, angelehnt an Kap. 10, Beispiele 10.1 & 10.2)
2. **Absorptionskältemaschine (H$_2$O / LiBr-Lösung)** – einstufige Anlage mit LWÜ & ASHRAE-Stoffdaten (~92–100 kW, angelehnt an Kap. 9, Beispiele 9.1 – 9.3)

---

## Dateien im Verzeichnis

| Datei | Beschreibung |
|:---|:---|
| `Simcenter_Amesim_Sorptionskaelteanlagen_Dokumentation.docx` | Ausführliche Word-Dokumentation beider Modelle mit 29 nativen Word-Formeln (OMML), 8 Abbildungen (300 dpi), 11 Tabellen, vollständiger Stoffwert-Dokumentation & Literaturverzeichnis |
| `Adsorptionskaelteanlage_Silicagel.ame` | Fertig kompiliertes und simuliertes Amesim-Modell der Adsorptionskältemaschine (Silicagel / H$_2$O, 7 Superkomponenten inkl. `SC_Zustandsdiagramme`) |
| `Absorptionskaelteanlage_LiBr.ame` | Fertig kompiliertes und simuliertes Amesim-Modell der H$_2$O/LiBr-Absorptionskältemaschine (4 Superkomponenten inkl. `SC_Zustandsdiagramme`) |
| `build_adsorptionskaelteanlage_silicagel.py` / `build_absorptionskaelteanlage_libr.py` | Reproduzierbare Python-Skripte (`ame_apy`) für beide Sorptionsmodelle |
| `diag_module.py` | Wiederverwendbares Superkomponenten-Modul `SC_Zustandsdiagramme` (60-s-Sweep für $\log p,h$, $T,s$, $\log p,\log v$) |
| `plot_ergebnisse_silicagel.py` / `plot_ergebnisse_libr.py` / `plot_zustandsdiagramme.py` | Auswertungs-, Zustandsdiagramm- und Parameterstudien-Skripte (direkt über `ame_apy` & CoolProp IAPWS-95) |
| `render_amesim_sketches.py` / `sc_icons.py` / `create_word_doc.py` | Skripte für 10 maßgeschneiderte Amesim-Superkomponenten-SVG-Icons (`sc_icons/`), native Qt6/SVG-Schaltbilder (300 dpi) und die Word-Dokumentation |
| `*_Sketch.png`, `*_Architektur.png`, `*_Auswertung.png`, `*_Zustandsdiagramme.png` | Hochauflösende (300 dpi) Schaltbilder, Architektur-, Ergebnis- und 3-Panel-Zustandsdiagramme beider Anlagen |

---

## Modellarchitektur in Simcenter Amesim

Das Modell kombiniert reale physikalische Wasserkreisläufe und thermische Massen auf der Hauptebene mit sieben (Adsorption) bzw. vier (H$_2$O/LiBr) sauber gekapselten, portbeschrifteten **Superkomponenten**:

1. **Thermohydraulische Wasserkreisläufe (`libthh`, Reinstwasser `TFFD3_PURE_WATER`)**:
   - **Adsorber 1 & 2**: Modulierte Wasserquellen (`TFMPT0`), Wärmeübertragerrohre (`TFPHE00`), Wasseraustritts-Temperatursensoren (`TFTS10`), hydraulische Widerstände (`TF230`) und Druckrandbedingungen (`TFPTS`).
   - **Verflüssiger (Kondensator)**: Kühlwasserkreis ($27\,\text{°C}$, $1{,}2\,\text{kg/s}$).
   - **Verdampfer**: Kaltwasserkreis ($12\,\text{°C}$ Vorlauf, $0{,}65\,\text{kg/s}$, Austritt $\approx 7\text{--}10\,\text{°C}$).
2. **Thermische Massen & Sensorik (`libth`)**:
   - `THC100` für Adsorber 1 & 2 ($C_{\text{Bett}} = m_{\text{Ads}} c_{\text{Ads}} + m_{\text{WÜ}} c_{\text{WÜ}} = 59{,}3\,\text{kJ/K}$), Verflüssiger ($20\,\text{kJ/K}$) und Verdampfer ($45\,\text{kJ/K}$).
   - Wärmestromsensoren (`THPOT0`), Temperatursensoren (`THTS0`) und gesteuerte Wärmequellen (`THHC0`) für Sorption, Kondensation und Verdampfung.
3. **Superkomponenten (`libsig`)**:
   - `SC_Zyklussteuerung`: Periodische 4-Wege-Umschaltung mit Halbzyklusdauer `t_half`, Ventil-Stellzeitkonstante `tau_valve` und optionaler **Wärmerückgewinnung** (`t_HR > 0`: interne Wasserkopplung zwischen Adsorber 1 und 2).
   - `SC_Sorption_Ads1` & `SC_Sorption_Ads2`: Silicagel/Wasser-Modellisotherme $X^*(\varphi) = X_0\,\varphi^n$ ($X_0 = 0{,}45$, $n = 0{,}9$), Arrhenius-LDF-Kinetik $k_{\text{LDF}}(T) = k_0 \exp(-E_a / (R T))$, selbsttätige Dampfklappen-Logik (isostere Aufheizung/Abkühlung und isobare Desorption/Adsorption entstehen dynamisch aus $p_{\text{Bett}}(T, X)$ vs. $p_0, p_c$), Isosteren-Kammerdruck und energieerhaltende Sorptionswärme inkl. Dampfüberhitzung.
   - `SC_Verfluessiger_Physik`: Dampfdruckkurve $p_c = p_s(T_c)$ (Antoine-Fit $< 0{,}22\,\%$ Fehler über $0\text{--}100\,\text{°C}$) und Kondensationswärme.
   - `SC_Verdampfer_Physik`: Dampfdruckkurve $p_0 = p_s(T_0)$ und Verdampfungskälte $-\dot m_{\text{Ads}}[h''(T_0) - h'(T_c)]$.
   - `SC_Kennzahlen_KPI`: Momentane und über einen Vollzyklus ($2\,t_{1/2}$) gleitend gemittelte Leistungen ($\dot Q_0, \dot Q_H, \dot Q_A, \dot Q_c$), Wärmeverhältnis $\zeta$ (COP), SCP und Energiebilanz-Residuum.
   - `SC_Zustandsdiagramme` (in beiden Modellen integriert): Rein algebraischer 60-s-Sweep (`CLOC` → `MOD00` → 2× `DYNFUNC00`, 0 Zustände) über den geschlossenen R718-Kreisprozess ($4 \to 1 \to 2 \to 2' \to 3 \to 4$) mit 5 direkt plottbaren Signalen (`Diag_p_mbar`, `Diag_h_kJ_kg`, `Diag_T_degC`, `Diag_s_kJ_kgK`, `Diag_v_m3_kg`).

---

## Herkunft der Stoffwerte (Kurzübersicht, ausführlich im Word-Manual Kap. 1.2 & 4.3)

- **H$_2$O/LiBr-Lösung (Dühring & Enthalpie):** ASHRAE Handbook – Fundamentals / L. A. McNeely (1979), *ASHRAE Transactions* 85(1):413–434 (identisch zu Lehrbuch `librlib.py` & Anhang B; Bezug $h'(0\,\text{°C}) = 0\,\text{kJ/kg}$). Kristallisationsgrenze: kubischer Fit ($\le 0{,}36\,\text{K}$) an die 6 Löslichkeits-Stützpunkte aus Kap. 8.
- **Kältemittel Wasser (R718, $0\text{--}100\,\text{°C}$):** Antoine- & Dampfkorrelationen kalibriert gegen **IAPWS-95** (Wagner & Pruß 2002) via **CoolProp `Water`** (Bell et al. 2014); Fehler im Arbeitsbereich $4\text{--}50\,\text{°C}$: $p_s < 0{,}21\,\%$, $h'', s'' < 0{,}10\,\%$, $v'' < 0{,}43\,\%$.
- **Externe Wasserkreisläufe:** Simcenter Amesim Standardfluid `TFFD3_PURE_WATER` (`libthh`).
- **Silicagel / Wasser:** Modellisotherme $X^*(\varphi) = 0{,}45\,\varphi^{0{,}9}$ und Bettparameter aus Lehrbuch Kap. 10 (Bsp. 10.1 & 10.2); Arrhenius-LDF-Kinetik (Typ-RD) nach Sakoda & Suzuki (1984) und Chua et al. (1999).

---

## Einstellbare Globale Parameter (`Global Parameters`)

| Gruppe | Parameter (Standardwert) | Bedeutung |
|:---|:---|:---|
| `1_Betriebsbedingungen` | `T_hw_in` ($85\,\text{°C}$), `T_cw_in` ($27\,\text{°C}$), `T_chw_in` ($12\,\text{°C}$), `m_hw`, `m_cw_ads`, `m_cw_cond`, `m_chw` | Vorlauftemperaturen und Wassermassenströme |
| `2_Zyklussteuerung` | `t_half` ($420\,\text{s}$), `t_HR` ($0\,\text{s}$), `tau_valve` ($3\,\text{s}$) | Halbzykluszeit, Wärmerückgewinnung (z. B. `30..40 s`), Ventilzeitkonstante |
| `3_Adsorber_Silicagel` | `m_ads` ($40\,\text{kg}$), `c_ads`, `m_hx` ($25\,\text{kg}$), `c_hx`, `dh_ads` ($2800\,\text{kJ/kg}$), `X0_iso`, `n_iso`, `k0_ldf`, `Ea_R` | Stoff-, Bett- und Kinetikparameter |
| `4_Waermeuebertrager` | `UA_bed` ($3500\,\text{W/K}$), `UA_cond` ($4500\,\text{W/K}$), `UA_evap` ($3800\,\text{W/K}$), `C_cond`, `C_evap`, `V_hx_*` | Wärmedurchgangswerte, thermische Massen und Rohrvolumina |
| `5_Anfangswerte` | `T_ads1_init`, `X_ads1_init`, `T_ads2_init`, `X_ads2_init`, `T_cond_init`, `T_evap_init` | Startzustände (gegenphasig initialisiert) |

---

## Verifizierte Simulationsergebnisse (4 Vollzyklen = 3360 s)

Das Modell ist rein explizit (22 Zustandsgrößen, 0 algebraische Schleifen), kompiliert in ca. $2{,}3\,\text{s}$ und simuliert $3360\,\text{s}$ in ca. $3\,\text{s}$.

### Referenzbetrieb ($t_{1/2} = 7\,\text{min} = 420\,\text{s}$)

| Größe | Ohne WRG (`t_HR = 0 s`) | Mit WRG (`t_HR = 35 s`) |
|:---|:---:|:---:|
| Adsorber-Temperaturbereich $\vartheta_{\text{Ads,1}}$ | $32{,}2 \dots 80{,}7\,\text{°C}$ | $32{,}3 \dots 80{,}4\,\text{°C}$ |
| Nutzbare Beladungsdifferenz $\Delta X$ | $0{,}0484\,\text{kg/kg}$ | $0{,}0462\,\text{kg/kg}$ |
| Mittl. Verdampfertemperatur $\overline{\vartheta}_0$ / Druck $\overline{p}_0$ | $5{,}11\,\text{°C}$ / $8{,}82\,\text{mbar}$ | $5{,}42\,\text{°C}$ / $9{,}04\,\text{mbar}$ |
| Kaltwasser-Austrittstemperatur $\vartheta_{\text{KW,aus}}$ (bei $12\,\text{°C}$ Ein) | $7{,}0 \dots 10{,}5\,\text{°C}$ (Mittel $7{,}99\,\text{°C}$) | $7{,}1 \dots 11{,}2\,\text{°C}$ (Mittel $8{,}17\,\text{°C}$) |
| Mittl. Verflüssigertemperatur $\overline{\vartheta}_c$ / Druck $\overline{p}_c$ | $31{,}86\,\text{°C}$ / $47{,}49\,\text{mbar}$ | $31{,}64\,\text{°C}$ / $46{,}95\,\text{mbar}$ |
| Mittlere Kälteleistung $\overline{\dot Q}_0$ | **$10{,}94\,\text{kW}$** | **$10{,}45\,\text{kW}$** |
| Mittlere Antriebsleistung $\overline{\dot Q}_H$ | **$20{,}26\,\text{kW}$** | **$17{,}12\,\text{kW}$** |
| Mittlere Rückkühlleistung $\overline{\dot Q}_A + \overline{\dot Q}_c$ | $31{,}19\,\text{kW}$ | $27{,}51\,\text{kW}$ |
| Thermisches Wärmeverhältnis $\zeta$ (COP) | **$0{,}540$** | **$0{,}610$** (+13 %) |
| Specific Cooling Power (SCP) | $136{,}8\,\text{W/kg}$ | $130{,}6\,\text{W/kg}$ |
| Globale Energiebilanz-Abweichung | $+0{,}022\,\%$ | $+0{,}212\,\%$ |

### Zykluszeitstudie (Simcenter Amesim)

| $t_{1/2}$ | $\overline{\dot Q}_0$ (ohne WRG) | COP $\zeta$ (ohne WRG) | $\overline{\dot Q}_0$ (WRG 30 s) | COP $\zeta$ (WRG 30 s) |
|:---:|:---:|:---:|:---:|:---:|
| $3\,\text{min}$ | $9{,}96\,\text{kW}$ | $0{,}379$ | $8{,}83\,\text{kW}$ | $0{,}442$ |
| $4\,\text{min}$ | $10{,}57\,\text{kW}$ | $0{,}441$ | $9{,}75\,\text{kW}$ | $0{,}509$ |
| $5\,\text{min}$ | $10{,}84\,\text{kW}$ | $0{,}485$ | $10{,}22\,\text{kW}$ | $0{,}552$ |
| $7\,\text{min}$ | **$10{,}94\,\text{kW}$** | $0{,}540$ | **$10{,}55\,\text{kW}$** | $0{,}604$ |
| $10\,\text{min}$ | $10{,}56\,\text{kW}$ | $0{,}585$ | $10{,}33\,\text{kW}$ | $0{,}644$ |
| $15\,\text{min}$ | $9{,}47\,\text{kW}$ | **$0{,}622$** | $9{,}36\,\text{kW}$ | **$0{,}674$** |

---

## Hinweise zur Verwendung in Simcenter Amesim

1. `Adsorptionskaelteanlage_Silicagel.ame` oder `Absorptionskaelteanlage_LiBr.ame` direkt in **Simcenter Amesim 2404** öffnen (in einem Dateipfad ohne Umlaute).
2. Im Modus **Simulation** können die gespeicherten Referenzergebnisse direkt geplottet werden (alle Hauptgrößen liegen als klar benannte Signale rechts bzw. an den Komponenten an).
3. **$\log p,h$-, $T,s$- und $\log p,\log v$-Diagramme in Amesim plotten** (letzte 60 s einblenden):
   - $\log p,h$: X = `sink@Diag_h_kJ_kg`, Y = `sink@Diag_p_mbar` (Y logarithmisch)
   - $T,s$: X = `sink@Diag_s_kJ_kgK`, Y = `sink@Diag_T_degC`
   - $\log p,\log v$: X = `sink@Diag_v_m3_kg` (X log.), Y = `sink@Diag_p_mbar` (Y log.)
4. **Isosterendiagramm (Adsorption) plotten**: X-Y-Plot mit X = `t1@Adsorber1_Masse` und Y = `sink@p_Adsorber1_mbar` (Y-Achse logarithmisch, letzte 840 s).
5. **Wärmerückgewinnung / LWÜ testen**: In *Global Parameters* `t_HR = 35 s` (Adsorption) bzw. `eps_LWU = 0` (H$_2$O/LiBr, Bsp. 9.3) setzen und neu simulieren.
6. **Modelle, Diagramme & Word-Dokumentation per Skript reproduzieren**:
   ```powershell
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" build_adsorptionskaelteanlage_silicagel.py
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" build_absorptionskaelteanlage_libr.py
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" plot_ergebnisse_silicagel.py
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" plot_ergebnisse_libr.py
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" plot_zustandsdiagramme.py
   & "C:\Program Files\Simcenter\2404\Amesim\python.bat" render_amesim_sketches.py
   & "C:\Program Files\Simcenter\2404\Amesim\sys\python\win64\python.exe" create_word_doc.py
   ```
