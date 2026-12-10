"""Verification suite: conservation laws, second-law bounds, literature ranges, physical trends."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
import pytest
from dataclasses import replace
from CoolProp.CoolProp import PropsSI
from ccgt import Inputs, simulate
from ccgt import gas
from ccgt.mechanical import design

R = simulate()


# ---------- conservation laws
def test_first_law_closure_plant():
    assert abs(R["plant"]["closure"]) < 1e-9

def test_energy_balance_sums_to_fuel():
    b = R["plant"]["balance"]
    parts = b["P_net"] + b["stack"] + b["condenser"] + b["combustion"] + b["gen_mech"] + b["aux_other"]
    assert parts == pytest.approx(b["Q_fuel"], rel=1e-9)

def test_hrsg_section_duties_sum():
    h = R["hrsg"]
    assert h["Q_sh"] + h["Q_ev"] + h["Q_eco"] + h["Q_lpev"] + h["Q_cph"] == pytest.approx(h["Q_total"])

def test_hrsg_gas_side_matches_water_side():
    g, h = R["gt"], R["hrsg"]
    Q_gas = g["m_gas"] * (gas.H(h["T_in"], gas.K_GAS) - gas.H(h["T_stack"], gas.K_GAS))
    assert Q_gas == pytest.approx(h["Q_total"], rel=1e-9)

def test_mass_balance_steam():
    h = R["hrsg"]
    assert h["m_hp"] + h["m_lp"] == pytest.approx(h["m_tot"])


# ---------- thermodynamic consistency
def test_second_law_carnot_bound():
    eta_carnot = 1 - R["inputs"]["T_amb"] / R["gt"]["T3"]
    assert R["plant"]["eta_cc"] < eta_carnot

def test_isentropic_relation_inverse():
    T2s = gas.T_isentropic(288.15, 18.0, 1.0, gas.R_AIR)
    back = gas.T_isentropic(T2s, 1 / 18.0, 1.0, gas.R_AIR)
    assert back == pytest.approx(288.15, rel=1e-9)

def test_enthalpy_inverse():
    for T in (300, 700, 1500):
        assert gas.T_from_H(gas.H(T, 1.03), 1.03) == pytest.approx(T, rel=1e-12)

def test_air_cp_vs_tables():
    # textbook air cp [kJ/kgK]: 300K 1.005, 1000K 1.141, 1500K 1.210 (within 6 % incl. high-T fit)
    for T, ref in ((300, 1.005), (1000, 1.141), (1500, 1.210)):
        assert gas.cp(T) == pytest.approx(ref, rel=0.06)

def test_steam_properties_vs_steam_tables():
    # NIST/IAPWS: Tsat(10 bar)=179.89 C, hfg(1 bar)=2257.5 kJ/kg
    assert PropsSI("T", "P", 10e5, "Q", 0, "Water") - 273.15 == pytest.approx(179.89, abs=0.05)
    hfg = (PropsSI("H", "P", 1e5, "Q", 1, "Water") - PropsSI("H", "P", 1e5, "Q", 0, "Water")) / 1e3
    assert hfg == pytest.approx(2257.5, abs=1.0)

def test_turbines_irreversible():
    s, i = R["st"], R["inputs"]
    assert 0.0 < s["x_exh"] <= 1.0
    assert R["gt"]["T4"] > R["gt"]["T4s"] and R["gt"]["T2"] > R["gt"]["T2s"]


# ---------- constraints & design rules
def test_pinch_and_stack():
    h, i = R["hrsg"], R["inputs"]
    assert h["T_a"] - h["Ts_h"] == pytest.approx(i["dT_pp"])
    assert h["T_c"] - h["Ts_l"] == pytest.approx(i["dT_pp"])
    assert h["T_stack"] >= 353.15 and h["stack_ok"]

def test_exhaust_wetness_limit():
    assert R["st"]["x_exh"] >= 0.85

def test_steam_temperature_limit():
    assert R["hrsg"]["T_sh"] <= 813.15 + 1e-6


# ---------- literature ranges (F-class, 2-pressure non-reheat CCGT, ISO-ish)
def test_gt_efficiency_range():
    assert 0.36 <= R["gt"]["eta"] <= 0.42

def test_cc_efficiency_range():
    assert 0.52 <= R["plant"]["eta_cc"] <= 0.62

def test_steam_share_range():
    assert 0.28 <= 1 - R["plant"]["gt_share"] <= 0.36

def test_stack_loss_reasonable():
    b = R["plant"]["balance"]
    assert 0.03 <= b["stack"] / b["Q_fuel"] <= 0.12

def test_co2_intensity_gas_ccgt():
    assert 330 <= R["plant"]["co2_g_kWh"] <= 420        # published gas CCGT: ~350-400 g/kWh


# ---------- trends
def test_hot_day_derates_output():
    hot = simulate(replace(Inputs(), T_amb=308.15))
    assert hot["plant"]["P_net"] < R["plant"]["P_net"]

def test_higher_tit_more_efficient():
    hi = simulate(replace(Inputs(), TIT=1673.15))
    assert hi["plant"]["eta_cc"] > R["plant"]["eta_cc"]

def test_hotter_cooling_water_lowers_efficiency():
    w = simulate(replace(Inputs(), T_cw_in=311.15))
    assert w["plant"]["eta_cc"] < R["plant"]["eta_cc"]

def test_higher_hp_pressure_more_steam_work():
    p = simulate(replace(Inputs(), P_hp=120e5))
    assert p["st"]["P_el"] > R["st"]["P_el"]


# ---------- mechanical
def test_mechanical_checks():
    r = dict(R); m = design(r)
    assert m["lp_stage"]["u_tip"] < 650                    # m/s steel last-stage limit
    assert m["lp_stage"]["materials"]["12Cr steel (X12CrMoWVNbN)"]["SF"] > 1.8
    assert m["main_steam_pipe"]["hoop_MPa"] <= m["main_steam_pipe"]["S_MPa"]
    assert m["hp_drum"]["t"] > 0.03
