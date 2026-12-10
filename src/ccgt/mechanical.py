"""
Mechanical design calculations driven by the thermodynamic results.

1. HP main-steam pipe sizing + wall thickness (ASME B31.1, eq. 7)
2. HP drum wall thickness (ASME BPVC Section I / thin-cylinder form)
3. LP last-stage blade geometry and centrifugal stress (double-flow LP, 3000 rpm)
4. Generator / turbine shaft torsion sizing
5. HRSG casing, gas velocity and stack sizing

Allowable stresses are representative values - confirm against ASME II-D before any real use.
"""
import numpy as np
from CoolProp.CoolProp import PropsSI as PS
from .gas import R_GAS

W = "Water"


def main_steam_pipe(P_Pa, T_K, m_dot, v_design=45.0, S=100e6, Y=0.5, E=1.0, CA=0.5e-3):
    rho = PS("D", "P", P_Pa, "T", T_K, W)
    Di = np.sqrt(4 * m_dot / (rho * np.pi * v_design))
    A = S * E + P_Pa * Y
    t = (P_Pa * Di + 2 * CA * (A - P_Pa)) / (2 * (A - P_Pa))         # B31.1 eq.(7) solved for t with D_i known
    Do = Di + 2 * t
    hoop = P_Pa * (Di + t) / (2 * t)
    return dict(rho=rho, v=v_design, Di=Di, t_min=t, Do=Do, hoop_MPa=hoop / 1e6, S_MPa=S / 1e6, Y=Y,
                material="SA-335 P91 (9Cr-1Mo-V)", margin=S / hoop)


def hp_drum(P_Pa, Di=1.8, S=118e6, E=1.0, CA=1.0e-3, p_factor=1.05):
    Pd = p_factor * P_Pa
    t = Pd * (Di / 2) / (S * E - 0.6 * Pd) + CA
    return dict(P_design_bar=Pd / 1e5, Di=Di, t=t, S_MPa=S / 1e6, material="SA-516 Gr.70", mass_per_m_kg=np.pi * ((Di / 2 + t) ** 2 - (Di / 2) ** 2) * 7850)


def lp_last_stage(m_lp_total, h_exh, Pc, flows=2, rpm=3000.0, c_ax=230.0, r_hub=0.85):
    omega = 2 * np.pi * rpm / 60
    rho_v = PS("D", "P", Pc, "H", h_exh * 1e3, W)
    Vdot_flow = m_lp_total / flows / rho_v
    A_ann = Vdot_flow / c_ax
    r_tip = np.sqrt(A_ann / np.pi + r_hub**2)
    L = r_tip - r_hub
    u_tip = omega * r_tip
    mats = {
        "12Cr steel (X12CrMoWVNbN)": dict(rho=7750.0, sig_y=700e6),
        "Ti-6Al-4V": dict(rho=4430.0, sig_y=880e6),
    }
    taper = 0.60                                        # centrifugal-stress reduction from airfoil taper
    out = {}
    for name, m in mats.items():
        sig = taper * m["rho"] * omega**2 * (r_tip**2 - r_hub**2) / 2
        out[name] = dict(sigma_MPa=sig / 1e6, sig_y_MPa=m["sig_y"] / 1e6, SF=m["sig_y"] / sig, rho=m["rho"])
    return dict(rho_exh=rho_v, Vdot_per_flow=Vdot_flow, A_annulus=A_ann, r_hub=r_hub, r_tip=r_tip, D_tip=2 * r_tip,
                blade_length=L, hub_tip_ratio=r_hub / r_tip, u_tip=u_tip, omega=omega, rpm=rpm, c_ax=c_ax,
                flows=flows, taper=taper, materials=out)


def shaft_torsion(P_kW, rpm=3000.0, tau_allow=45e6):
    omega = 2 * np.pi * rpm / 60
    T = P_kW * 1e3 / omega
    d = (16 * T / (np.pi * tau_allow)) ** (1 / 3)
    tau_actual_at_d = 16 * T / (np.pi * d**3)
    return dict(P_MW=P_kW / 1e3, torque_kNm=T / 1e3, d_min=d, tau_allow_MPa=tau_allow / 1e6, tau_check_MPa=tau_actual_at_d / 1e6)


def hrsg_stack(m_g, T_in, T_stack, p_bar, v_casing=4.5, width=13.0, v_stack=20.0, area_total=None):
    T_avg = 0.5 * (T_in + T_stack)
    rho = p_bar * 1e5 / (R_GAS * 1e3 * T_avg)
    V_avg = m_g / rho
    A_cross = V_avg / v_casing
    H = A_cross / width
    rho_s = p_bar * 1e5 / (R_GAS * 1e3 * T_stack)
    A_stack = m_g / rho_s / v_stack
    D_stack = np.sqrt(4 * A_stack / np.pi)
    return dict(T_avg=T_avg, rho_avg=rho, Vdot_avg=V_avg, v_casing=v_casing, A_cross=A_cross, width=width, height=H,
                D_stack=D_stack, v_stack=v_stack, H_stack=60.0)


def design(res):
    gt, hr, st, cd = res["gt"], res["hrsg"], res["st"], res["cond"]
    i = res["inputs"]
    return dict(
        main_steam_pipe=main_steam_pipe(st["P_ts"], st["T_ts"], hr["m_hp"]),
        hp_drum=hp_drum(i["P_hp"]),
        lp_stage=lp_last_stage(hr["m_tot"], st["h_exh"], st["Pc"]),
        gt_shaft=shaft_torsion(gt["P_shaft"]),
        st_shaft=shaft_torsion(st["P_shaft"]),
        hrsg_geom=hrsg_stack(gt["m_gas"], hr["T_in"], hr["T_stack"], i["p_amb"] + i["dp_exh"]),
    )
