"""Run the complete study: simulation -> mechanical design -> sweeps -> figures -> 3D model -> paper."""
import sys, json, csv, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from ccgt import Inputs, simulate
from ccgt.mechanical import design
from ccgt import sensitivity, plots


def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating,)): return float(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o


if __name__ == "__main__":
    base = Inputs()
    res = simulate(base)
    res["mech"] = design(res)
    # site case (hot Odisha afternoon): 35 C
    site = simulate(Inputs(T_amb=308.15))
    res["site_35C"] = dict(P_net_MW=site["plant"]["P_net"] / 1e3, eta_cc=site["plant"]["eta_cc"])
    os.makedirs("results", exist_ok=True); os.makedirs("figures", exist_ok=True)
    json.dump(clean(res), open("results/design_point.json", "w"), indent=2)
    sw = sensitivity.all_sweeps(base)
    for name, rows in sw.items():
        with open(f"results/sweep_{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(clean(rows))
    plots.schematic(res, "figures/01_plant_schematic.png")
    plots.ts_diagrams(res, "figures/02_ts_diagrams.png")
    plots.qt_diagram(res, "figures/03_hrsg_qt_diagram.png")
    plots.energy_balance(res, "figures/04_energy_balance.png")
    plots.sensitivity_plot(sw, "figures/05_sensitivity.png", base)
    p = res["plant"]
    print("Net %.1f MW | eta_cc %.2f %% | GT %.1f MW | ST %.1f MW | stack %.0f C | closure %.2e | site35C %.1f MW"
          % (p["P_net"] / 1e3, p["eta_cc"] * 100, res["gt"]["P_el"] / 1e3, res["st"]["P_el"] / 1e3,
             res["hrsg"]["T_stack"] - 273.15, p["closure"], res["site_35C"]["P_net_MW"]))
    try:
        from ccgt import model3d
        model3d.build(res, "cad", "figures/06_3d_model.png")
    except ImportError:
        pass
    from ccgt import report
    print("Paper:", report.build("."))
