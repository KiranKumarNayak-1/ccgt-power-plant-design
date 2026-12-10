"""Parametric sweeps around the design point."""
import numpy as np
from dataclasses import replace
from .plant import Inputs, simulate


def _run(base, **kw):
    try:
        r = simulate(replace(base, **kw))
        return dict(P_net=r["plant"]["P_net"] / 1e3, eta_cc=r["plant"]["eta_cc"] * 100,
                    eta_gt=r["plant"]["eta_gt"] * 100, P_gt=r["gt"]["P_el"] / 1e3, P_st=r["st"]["P_el"] / 1e3,
                    T_stack=r["hrsg"]["T_stack"] - 273.15, x_exh=r["st"]["x_exh"], T4=r["gt"]["T4"] - 273.15)
    except Exception:
        return None


def sweep(base, name, values, scale=1.0, key=None):
    rows = []
    for v in values:
        out = _run(base, **{name: v})
        if out:
            out[key or name] = v * scale
            rows.append(out)
    return rows


def all_sweeps(base=None):
    base = base or Inputs()
    return {
        "PR": sweep(base, "PR", np.arange(10, 31, 2.0)),
        "TIT_C": sweep(base, "TIT", np.arange(1473.15, 1773.16, 25.0), 1.0, "TIT_C"),
        "T_amb_C": sweep(base, "T_amb", np.arange(273.15, 323.16, 5.0), 1.0, "T_amb_C"),
        "P_hp_bar": sweep(base, "P_hp", np.arange(40e5, 141e5, 10e5), 1e-5, "P_hp_bar"),
        "T_cw_in_C": sweep(base, "T_cw_in", np.arange(293.15, 316.0, 2.5), 1.0, "T_cw_in_C"),
        "dT_pp": sweep(base, "dT_pp", np.arange(5, 31, 2.5)),
    }
