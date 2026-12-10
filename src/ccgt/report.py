"""Generate the technical paper (PDF) from results/design_point.json and figures/."""
import json, os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether)

ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=ss["Normal"], fontSize=9.6, leading=13, alignment=TA_JUSTIFY, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=13.5, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor("#0b3d6b"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11, spaceBefore=7, spaceAfter=3, textColor=colors.HexColor("#1f5f99"))
EQ = ParagraphStyle("eq", parent=BODY, alignment=TA_CENTER, fontName="Helvetica-Oblique", spaceBefore=2, spaceAfter=6, backColor=colors.HexColor("#f3f6fa"))
CAP = ParagraphStyle("cap", parent=BODY, fontSize=8.3, leading=10.5, alignment=TA_CENTER, textColor=colors.HexColor("#444444"))
TITLE = ParagraphStyle("t", parent=ss["Title"], fontSize=19, leading=23, spaceAfter=4)
SUB = ParagraphStyle("s", parent=BODY, alignment=TA_CENTER, fontSize=10, textColor=colors.HexColor("#444444"))


CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.4, leading=10, alignment=0, spaceAfter=0)
CELLH = ParagraphStyle("cellh", parent=CELL, textColor=colors.white, fontName="Helvetica-Bold")


def tbl(rows, widths=None, head=True):
    rows = [[Paragraph(x, CELLH if (head and ri == 0) else CELL) if isinstance(x, str) else x for x in r] for ri, r in enumerate(rows)]
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("FONTSIZE", (0, 0), (-1, -1), 8.4), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6fa")])]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d6b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(st)); return t


def fig(path, w_cm, cap):
    from PIL import Image as PI
    iw, ih = PI.open(path).size
    w = w_cm * cm
    return KeepTogether([Image(path, width=w, height=w * ih / iw), Paragraph(cap, CAP), Spacer(1, 6)])


def build(root="."):
    R = json.load(open(f"{root}/results/design_point.json"))
    g, h, s, c, p, m, i = R["gt"], R["hrsg"], R["st"], R["cond"], R["plant"], R["mech"], R["inputs"]
    C = lambda K: K - 273.15
    P = lambda t: Paragraph(t, BODY)
    story = []
    story += [Spacer(1, 30), Paragraph("Design and Thermo-Mechanical Analysis of a %.0f MW Single-Shaft Combined-Cycle Power Plant" % (p["P_net"] / 1e3), TITLE),
              Paragraph("Gas turbine, two-pressure heat-recovery steam generator, steam turbine and surface condenser: "
                        "first-principles calculation, mechanical sizing, parametric study and 3D layout", SUB),
              Spacer(1, 6), Paragraph("Open-source engineering study - reproducible with <font face='Courier'>python run_all.py</font>", SUB), Spacer(1, 14)]
    story.append(Paragraph("Abstract", H1))
    story.append(P("This paper documents the complete conceptual design of a 1x1x1 combined-cycle gas-turbine (CCGT) power plant. A variable-specific-heat "
                   "Brayton model of the gas turbine (pressure ratio %.0f, rotor-inlet temperature %.0f &deg;C) is coupled to a two-pressure heat-recovery steam generator "
                   "(HRSG, %.0f/%.0f bar) designed by pinch analysis, a non-reheat steam turbine and a titanium-tube surface condenser. Steam properties are evaluated with "
                   "IAPWS-95 through CoolProp. At ISO-type conditions the plant delivers <b>%.1f MW net at %.1f %% (LHV) efficiency</b> (heat rate %.0f kJ/kWh, %.0f g CO<sub>2</sub>/kWh). "
                   "On a hot 35 &deg;C day output falls to %.1f MW. The thermodynamic results drive mechanical sizing of the main-steam pipe (ASME B31.1), HP drum, last-stage LP blading, "
                   "shafts, condenser tube bundle, HRSG casing and stack, and a parametric 3D model whose dimensions are generated from the calculations. "
                   "A 24-test verification suite checks first-law closure (residual %.0e), second-law bounds, steam-table agreement and literature ranges."
                   % (i["PR"], C(i["TIT"]), i["P_hp"] / 1e5, i["P_lp"] / 1e5, p["P_net"] / 1e3, p["eta_cc"] * 100, p["heat_rate_kJ_kWh"], p["co2_g_kWh"],
                      R["site_35C"]["P_net_MW"], abs(p["closure"]))))
    story.append(P("<b>Keywords:</b> combined cycle, HRSG, pinch analysis, Brayton cycle, Rankine cycle, surface condenser, ASME B31.1, turbine blade stress."))

    story.append(Paragraph("1. Introduction and plant concept", H1))
    story.append(P("Combined-cycle plants are the most efficient fossil-fuelled power generators in commercial service because the exhaust of a high-temperature gas turbine "
                   "(topping cycle) is still hot enough (%.0f &deg;C here) to raise steam for a Rankine bottoming cycle. This study selects a single-shaft arrangement: gas turbine, "
                   "generator and steam turbine on one train at 3000 rpm (50 Hz grid), with the steam turbine connected through a synchronous self-shifting (SSS) clutch. "
                   "Natural gas is the fuel (LHV %.0f MJ/kg). The design objective is a credible, internally consistent conceptual design that a mechanical engineer can audit end-to-end."
                   % (C(g["T4"]), i["LHV"] / 1e3)))
    story.append(fig("figures/01_plant_schematic.png", 16.5, "Figure 1. Plant schematic with design-point state values (generated from the model)."))

    story.append(Paragraph("2. Design basis", H1))
    rows = [["Parameter", "Value", "Parameter", "Value"],
            ["Ambient (ISO)", "%.0f &deg;C, %.3f bar" % (C(i["T_amb"]), i["p_amb"]), "Compressor ratio", "%.0f" % i["PR"]],
            ["Air mass flow", "%.0f kg/s" % g["m_air"], "Rotor-inlet temp.", "%.0f &deg;C" % C(i["TIT"])],
            ["Compressor eta_is", "%.2f" % i["eta_c"], "Turbine eta_is", "%.2f" % i["eta_t"]],
            ["HP / LP drum", "%.0f / %.0f bar" % (i["P_hp"] / 1e5, i["P_lp"] / 1e5), "Evaporator pinch", "%.0f K" % i["dT_pp"]],
            ["HP / LP turbine eta_is", "%.2f / %.2f" % (i["eta_hp"], i["eta_lp"]), "Cooling water in / rise", "%.0f &deg;C / %.0f K" % (C(i["T_cw_in"]), i["dT_cw"])],
            ["Condenser TTD", "%.0f K" % i["TTD"], "Condenser pressure", "%.1f kPa" % (s["Pc"] / 1e3)],
            ["Fuel", "CH<sub>4</sub>-rich gas, LHV %.0f MJ/kg" % (i["LHV"] / 1e3), "Grid / speed", "50 Hz, 3000 rpm"]]
    story.append(tbl(rows, [3.9 * cm, 4.4 * cm, 3.9 * cm, 4.4 * cm]))
    story.append(P("The cooling-water temperature (32 &deg;C) represents a warm, humid eastern-India coastal site with a wet cooling tower; this raises condenser pressure relative to "
                   "temperate designs and is an honest penalty carried through all results."))

    story.append(Paragraph("3. Thermodynamic model", H1))
    story.append(Paragraph("3.1 Gas turbine", H2))
    story.append(P("Air and lean combustion gas are treated as ideal gases with temperature-dependent heat capacity c<sub>p</sub>(T) = k(a + bT), a = 0.9456 kJ/kgK, b = 2x10<super>-4</super> kJ/kgK<super>2</super>; "
                   "k = 1 for air and 1.03 for products (about 270 % excess air). The fit matches tabulated air within about 1.5 % (300-1800 K). Enthalpy is integrated analytically and inverted in closed form; "
                   "isentropic end states solve s<sub>0</sub>(T<sub>2s</sub>) - s<sub>0</sub>(T<sub>1</sub>) = R ln(p<sub>2</sub>/p<sub>1</sub>)."))
    story.append(Paragraph("w<sub>c</sub> = [h(T<sub>2s</sub>) - h(T<sub>1</sub>)] / eta<sub>c</sub>,&nbsp;&nbsp; w<sub>t</sub> = eta<sub>t</sub> [h(T<sub>3</sub>) - h(T<sub>4s</sub>)]", EQ))
    story.append(Paragraph("m<sub>f</sub> LHV eta<sub>comb</sub> = (m<sub>a</sub>+m<sub>f</sub>) h<sub>g</sub>(T<sub>3</sub>) - m<sub>a</sub> h<sub>a</sub>(T<sub>2</sub>)&nbsp;&nbsp; (h = 0 at 298.15 K)", EQ))
    story.append(P("Mass flow scales with 288.15/T<sub>amb</sub> (a volume-flow-limited compressor), which reproduces the familiar loss of gas-turbine output on hot days. Pressure losses: inlet %.0f %%, combustor %.0f %%, HRSG back-pressure %.1f kPa."
                   % (i["dp_in"] * 100, i["dp_comb"] * 100, i["dp_exh"] * 100)))
    story.append(Paragraph("3.2 HRSG and pinch analysis", H2))
    story.append(P("Starting at the hot end, the HP superheater and evaporator duty fixes the HP steam flow because the gas leaving the evaporator is set by the pinch, T<sub>gas</sub> = T<sub>sat,HP</sub> + dT<sub>pp</sub>:"))
    story.append(Paragraph("m<sub>hp</sub> = m<sub>g</sub> [h<sub>g</sub>(T<sub>in</sub>) - h<sub>g</sub>(T<sub>sat,HP</sub>+dT<sub>pp</sub>)] / (h<sub>sh</sub> - h<sub>eco,out</sub>)", EQ))
    story.append(P("The economiser then fixes the gas temperature T<sub>b</sub>, the LP evaporator (pinch again) fixes LP steam flow m<sub>lp</sub>, and the condensate preheater - which also feeds the integral deaerating LP drum - "
                   "determines the stack temperature by energy balance rather than by assumption. The result (%.0f &deg;C) is checked against a %.0f &deg;C minimum to limit low-temperature corrosion risk." % (C(h["T_stack"]), 80)))
    story.append(fig("figures/03_hrsg_qt_diagram.png", 11.5, "Figure 2. HRSG Q-T diagram. The two 10 K pinch points occur where the gas leaves each evaporator."))
    story.append(Paragraph("3.3 Steam turbine and condenser", H2))
    story.append(P("HP steam expands from %.1f bar / %.0f &deg;C to the LP admission pressure (%.2f bar), mixes adiabatically with saturated LP steam and expands through the LP turbine to the condenser. "
                   "Properties come from IAPWS-95 (CoolProp). The condenser is designed with a resistance network: tube-side Dittus-Boelter, shell-side Nusselt/Kern film condensation (iterated film temperature drop), "
                   "titanium wall and a fouling allowance:" % (s["P_ts"] / 1e5, C(s["T_ts"]), s["P_adm"] / 1e5)))
    story.append(Paragraph("1/U<sub>o</sub> = D<sub>o</sub>/(D<sub>i</sub> h<sub>i</sub>) + D<sub>o</sub> ln(D<sub>o</sub>/D<sub>i</sub>)/(2k<sub>w</sub>) + 1/h<sub>o</sub> + R<sub>f</sub>,&nbsp;&nbsp; A = Q / (U<sub>o</sub> LMTD)", EQ))
    story.append(fig("figures/02_ts_diagrams.png", 16.5, "Figure 3. T-s diagrams of the steam bottoming cycle (IAPWS-95) and gas-turbine Brayton cycle."))

    story.append(Paragraph("4. Results", H1))
    rows = [["Quantity", "Value", "Quantity", "Value"],
            ["GT electrical output", "%.1f MW" % (g["P_el"] / 1e3), "GT efficiency (LHV)", "%.1f %%" % (g["eta"] * 100)],
            ["GT exhaust temperature", "%.0f &deg;C" % C(g["T4"]), "Fuel flow", "%.2f kg/s" % g["m_fuel"]],
            ["HP steam", "%.1f kg/s, %.0f &deg;C" % (h["m_hp"], C(h["T_sh"])), "LP steam", "%.1f kg/s sat." % h["m_lp"]],
            ["HRSG heat recovered", "%.1f MW" % (h["Q_total"] / 1e3), "Stack temperature", "%.0f &deg;C" % C(h["T_stack"])],
            ["ST electrical output", "%.1f MW" % (s["P_el"] / 1e3), "Exhaust steam quality", "%.3f" % s["x_exh"]],
            ["Condenser duty", "%.1f MW" % (c["Q"] / 1e3), "Cooling water", "%.0f kg/s" % c["m_cw"]],
            ["Gross output", "%.1f MW" % (p["P_gross"] / 1e3), "Auxiliaries", "%.1f MW" % (p["P_aux"] / 1e3)],
            ["<b>Net output</b>", "<b>%.1f MW</b>" % (p["P_net"] / 1e3), "<b>Net efficiency</b>", "<b>%.1f %%</b>" % (p["eta_cc"] * 100)],
            ["Heat rate", "%.0f kJ/kWh" % p["heat_rate_kJ_kWh"], "CO<sub>2</sub> intensity", "%.0f g/kWh" % p["co2_g_kWh"]],
            ["Net output at 35 &deg;C", "%.1f MW" % R["site_35C"]["P_net_MW"], "Efficiency at 35 &deg;C", "%.1f %%" % (R["site_35C"]["eta_cc"] * 100)]]
    story.append(tbl(rows, [4.1 * cm, 4.2 * cm, 4.1 * cm, 4.2 * cm]))
    story.append(Spacer(1, 6))
    story.append(P("The gas turbine contributes %.0f %% of gross output. Steam-cycle efficiency on recovered heat is %.1f %%. Qualitatively (no exergy analysis was performed), the largest irreversibilities in such plants are the combustor and the HRSG gas-water temperature difference; "
                   "the dominant energy loss is condenser heat rejection (%.0f %% of fuel energy), followed by the stack (%.1f %%)."
                   % (p["gt_share"] * 100, s["eta_ST_cycle"] * 100, p["balance"]["condenser"] / p["balance"]["Q_fuel"] * 100, p["balance"]["stack"] / p["balance"]["Q_fuel"] * 100)))
    story.append(fig("figures/04_energy_balance.png", 12.5, "Figure 4. Distribution of fuel energy (first-law closed to machine precision)."))
    srows = [["HRSG section", "Duty [MW]", "LMTD [K]", "U [W/m2K]", "Area [m2]"]]
    for n, v in h["surfaces"].items():
        srows.append([n, "%.1f" % v["Q_MW"], "%.1f" % v["LMTD_K"], "%.0f" % v["U"], "%.0f" % v["A_m2"]])
    srows.append(["<b>Total</b>", "%.1f" % (h["Q_total"] / 1e3), "", "", "<b>%.0f</b>" % h["A_total_m2"]])
    story.append(tbl(srows, [5.2 * cm, 2.7 * cm, 2.7 * cm, 2.7 * cm, 3.0 * cm]))
    story.append(Paragraph("Table: estimated finned heat-transfer surface (U on extended-surface basis; order-of-magnitude values).", CAP))

    story.append(Paragraph("5. Mechanical design", H1))
    mp, dr, lp = m["main_steam_pipe"], m["hp_drum"], m["lp_stage"]
    story.append(Paragraph("5.1 Main-steam pipe (ASME B31.1)", H2))
    story.append(P("Velocity %.0f m/s at density %.1f kg/m<super>3</super> gives an inner diameter D<sub>i</sub> = sqrt(4 m / (rho pi v)) = %.0f mm. With %s, S = %.0f MPa, Y = %.1f, E = 1 and 0.5 mm corrosion allowance:"
                   % (mp["v"], mp["rho"], mp["Di"] * 1e3, mp["material"], mp["S_MPa"], mp["Y"])))
    story.append(Paragraph("t<sub>m</sub> = [P D<sub>i</sub> + 2A(SE + PY - P)] / [2(SE + PY - P)]&nbsp;&nbsp;&rarr;&nbsp;&nbsp; t<sub>m</sub> = %.1f mm (OD %.0f mm); hoop stress %.0f MPa < S" % (mp["t_min"] * 1e3, mp["Do"] * 1e3, mp["hoop_MPa"]), EQ))
    story.append(Paragraph("5.2 HP drum", H2))
    story.append(P("Design pressure %.1f bar (5 %% margin), D<sub>i</sub> = %.1f m, %s at S = %.0f MPa: t = P R / (SE - 0.6P) + CA = <b>%.0f mm</b>. Mass about %.1f t per metre of drum."
                   % (dr["P_design_bar"], dr["Di"], dr["material"], dr["S_MPa"], dr["t"] * 1e3, dr["mass_per_m_kg"] / 1e3)))
    story.append(Paragraph("5.3 LP last stage and blade stress", H2))
    story.append(P("Exhaust volume flow per flow of a double-flow LP turbine is %.0f m<super>3</super>/s (rho = %.3f kg/m<super>3</super>). With axial velocity %.0f m/s the annulus area is %.2f m<super>2</super>; "
                   "for a hub radius of %.2f m this gives a tip radius %.3f m, blade length <b>%.0f mm</b>, hub/tip ratio %.2f and tip speed <b>%.0f m/s</b> at 3000 rpm."
                   % (lp["Vdot_per_flow"], lp["rho_exh"], lp["c_ax"], lp["A_annulus"], lp["r_hub"], lp["r_tip"], lp["blade_length"] * 1e3, lp["hub_tip_ratio"], lp["u_tip"])))
    story.append(Paragraph("sigma<sub>root</sub> = k<sub>taper</sub> rho omega<super>2</super> (r<sub>t</sub><super>2</super> - r<sub>h</sub><super>2</super>) / 2,&nbsp;&nbsp; k<sub>taper</sub> = %.1f" % lp["taper"], EQ))
    mrows = [["Material", "Density [kg/m3]", "Root stress [MPa]", "Yield [MPa]", "Safety factor"]]
    for n, v in lp["materials"].items():
        mrows.append([n, "%.0f" % v["rho"], "%.0f" % v["sigma_MPa"], "%.0f" % v["sig_y_MPa"], "%.2f" % v["SF"]])
    story.append(tbl(mrows, [5.4 * cm, 2.9 * cm, 3.0 * cm, 2.5 * cm, 2.5 * cm]))
    story.append(Spacer(1, 4))
    story.append(P("Centrifugal stress alone is well below yield for both materials; the real limits are vibration (Campbell-diagram avoidance of 1x-8x per-rev excitation), "
                   "droplet erosion at x = %.2f and fatigue, which require blade-specific FE analysis beyond this conceptual study." % s["x_exh"]))
    story.append(Paragraph("5.4 Shafts, condenser and HRSG envelope", H2))
    gs, ss_ = m["gt_shaft"], m["st_shaft"]
    story.append(P("Torque-limited minimum shaft diameters (tau<sub>allow</sub> = 45 MPa, conservative for stress concentrations and transients): gas-turbine/generator shaft %.0f kN.m &rarr; d = <b>%.0f mm</b>; "
                   "steam-turbine shaft %.0f kN.m &rarr; d = <b>%.0f mm</b>." % (gs["torque_kNm"], gs["d_min"] * 1e3, ss_["torque_kNm"], ss_["d_min"] * 1e3)))
    story.append(P("The condenser needs %.0f m<super>2</super> (U = %.0f W/m<super>2</super>K, LMTD = %.1f K): %d titanium tubes of %.1f mm OD per pass, 2 passes, %.1f m long, water velocity %.1f m/s, tube-side pressure drop %.0f kPa and "
                   "%.1f MW of circulating-water pump power. The HRSG casing (%.0f m wide x %.1f m high at %.1f m/s mean gas velocity) feeds a %.0f m tall, %.1f m diameter stack (%.0f m/s)."
                   % (c["A"], c["U"], c["LMTD"], c["n_tubes_per_pass"], c["Do"] * 1e3, c["tube_length"], c["v"], c["dp_tube"] / 1e3, c["P_cwp"] / 1e3,
                      m["hrsg_geom"]["width"], m["hrsg_geom"]["height"], m["hrsg_geom"]["v_casing"], m["hrsg_geom"]["H_stack"], m["hrsg_geom"]["D_stack"], m["hrsg_geom"]["v_stack"])))
    story.append(fig("figures/06_3d_model.png", 16.5, "Figure 5. Parametric 3D layout (STL/GLB files in /cad). Lengths and diameters are generated from the results above."))

    story.append(Paragraph("6. Parametric study", H1))
    story.append(P("Figure 6 varies one parameter at a time. With turbine-inlet temperature fixed, raising the pressure ratio keeps increasing gas-turbine efficiency (33.4 %% at PR 10 to 41.8 %% at PR 30) "
                   "but lowers the exhaust temperature and the steam-cycle contribution, so combined-cycle efficiency flattens and peaks near PR 26-28 (56.1 %%) while net power falls steadily - which is why real "
                   "machines are specified around PR 18-24 as a compromise between efficiency, output per unit of airflow and compressor cost. Higher turbine-inlet temperature raises both efficiency and output. "
                   "Net output drops by about %.1f %% per kelvin of ambient temperature (385 MW at 15 &deg;C, 344 MW at 35 &deg;C); the near-constant efficiency in that sweep is a model limitation, because pressure ratio "
                   "and TIT are held fixed whereas real engines also lose some efficiency in hot air. Higher HP pressure gains efficiency but lowers exhaust-steam quality (a reheat stage would relieve this). "
                   "Tightening the evaporator pinch from 30 K to 5 K gains only about 1.1 points of efficiency but demands a rapidly growing heat-transfer area, which is why 8-12 K is a typical economic optimum." % (0.54)))
    story.append(fig("figures/05_sensitivity.png", 17, "Figure 6. Sensitivity of efficiency and net power to the main design variables."))

    story.append(Paragraph("7. Verification and limitations", H1))
    story.append(P("<b>Verification.</b> (i) The plant first-law balance (fuel + ambient air + pump work = shaft work + stack + condenser) closes to %.0e of fuel energy; (ii) section duties of the HRSG equal the gas-side enthalpy drop; "
                   "(iii) CoolProp reproduces steam-table T<sub>sat</sub>(10 bar) = 179.89 &deg;C and h<sub>fg</sub>(1 bar) = 2257.5 kJ/kg; (iv) combined-cycle efficiency is below the Carnot limit; "
                   "(v) results fall inside published F-class ranges (GT 36-42 %%, CC 52-62 %%, CO<sub>2</sub> 330-420 g/kWh); (vi) trends (hot day, cooling-water temperature, TIT, HP pressure) have the physically expected sign. "
                   "All checks are automated in <font face='Courier'>tests/test_plant.py</font>." % abs(p["closure"])))
    story.append(P("<b>Limitations.</b> Constant-composition ideal-gas model (no dissociation, humidity or explicit blade cooling); no off-design maps or part-load control; "
                   "condenser and HRSG heat-transfer coefficients are correlation/typical-value based; allowable stresses are representative and must be confirmed against ASME II-D; "
                   "no fatigue, creep-life, rotor-dynamic or transient thermal-stress analysis; economics are not included. This is a conceptual design, not a certified one."))
    story.append(Paragraph("8. Conclusions and future work", H1))
    story.append(P("A %.0f MW, %.1f %% efficient CCGT was derived from first principles with a closed energy balance and sized mechanically. Natural extensions: three-pressure reheat HRSG (+2-3 points efficiency), "
                   "part-load and off-design simulation, finite-element rotor/casing stress and modal analysis, exergy analysis, and LCOE optimisation." % (p["P_net"] / 1e3, p["eta_cc"] * 100)))
    story.append(Paragraph("References", H1))
    for r_ in ["Kehlhofer, R., Hannemann, F., Stirnimann, F., Rukes, B. (2009). Combined-Cycle Gas & Steam Turbine Power Plants, 3rd ed. PennWell.",
               "Saravanamuttoo, H.I.H., Rogers, G.F.C., Cohen, H., Straznicky, P.V. (2017). Gas Turbine Theory, 7th ed. Pearson.",
               "Bell, I.H., Wronski, J., Quoilin, S., Lemort, V. (2014). Pure and pseudo-pure fluid thermophysical property evaluation and the open-source library CoolProp. Ind. Eng. Chem. Res. 53(6), 2498-2508.",
               "Wagner, W., Pruss, A. (2002). The IAPWS formulation 1995 for the thermodynamic properties of ordinary water substance. J. Phys. Chem. Ref. Data 31, 387-535.",
               "ASME B31.1 Power Piping; ASME Boiler and Pressure Vessel Code, Section I and Section II-D.",
               "Incropera, F.P., DeWitt, D.P. et al. Fundamentals of Heat and Mass Transfer, Wiley.",
               "Heat Exchange Institute. Standards for Steam Surface Condensers.",
               "Kern, D.Q. (1950). Process Heat Transfer. McGraw-Hill."]:
        story.append(Paragraph("&bull; " + r_, ParagraphStyle("ref", parent=BODY, fontSize=8.6, leading=11, alignment=0, spaceAfter=2)))

    def foot(canvas, doc):
        canvas.saveState(); canvas.setFont("Helvetica", 7.5); canvas.setFillColor(colors.grey)
        canvas.drawString(2 * cm, 1.2 * cm, "CCGT power plant design study"); canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, "Page %d" % doc.page); canvas.restoreState()

    os.makedirs(f"{root}/docs", exist_ok=True)
    doc = SimpleDocTemplate(f"{root}/docs/CCGT_Design_Paper.pdf", pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                            title="Design and Thermo-Mechanical Analysis of a Combined-Cycle Power Plant")
    doc.build(story, onFirstPage=foot, onLaterPages=foot)
    return f"{root}/docs/CCGT_Design_Paper.pdf"


if __name__ == "__main__":
    print(build("."))
