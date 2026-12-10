# 385 MW Combined-Cycle Power Plant — Thermo-Mechanical Design Study

> Gas turbine + 2-pressure HRSG + steam turbine + surface condenser, designed from first principles in Python,
> with mechanical sizing, parametric studies, a generated 3D model and a full technical paper.

![schematic](figures/01_plant_schematic.png)

## Headline results (design point, ISO 15 °C)

| Item | Result |
|---|---|
| Gas turbine | 267.9 MW, 38.7 % (LHV), exhaust 615 °C |
| HRSG | 100 kg/s HP steam @ 90 bar / 540 °C + 17 kg/s LP @ 5 bar, stack 83 °C |
| Steam turbine | 124.5 MW, exhaust quality x = 0.88 |
| **Net plant** | **385.3 MW, 55.6 % (LHV), 6476 kJ/kWh, 356 g CO₂/kWh** |
| Hot day (35 °C) | 343.9 MW |
| Condenser | 12 900 m² Ti tubes, 7283 tubes/pass × 2 passes × 11.1 m |
| LP last stage | 495 mm blades, 422 m/s tip speed, SF 2.8 (12Cr steel) |
| Main-steam pipe | ID 342 mm, wall 15.8 mm (ASME B31.1, P91) |

## What is inside

| Folder | Content |
|---|---|
| `src/ccgt/` | `gas.py` (variable-cp gas model), `plant.py` (GT, HRSG pinch design, steam turbine, condenser), `mechanical.py` (pipe, drum, blade stress, shafts, HRSG/stack), `sensitivity.py`, `plots.py`, `model3d.py`, `report.py` |
| `tests/` | 24 verification tests (first law, second law, steam tables, literature ranges, trends) |
| `results/` | `design_point.json` and parametric sweep CSVs |
| `figures/` | schematic, T-s diagrams, HRSG Q-T pinch diagram, energy balance, sensitivities, 3D render |
| `cad/` | parametric 3D model: `ccgt_assembly.stl` (GitHub previews it), `.glb`, and per-component STLs |
| `docs/CCGT_Design_Paper.pdf` | the full paper (equations, tables, figures, references) |

## Run it

```bash
pip install -r requirements.txt
python run_all.py        # simulate -> mechanical design -> sweeps -> figures -> 3D model -> paper
python -m pytest -q tests
```

Change any design input in `src/ccgt/plant.py` (`Inputs` dataclass), e.g. `Inputs(PR=22, TIT=1623.15, P_hp=120e5)`,
and re-run: results, figures, 3D model dimensions and the paper all update.

## Method in brief

1. **Gas turbine** – Brayton cycle, temperature-dependent cp, real compressor/turbine efficiencies, pressure losses, fuel flow from combustor energy balance.
2. **HRSG** – hot-to-cold pinch analysis (10 K pinch at both evaporators); steam flows and stack temperature *result* from energy balances.
3. **Steam cycle** – IAPWS-95 properties via CoolProp, HP expansion, LP-steam admission, LP expansion, condenser.
4. **Condenser** – resistance network (Dittus-Boelter + Kern film condensation + Ti wall + fouling), LMTD, tube count/length, pressure drop, pump power.
5. **Mechanical** – ASME B31.1 pipe wall, drum wall, last-stage annulus and centrifugal blade stress, shaft torsion, HRSG casing/stack.
6. **Model** – 3D geometry generated from the results (LP casing from tip diameter, condenser from tube length, HRSG/stack from gas flow).

## Verification (how to trust the numbers)

- First-law closure of the whole plant: residual ~1e-16 of fuel energy.
- HRSG gas-side heat equals water-side heat; steam tables reproduced (Tsat(10 bar) = 179.89 °C, hfg(1 bar) = 2257.5 kJ/kg).
- Second-law bound (below Carnot) and trend checks (hot day, cooling-water temperature, TIT, HP pressure).
- Results inside published ranges for F-class CCGT (GT 36–42 %, CC 52–62 %, CO₂ 330–420 g/kWh).

## Limitations (be honest in interviews)

Conceptual design, not certified: ideal-gas model with constant composition, no blade-cooling model, no off-design/part-load,
typical-value heat-transfer coefficients for HRSG, representative (not code-verified) allowable stresses, no fatigue/creep/rotordynamics, no economics.

## Ideas to extend (good next commits)

3-pressure reheat HRSG · part-load & off-design maps · exergy analysis · LCOE optimisation · FE analysis of the LP blade (CalculiX) · CFD of the exhaust diffuser (OpenFOAM) · rotor-dynamics (Campbell diagram).

## License
MIT — replace `<YOUR NAME>` in `LICENSE`.
