"""Validation analysis for the T2 Laboratories case. Run from the repository root:

    .venv/Scripts/python cases/t2_mcmt/analyse.py

Uses two versions of the case:
  study.yaml            published kinetics, Fogler (2020) Example 13-6 / Willey et al. (2011)
  study_open_data.yaml  CCPS-assumed kinetics (the earlier open-data reconstruction)

Prints the comparisons recorded in cases/t2_mcmt/SOURCE.md:
  1. Would Ullage flag the process before scale-up (both versions, plus Monte Carlo)?
  2. Engine check: reproduce the published no-cooling simulation (runaway ~3.6 h).
  3. Passive heat loss vs. heat release in the 1 L lab reactor and the plant reactor.
  4. Normal operation with the plant jacket (UA from the published model).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

from ullage.engine import run_study
from ullage.kinetics import KineticModel, simulate
from ullage.schema import Study
from ullage.uncertainty import run_monte_carlo
from ullage.units import format_volume, to_celsius

HERE = Path(__file__).resolve().parent
T_FAIL = 600.0  # K, vessel failure temperature in the published model (Fogler 2020, Eq. E13-6.29)


def flag(study: Study, label: str, mc_samples: int = 100) -> None:
    scan = run_study(study)
    print(f"   [{label}]")
    for V in [study.lab.V_working, *study.plant.scales]:
        r = scan.at("F2", V)
        print(f"     {format_volume(V):>7}: F2 {r.verdict}, class {int(r.quantities['class'])}, "
              f"MTSR {to_celsius(r.quantities['MTSR_K']):.0f} °C vs T_D24 {to_celsius(r.quantities['T_D24_K']):.0f} °C")
    mc = run_monte_carlo(study, samples=mc_samples, seed=1)
    fmt = lambda v: "lab" if v == 0 else ("none" if math.isinf(v) else format_volume(v))  # noqa: E731
    for m in mc.mode_ids:
        lo, med, hi = mc.critical_quantiles(m)
        print(f"     Monte Carlo {m}: critical scale {fmt(med)} [{fmt(lo)} - {fmt(hi)}]")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pub = Study.from_yaml(HERE / "study.yaml")
    opn = Study.from_yaml(HERE / "study_open_data.yaml")

    print("1. Would Ullage flag it before scale-up?")
    flag(pub, "published kinetics")
    flag(opn, "open data, assumed kinetics")

    print("\n2. Engine check: the published no-cooling run (UA = 0 from 422 K, 4 m³)")
    recipe = pub.recipe.model_copy(update={"hold_time": 10 * 3600.0})
    sim = simulate(recipe, KineticModel(recipe), V_final=4.0, mode="cooling_limited", UA=lambda V: 1e-9,
                   T_jacket_min=373.15, T_abort=T_FAIL, stop_when_complete=False)
    m = sim.species.index("MCPD")
    print(f"   Ullage: runaway (T >= {T_FAIL:.0f} K) at t = {sim.t_end / 3600:.2f} h; "
          f"MCPD left {sim.n[m, -1] / sim.V[-1] / 1000:.2e} mol/L")
    print("   Published (Fogler 2020, Ex. 13-6): runaway at about 3.6 h; MCPD at the end 9.9e-07 mol/L")
    for T_mark in (455.4, 484.0):
        j = int(np.argmax(sim.T >= T_mark))
        print(f"   T passes {T_mark} K at {sim.t[j] / 3600:.2f} h")

    print("\n3. Can heat loss to ambient alone remove the reaction heat at 422 K? (h = 10 W/m²K, ambient 25 °C)")
    scan = run_study(pub)
    q_v = float(scan.analysis.iso.Q_rx[0])  # W per m³ of batch at the start, 422 K
    for V in (pub.lab.V_working, max(pub.plant.scales)):
        geom = scan.contexts[V].geom
        loss = 10.0 * geom.wetted_area(V) * (pub.recipe.T_process - (25 + 273.15))
        gen = q_v * V
        print(f"   {format_volume(V):>7}: heat release {gen:9.1f} W, passive loss {loss:9.1f} W "
              f"-> {'needs active cooling' if gen > loss else 'no cooling needed'}")
    print("   Observed [CSB p.26-27]: lab reactor needed no cooling; the plant ran away in Batches 1 and 5.")

    print("\n4. Normal operation with the published plant jacket (UA = 2.77e6 J/h/K, boiling water at 373 K)")
    r = scan.at("F1", 4.0)
    ctx = scan.contexts[4.0]
    print(f"   Ullage F1 at 4 m³: {r.verdict}; heat needs {r.quantities['heat_ratio']:.0%} of jacket capacity; "
          f"batch drifts {ctx.sim.dT_max:.1f} K above 422 K and settles where cooling matches heat release.")
    print(f"   Critical scale for heat removal: {format_volume(scan.critical['F1'].V)}")
    print("   Observed [CSB p.22]: the procedure let the batch self-heat to ~455 K before cooling was started.")


if __name__ == "__main__":
    main()
