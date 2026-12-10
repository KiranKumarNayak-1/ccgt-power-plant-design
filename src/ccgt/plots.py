"""Figures for README and paper."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from CoolProp.CoolProp import PropsSI as PS
from . import gas
from .gas import H, S0, K_GAS, R_AIR, R_GAS

plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 130})
W = "Water"


def schematic(res, path):
    g, h, s, c, p = res["gt"], res["hrsg"], res["st"], res["cond"], res["plant"]
    fig, ax = plt.subplots(figsize=(12, 6.2))
    ax.set_xlim(-6, 120); ax.set_ylim(0, 62); ax.axis("off")

    def box(x, y, w, hgt, txt, col):
        ax.add_patch(FancyBboxPatch((x, y), w, hgt, boxstyle="round,pad=0.4", fc=col, ec="k", lw=1.2))
        ax.text(x + w / 2, y + hgt / 2, txt, ha="center", va="center", fontsize=8.5, weight="bold")

    def arr(x1, y1, x2, y2, txt="", col="k", off=(0, 1.2)):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12, color=col, lw=1.4))
        if txt:
            ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], txt, fontsize=7, ha="center", color=col)

    box(3, 40, 14, 9, "Compressor\nPR %.0f" % res["inputs"]["PR"], "#cfe2f3")
    box(23, 40, 12, 9, "Combustor", "#f4cccc")
    box(41, 40, 14, 9, "Gas turbine", "#fce5cd")
    box(41, 26, 14, 7, "Generator\n(single shaft)", "#d9ead3")
    box(63, 22, 30, 28, "HRSG (2-pressure)\nHP SH - HP EV - HP ECO\nLP EV - Cond. preheater", "#ead1dc")
    box(100, 40, 4, 18, "", "#999999"); ax.text(102, 59.5, "Stack", ha="center", fontsize=8, weight="bold")
    box(63, 3, 14, 9, "Steam turbine\nHP + LP", "#d0e0e3")
    box(83, 3, 14, 9, "Condenser", "#c9daf8")
    box(103, 3, 14, 9, "Cooling tower", "#d9d2e9")
    arr(0, 44.5, 3, 44.5, "Air %.0f kg/s\n%.0f C" % (g["m_air"], g["T1"] - 273.15), off=(1, 4.5))
    arr(17, 44.5, 23, 44.5, "%.1f bar\n%.0f C" % (g["p2"], g["T2"] - 273.15), off=(0, 2))
    arr(29, 56, 29, 49.5, "Fuel %.1f kg/s" % g["m_fuel"], "#b45f06", off=(0, 1.5))
    arr(35, 44.5, 41, 44.5, "%.0f C" % (g["T3"] - 273.15), off=(0, 2))
    arr(55, 44.5, 63, 44.5, "Exhaust %.0f C" % (g["T4"] - 273.15), off=(0, 2))
    arr(93, 44.5, 100, 44.5, "%.0f C" % (h["T_stack"] - 273.15), off=(0, 2))
    arr(48, 40, 48, 33, "", "k")
    arr(70, 22, 70, 12, "HP %.0f kg/s  %.0f bar\n%.0f C   LP %.0f kg/s" % (h["m_hp"], res["inputs"]["P_hp"] / 1e5, h["T_sh"] - 273.15, h["m_lp"]),
        "#cc0000", off=(14, -1))
    arr(77, 7.5, 83, 7.5, "x = %.2f" % s["x_exh"], "#cc0000", off=(0, 1.5))
    arr(97, 7.5, 103, 7.5, "CW %.0f kg/s" % c["m_cw"], "#1155cc", off=(0, 1.5))
    ax.text(3, 14, "Gas turbine: %.0f MW  (eta %.1f %%)\nSteam turbine: %.0f MW\nNet plant: %.0f MW  (eta %.1f %% LHV)" %
            (g["P_el"] / 1e3, g["eta"] * 100, s["P_el"] / 1e3, p["P_net"] / 1e3, p["eta_cc"] * 100),
            fontsize=10, weight="bold", bbox=dict(fc="#fff2cc", ec="k"))
    ax.set_title("1x1x1 single-shaft combined-cycle power plant - design-point schematic", weight="bold")
    fig.savefig(path, bbox_inches="tight"); plt.close(fig)


def _iso(P, h1, h2, n=40):
    hs = np.linspace(h1, h2, n)
    T = np.array([PS("T", "P", P, "H", x * 1e3, W) for x in hs])
    S = np.array([PS("S", "P", P, "H", x * 1e3, W) / 1e3 for x in hs])
    return S, T - 273.15


def ts_diagrams(res, path):
    g, h, s, i = res["gt"], res["hrsg"], res["st"], res["inputs"]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    # --- steam
    ax = axs[0]
    Tt = np.append(np.linspace(280, 646.5, 200), 647.05)
    sf = [PS("S", "T", t, "Q", 0, W) / 1e3 for t in Tt]
    sg = [PS("S", "T", t, "Q", 1, W) / 1e3 for t in Tt]
    ax.plot(sf, Tt - 273.15, "k", lw=1); ax.plot(sg, Tt - 273.15, "k", lw=1)
    Ph, Pl, Pc = i["P_hp"], i["P_lp"], s["Pc"]
    hfc = s["hf_c"]
    # condensate -> LP sat liquid (CEP+CPH)
    S1, T1 = _iso(s["P_cep"], s["h_cep"], s["hfl"]); ax.plot(S1, T1, "b", lw=2, label="Condensate heating")
    # HP feed: pump -> eco -> evap -> SH
    S2, T2 = _iso(s["P_fw"], s["h_fw"], s["h_eco"]); ax.plot(S2, T2, "r", lw=2, label="HP economiser")
    S3, T3 = _iso(Ph, PS("H", "P", Ph, "Q", 0, W) / 1e3, s["h_gh"]); ax.plot(S3, T3, "r", lw=2)
    hsh = s["h_ts"]
    S4, T4 = _iso(Ph, s["h_gh"], hsh); ax.plot(S4, T4, "r", lw=2, label="HP evap + superheat")
    # LP evaporation
    S5, T5 = _iso(Pl, s["hfl"], s["hgl"]); ax.plot(S5, T5, "g", lw=2, label="LP evaporation")
    # expansion
    s_hpx = PS("S", "P", s["P_adm"], "H", s["h_hp"] * 1e3, W) / 1e3
    s_mix = PS("S", "P", s["P_adm"], "H", s["h_mix"] * 1e3, W) / 1e3
    s_ex = PS("S", "P", Pc, "H", s["h_exh"] * 1e3, W) / 1e3
    ax.plot([s["s_ts"], s_hpx], [s["T_ts"] - 273.15, s["T_hp"] - 273.15], "m", lw=2, label="HP expansion")
    ax.plot([s_hpx, s_mix], [s["T_hp"] - 273.15, PS("T", "P", s["P_adm"], "H", s["h_mix"] * 1e3, W) - 273.15], "c--", lw=1.5, label="LP steam admission")
    ax.plot([s_mix, s_ex], [PS("T", "P", s["P_adm"], "H", s["h_mix"] * 1e3, W) - 273.15, s["Tc"] - 273.15], "m", lw=2, label="LP expansion")
    sf_c = PS("S", "P", Pc, "Q", 0, W) / 1e3
    ax.plot([s_ex, sf_c], [s["Tc"] - 273.15] * 2, "b", lw=2, label="Condensation")
    ax.set_xlabel("Entropy s [kJ/kg K]"); ax.set_ylabel("Temperature [C]"); ax.set_title("Steam bottoming cycle (CoolProp / IAPWS-95)")
    ax.legend(fontsize=7, loc="upper left"); ax.set_xlim(0, 9.5); ax.set_ylim(0, 400+250)
    # --- Brayton
    ax = axs[1]
    def sT(T, p): return S0(T, 1.0) - R_AIR * np.log(p)
    def sTg(T, p): return S0(T, K_GAS) - R_GAS * np.log(p)
    Tr = np.linspace(g["T1"], g["T2"], 40)
    ax.plot([sT(g["T1"], g["p1"]), sT(g["T2"], g["p2"])], [g["T1"] - 273.15, g["T2"] - 273.15], "b", lw=2, label="Compression (real)")
    ax.plot([sT(g["T1"], g["p1"]), sT(g["T2s"], g["p2"])], [g["T1"] - 273.15, g["T2s"] - 273.15], "b:", label="Isentropic")
    Tq = np.linspace(g["T2"], g["T3"], 40)
    ax.plot([sT(t, g["p2"]) * (1 - x) + sTg(t, g["p3"]) * x for t, x in zip(Tq, np.linspace(0, 1, 40))], Tq - 273.15, "r", lw=2, label="Heat addition")
    s3 = sTg(g["T3"], g["p3"]); s4 = sTg(g["T4"], g["p4"]); s4s = sTg(g["T4s"], g["p4"])
    ax.plot([s3, s4], [g["T3"] - 273.15, g["T4"] - 273.15], "m", lw=2, label="Expansion (real)")
    ax.plot([s3, s4s], [g["T3"] - 273.15, g["T4s"] - 273.15], "m:", label="Isentropic")
    ax.set_xlabel("Relative entropy [kJ/kg K]"); ax.set_ylabel("Temperature [C]"); ax.set_title("Gas-turbine Brayton cycle (variable cp)")
    ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def qt_diagram(res, path):
    h, s, i = res["hrsg"], res["st"], res["inputs"]
    k = K_GAS
    Tc = lambda x: x - 273.15
    # cumulative duty from cold end [MW]
    q1 = h["Q_cph"] / 1e3; q2 = q1 + h["Q_lpev"] / 1e3; q3 = q2 + h["Q_eco"] / 1e3
    q4 = q3 + h["Q_ev"] / 1e3; q5 = q4 + h["Q_sh"] / 1e3
    gasQ = [0, q1, q2, q3, q4 - 0, q5]
    gasT = [h["T_stack"], h["T_c"], h["T_b"], h["T_a"], h["T_x"], h["T_in"]]
    wQ = [0, q1, q2, q3, q4, q5]
    wT = [s["T_cep"], h["Ts_l"], h["Ts_l"], h["Ts_h"] - i["dT_app"], h["Ts_h"], h["T_sh"]]
    # explicit points for water: HP economiser starts at feedwater temp
    wQ = [0, q1, q2, q3, q4, q5]
    wT = [s["T_cep"], h["Ts_l"], h["Ts_l"], h["Ts_h"] - i["dT_app"], h["Ts_h"], h["T_sh"]]
    # insert HP eco start at q2 with T_fw (LP evap ends, HP eco begins in same duty range)
    wQ = [0, q1, q2, q2, q3, q4, q5]
    wT = [s["T_cep"], h["Ts_l"], h["Ts_l"], s["T_fw"], h["Ts_h"] - i["dT_app"], h["Ts_h"], h["T_sh"]]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.plot(gasQ, [Tc(t) for t in gasT], "r-o", lw=2, label="Flue gas")
    ax.plot(wQ, [Tc(t) for t in wT], "b-o", lw=2, label="Water / steam (combined)")
    ax.annotate("LP pinch %.0f K\n(gas leaves LP evaporator)" % i["dT_pp"], (q1, Tc(h["Ts_l"]) + i["dT_pp"] / 2),
                xytext=(q1 + 15, Tc(h["Ts_l"]) - 70), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.annotate("HP pinch %.0f K\n(gas leaves HP evaporator)" % i["dT_pp"], (q3, Tc(h["Ts_h"]) + i["dT_pp"] / 2),
                xytext=(q3 + 15, Tc(h["Ts_h"]) - 110), arrowprops=dict(arrowstyle="->"), fontsize=8)
    for q, n in zip([q1 / 2, (q1 + q2) / 2, (q2 + q3) / 2, (q3 + q4) / 2, (q4 + q5) / 2], ["CPH", "LP EV", "HP ECO", "HP EV", "HP SH"]):
        ax.text(q, 15, n, ha="center", va="bottom", fontsize=7, rotation=90)
    ax.set_xlabel("Heat transferred [MW]"); ax.set_ylabel("Temperature [C]"); ax.set_title("HRSG Q-T diagram (pinch analysis)")
    ax.legend(); fig.tight_layout(); fig.savefig(path); plt.close(fig)


def energy_balance(res, path):
    b = res["plant"]["balance"]
    items = [("Net electricity", b["P_net"], "#2e7d32"), ("Condenser heat", b["condenser"], "#1565c0"),
             ("Stack loss", b["stack"], "#ef6c00"), ("Aux. + pumps + misc", b["aux_other"], "#6d4c41"),
             ("Generator / mech.", b["gen_mech"], "#8e24aa"), ("Combustion", b["combustion"], "#c62828")]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    left = 0
    for n, v, c in items:
        pct = v / b["Q_fuel"] * 100
        ax.barh(0, pct, left=left, color=c, label="%s  %.1f %%" % (n, pct)); left += pct
    ax.set_yticks([]); ax.set_xlim(0, 100); ax.set_xlabel("Share of fuel energy (LHV) [%]"); ax.legend(fontsize=7, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.3))
    ax.set_title("Plant energy balance (100 %% = %.0f MW fuel)" % (b["Q_fuel"] / 1e3))
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)


def sensitivity_plot(sw, path, base):
    fig, axs = plt.subplots(2, 3, figsize=(13, 7))
    def pl(ax, key, xl, rows, x_design):
        x = [r[key] for r in rows]
        ax.plot(x, [r["eta_cc"] for r in rows], "b-o", ms=3, label="CC efficiency [%]")
        ax.plot(x, [r["eta_gt"] for r in rows], "g--s", ms=3, label="GT efficiency [%]")
        ax.set_xlabel(xl); ax.set_ylabel("Efficiency [%]")
        a2 = ax.twinx(); a2.plot(x, [r["P_net"] for r in rows], "r-^", ms=3, label="Net power [MW]"); a2.set_ylabel("Net power [MW]", color="r"); a2.grid(False)
        ax.axvline(x_design, color="gray", ls=":")
        ax.legend(fontsize=7, loc="lower left")
    pl(axs[0, 0], "PR", "Compressor pressure ratio [-]", sw["PR"], base.PR)
    for r in sw["TIT_C"]: r["TIT_C"] -= 273.15
    pl(axs[0, 1], "TIT_C", "Turbine inlet temperature [C]", sw["TIT_C"], base.TIT - 273.15)
    for r in sw["T_amb_C"]: r["T_amb_C"] -= 273.15
    pl(axs[0, 2], "T_amb_C", "Ambient temperature [C]", sw["T_amb_C"], base.T_amb - 273.15)
    pl(axs[1, 0], "P_hp_bar", "HP drum pressure [bar]", sw["P_hp_bar"], base.P_hp / 1e5)
    for r in sw["T_cw_in_C"]: r["T_cw_in_C"] -= 273.15
    pl(axs[1, 1], "T_cw_in_C", "Cooling-water inlet [C]", sw["T_cw_in_C"], base.T_cw_in - 273.15)
    pl(axs[1, 2], "dT_pp", "Evaporator pinch [K]", sw["dT_pp"], base.dT_pp)
    fig.suptitle("Parametric sensitivity around the design point (dotted = design)", weight="bold")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
