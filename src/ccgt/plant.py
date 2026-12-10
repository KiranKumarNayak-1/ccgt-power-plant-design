"""
Combined-cycle plant model: gas turbine (Brayton) + 2-pressure HRSG + steam turbine + condenser.

Units: gas side kJ/kg, bar; water side CoolProp SI (Pa, K, J/kg) converted to kJ/kg inside helpers.
"""
from dataclasses import dataclass, asdict
import numpy as np
from CoolProp.CoolProp import PropsSI as PS

from . import gas
from .gas import H, T_from_H, T_isentropic, R_AIR, R_GAS, K_GAS

W = "Water"


# ----------------------------------------------------------------------------- inputs
@dataclass
class Inputs:
    # ambient
    T_amb: float = 288.15        # K   (ISO = 15 C)
    p_amb: float = 1.01325       # bar
    # gas turbine
    m_air_iso: float = 620.0     # kg/s at 288.15 K (volume-flow limited machine)
    PR: float = 18.0             # compressor pressure ratio
    TIT: float = 1573.15         # K   rotor-inlet temperature (1300 C)
    eta_c: float = 0.88          # compressor isentropic efficiency
    eta_t: float = 0.90          # turbine isentropic efficiency (cooling losses lumped)
    dp_in: float = 0.01          # inlet filter/silencer pressure loss (fraction)
    dp_comb: float = 0.04        # combustor pressure loss (fraction)
    dp_exh: float = 0.035        # HRSG gas-side back-pressure [bar]
    LHV: float = 50000.0         # kJ/kg natural gas (methane-rich)
    eta_comb: float = 0.995
    eta_mech: float = 0.995
    eta_gen: float = 0.985
    co2_per_kg_fuel: float = 2.75
    # HRSG (2 pressure levels, no reheat)
    P_hp: float = 90e5           # Pa  HP drum
    P_lp: float = 5e5            # Pa  LP drum (also integral deaerator)
    dT_pp: float = 10.0          # K   evaporator pinch
    dT_app: float = 5.0          # K   economiser approach (sub-cooling at drum inlet)
    dT_sh: float = 30.0          # K   gas-inlet minus steam-outlet temperature
    T_sh_max: float = 813.15     # K   (540 C) metallurgical limit
    dp_steam: float = 0.05       # steam-line pressure loss (fraction)
    # steam turbine
    eta_hp: float = 0.88
    eta_lp: float = 0.86         # includes leaving loss
    # condenser / cooling
    T_cw_in: float = 305.15      # K (32 C, wet-bulb-limited cooling-tower water)
    dT_cw: float = 9.0           # K  cooling-water rise
    TTD: float = 4.0             # K  terminal temperature difference
    eta_pump: float = 0.80
    aux_frac: float = 0.010      # other auxiliaries (fuel-gas comp., fans, HVAC, lube) of gross output


# ----------------------------------------------------------------------------- water helpers
def _hpT(P, T): return PS("H", "P", P, "T", T, W) / 1e3
def _hf(P): return PS("H", "P", P, "Q", 0, W) / 1e3
def _hg(P): return PS("H", "P", P, "Q", 1, W) / 1e3
def _Ts(P): return PS("T", "P", P, "Q", 0, W)
def _sPh(P, h): return PS("S", "P", P, "H", h * 1e3, W) / 1e3
def _hPs(P, s): return PS("H", "P", P, "S", s * 1e3, W) / 1e3
def _TPh(P, h): return PS("T", "P", P, "H", h * 1e3, W)


def _lmtd(d1, d2):
    if abs(d1 - d2) < 1e-6:
        return d1
    return (d1 - d2) / np.log(d1 / d2)


# ----------------------------------------------------------------------------- gas turbine
def gas_turbine(i: Inputs):
    Ta = i.T_amb
    m_a = i.m_air_iso * 288.15 / Ta                 # same volume flow -> mass flow ~ 1/T
    p1 = i.p_amb * (1 - i.dp_in)
    p2 = p1 * i.PR
    p3 = p2 * (1 - i.dp_comb)
    p4 = i.p_amb + i.dp_exh

    # compressor
    T2s = T_isentropic(Ta, i.PR, 1.0, R_AIR)
    w_c = (H(T2s) - H(Ta)) / i.eta_c
    T2 = T_from_H(H(Ta) + w_c)

    # combustor: m_f*LHV*eta = m_g*H_g(T3) - m_a*H_a(T2)   (reference 298.15 K)
    T3 = i.TIT
    dH3 = H(T3, K_GAS)
    dH2 = H(T2)
    far = (dH3 - dH2) / (i.LHV * i.eta_comb - dH3)
    m_f = far * m_a
    m_g = m_a + m_f
    Q_fuel = m_f * i.LHV

    # turbine
    T4s = T_isentropic(T3, p4 / p3, K_GAS, R_GAS)
    w_t = i.eta_t * (H(T3, K_GAS) - H(T4s, K_GAS))
    T4 = T_from_H(H(T3, K_GAS) - w_t, K_GAS)

    P_c = m_a * w_c
    P_t = m_g * w_t
    P_shaft = P_t - P_c
    P_el = P_shaft * i.eta_mech * i.eta_gen
    return dict(m_air=m_a, m_fuel=m_f, m_gas=m_g, far=far, T1=Ta, T2=T2, T2s=T2s, T3=T3, T4=T4, T4s=T4s,
                p1=p1, p2=p2, p3=p3, p4=p4, w_c=w_c, w_t=w_t, P_comp=P_c, P_turb=P_t,
                P_shaft=P_shaft, P_el=P_el, Q_fuel=Q_fuel, Q_fuel_eff=Q_fuel * i.eta_comb,
                eta=P_el / Q_fuel, bwr=P_c / P_t,
                lambda_air=(1 / far) / 17.2,          # stoichiometric A/F of methane ~ 17.2
                co2_kg_s=i.co2_per_kg_fuel * m_f)


# ----------------------------------------------------------------------------- HRSG + steam cycle
def steam_cycle(i: Inputs, m_g, T_in):
    k = K_GAS
    Ph, Pl = i.P_hp, i.P_lp

    # ---- condenser state & condensate pump
    T_c = i.T_cw_in + i.dT_cw + i.TTD
    Pc = PS("P", "T", T_c, "Q", 0, W)
    hf_c = _hf(Pc)
    v_c = 1 / PS("D", "P", Pc, "Q", 0, W)
    P_cep = 1.3 * Pl
    w_cep = v_c * (P_cep - Pc) / i.eta_pump / 1e3
    h_cep = hf_c + w_cep
    T_cep = _TPh(P_cep, h_cep)

    # ---- saturation / HP + LP states
    Ts_h, Ts_l = _Ts(Ph), _Ts(Pl)
    T_sh = min(T_in - i.dT_sh, i.T_sh_max)
    h_sh = _hpT(Ph, T_sh)
    h_gh = _hg(Ph)
    P_fw = 1.2 * Ph
    hfl, hgl = _hf(Pl), _hg(Pl)
    v_l = 1 / PS("D", "P", Pl, "Q", 0, W)
    w_hfp = v_l * (P_fw - Pl) / i.eta_pump / 1e3
    h_fw = hfl + w_hfp
    T_fw = _TPh(P_fw, h_fw)
    h_eco = _hpT(P_fw, Ts_h - i.dT_app)

    # ---- gas-side energy balances from hot end to stack
    T_a = Ts_h + i.dT_pp                                    # gas leaving HP evaporator (pinch)
    if T_a >= T_in:
        raise ValueError("Infeasible HRSG: HP pinch above gas inlet")
    Q_a = m_g * (H(T_in, k) - H(T_a, k))
    m_hp = Q_a / (h_sh - h_eco)
    Q_sh = m_hp * (h_sh - h_gh)
    T_x = T_from_H(H(T_in, k) - Q_sh / m_g, k)              # gas between SH and EV
    Q_ev = m_hp * (h_gh - h_eco)
    Q_eco = m_hp * (h_eco - h_fw)
    T_b = T_from_H(H(T_a, k) - Q_eco / m_g, k)              # gas leaving HP economiser
    T_cc = Ts_l + i.dT_pp                                   # gas leaving LP evaporator (pinch)
    if T_b <= T_cc:
        raise ValueError("Infeasible HRSG: no heat left for LP evaporator")
    Q_lpev = m_g * (H(T_b, k) - H(T_cc, k))
    m_lp = Q_lpev / (hgl - hfl)
    m_tot = m_hp + m_lp
    Q_cph = m_tot * (hfl - h_cep)
    T_s = T_from_H(H(T_cc, k) - Q_cph / m_g, k)             # stack temperature
    Q_hrsg = Q_sh + Q_ev + Q_eco + Q_lpev + Q_cph

    # ---- section LMTD and estimated finned surface (U on extended-surface basis, W/m2K)
    secs = {
        "HP superheater": (Q_sh, _lmtd(T_in - T_sh, T_x - Ts_h), 38.0),
        "HP evaporator": (Q_ev, _lmtd(T_x - Ts_h, T_a - Ts_h), 45.0),
        "HP economiser": (Q_eco, _lmtd(T_a - (Ts_h - i.dT_app), T_b - T_fw), 42.0),
        "LP evaporator": (Q_lpev, _lmtd(T_b - Ts_l, T_cc - Ts_l), 45.0),
        "Condensate preheater": (Q_cph, _lmtd(T_cc - Ts_l, T_s - T_cep), 38.0),
    }
    surf = {n: dict(Q_MW=q / 1e3, LMTD_K=l, U=u, A_m2=q * 1e3 / (u * l)) for n, (q, l, u) in secs.items()}

    # ---- steam turbine
    P_ts = (1 - i.dp_steam) * Ph
    T_ts = _TPh(P_ts, h_sh)
    s_ts = _sPh(P_ts, h_sh)
    P_adm = (1 - i.dp_steam) * Pl
    h_hp_s = _hPs(P_adm, s_ts)
    h_hp = h_sh - i.eta_hp * (h_sh - h_hp_s)
    h_mix = (m_hp * h_hp + m_lp * hgl) / m_tot
    s_mix = _sPh(P_adm, h_mix)
    h_lp_s = _hPs(Pc, s_mix)
    h_exh = h_mix - i.eta_lp * (h_mix - h_lp_s)
    x_exh = PS("Q", "P", Pc, "H", h_exh * 1e3, W)
    W_hp = m_hp * (h_sh - h_hp)
    W_lp = m_tot * (h_mix - h_exh)
    P_st_shaft = W_hp + W_lp
    P_st_el = P_st_shaft * i.eta_mech * i.eta_gen

    # ---- condenser thermal-hydraulic design
    cond = condenser(i, m_tot, h_exh, Pc, T_c, hf_c)

    st = dict(P_ts=P_ts, T_ts=T_ts, h_ts=h_sh, P_adm=P_adm, h_hp=h_hp, T_hp=_TPh(P_adm, h_hp) if h_hp > _hg(P_adm) else _Ts(P_adm),
              h_mix=h_mix, h_exh=h_exh, x_exh=x_exh, Pc=Pc, Tc=T_c, W_hp=W_hp, W_lp=W_lp,
              P_shaft=P_st_shaft, P_el=P_st_el, eta_ST_cycle=P_st_shaft / Q_hrsg,
              hf_c=hf_c, h_cep=h_cep, w_cep=w_cep, T_cep=T_cep, w_hfp=w_hfp, T_fw=T_fw, h_fw=h_fw,
              h_eco=h_eco, h_gh=h_gh, hfl=hfl, hgl=hgl, P_fw=P_fw, P_cep=P_cep, s_ts=s_ts)
    hr = dict(m_hp=m_hp, m_lp=m_lp, m_tot=m_tot, T_in=T_in, T_sh=T_sh, Ts_h=Ts_h, Ts_l=Ts_l,
              T_x=T_x, T_a=T_a, T_b=T_b, T_c=T_cc, T_stack=T_s,
              Q_sh=Q_sh, Q_ev=Q_ev, Q_eco=Q_eco, Q_lpev=Q_lpev, Q_cph=Q_cph, Q_total=Q_hrsg,
              W_cep=m_tot * w_cep, W_hfp=m_hp * w_hfp, surfaces=surf,
              A_total_m2=sum(s["A_m2"] for s in surf.values()),
              stack_ok=bool(T_s >= 353.15))
    return hr, st, cond


def condenser(i: Inputs, m_st, h_in, Pc, T_c, hf_c):
    """Shell-and-tube surface condenser: duty, LMTD, U from resistances, tube count/length, dp, pump power."""
    Q = m_st * (h_in - hf_c)                                   # kW
    T_out = i.T_cw_in + i.dT_cw
    Tm = 0.5 * (i.T_cw_in + T_out)
    rho = PS("D", "T", Tm, "P", 2e5, W)
    mu = PS("V", "T", Tm, "P", 2e5, W)
    kw = PS("L", "T", Tm, "P", 2e5, W)
    cpw = PS("C", "T", Tm, "P", 2e5, W) / 1e3
    Pr = cpw * 1e3 * mu / kw
    m_cw = Q / (cpw * i.dT_cw)
    lmtd = _lmtd(T_c - i.T_cw_in, T_c - T_out)
    # tube side (titanium 25.4 mm OD x 0.7 mm wall, 2 passes)
    Do, tw, v, passes = 0.0254, 0.0007, 2.0, 2
    Di = Do - 2 * tw
    Re = rho * v * Di / mu
    Nu = 0.023 * Re**0.8 * Pr**0.4
    h_i = Nu * kw / Di
    # shell side film condensation on tube bank (Kern), N_r rows, dT_film iterated
    rho_l = PS("D", "P", Pc, "Q", 0, W)
    mu_l = PS("V", "P", Pc, "Q", 0, W)
    k_l = PS("L", "P", Pc, "Q", 0, W)
    hfg = (PS("H", "P", Pc, "Q", 1, W) - PS("H", "P", Pc, "Q", 0, W))
    Nr = 18
    k_ti, Rf = 21.9, 9.0e-5
    dTf = 3.0
    for _ in range(30):
        h_o = 0.725 * (k_l**3 * rho_l**2 * 9.81 * hfg / (mu_l * Nr * Do * dTf)) ** 0.25
        U = 1.0 / (Do / (Di * h_i) + Do * np.log(Do / Di) / (2 * k_ti) + 1.0 / h_o + Rf)
        q_flux = U * lmtd
        dTf_new = q_flux / h_o
        if abs(dTf_new - dTf) < 1e-6:
            break
        dTf = 0.5 * (dTf + dTf_new)
    A = Q * 1e3 / (U * lmtd)
    n_pp = m_cw / (rho * v * np.pi * Di**2 / 4)
    L = A / (n_pp * passes * np.pi * Do)
    f = 0.3164 * Re**-0.25
    dp_tube = (f * L * passes / Di + 4.0 * passes) * rho * v**2 / 2     # Pa (friction + entry/exit/return)
    dp_sys = dp_tube + 1.5e5                                             # + piping, tower lift
    P_cwp = (m_cw / rho) * dp_sys / 0.82 / 1e3                           # kW
    return dict(Q=Q, m_cw=m_cw, V_cw=m_cw / rho, LMTD=lmtd, U=U, h_i=h_i, h_o=h_o, Re=Re, A=A,
                n_tubes_per_pass=int(np.ceil(n_pp)), n_tubes_total=int(np.ceil(n_pp)) * passes,
                tube_length=L, passes=passes, Do=Do, Di=Di, v=v, dp_tube=dp_tube, P_cwp=P_cwp,
                T_in=i.T_cw_in, T_out=T_out)


# ----------------------------------------------------------------------------- full plant
def simulate(i: Inputs = None):
    i = i or Inputs()
    gt = gas_turbine(i)
    hr, st, cd = steam_cycle(i, gt["m_gas"], gt["T4"])
    gross = gt["P_el"] + st["P_el"]
    P_pumps = (hr["W_cep"] + hr["W_hfp"]) / 0.95
    P_aux = P_pumps + cd["P_cwp"] + i.aux_frac * gross
    P_net = gross - P_aux
    eta_cc = P_net / gt["Q_fuel"]

    # first-law closure (reference 298.15 K)
    stack_loss = gt["m_gas"] * H(hr["T_stack"], K_GAS)
    lhs = gt["Q_fuel_eff"] + gt["m_air"] * H(i.T_amb) + hr["W_cep"] + hr["W_hfp"]
    rhs = gt["P_shaft"] + st["P_shaft"] + stack_loss + cd["Q"]
    closure = (lhs - rhs) / gt["Q_fuel"]

    comb_loss = gt["Q_fuel"] - gt["Q_fuel_eff"]
    el_loss = gt["P_shaft"] * (1 - i.eta_mech * i.eta_gen) + st["P_shaft"] * (1 - i.eta_mech * i.eta_gen)
    other = gt["Q_fuel"] - P_net - stack_loss - cd["Q"] - comb_loss - el_loss
    balance = dict(Q_fuel=gt["Q_fuel"], P_net=P_net, stack=stack_loss, condenser=cd["Q"],
                   combustion=comb_loss, gen_mech=el_loss, aux_other=other)
    plant = dict(P_gross=gross, P_net=P_net, P_aux=P_aux, eta_cc=eta_cc, eta_gt=gt["eta"],
                 gt_share=gt["P_el"] / gross, heat_rate_kJ_kWh=3600 / eta_cc,
                 co2_g_kWh=gt["co2_kg_s"] * 3600 / P_net * 1e3,   # kg/s * 3600 s/h / kW -> kg/kWh -> g/kWh
                 closure=closure, balance=balance)
    return dict(inputs=asdict(i), gt=gt, hrsg=hr, st=st, cond=cd, plant=plant)
