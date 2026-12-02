"""Validation analysis for the T2 Laboratories case. Run from the repository root:

    .venv/Scripts/python cases/t2_mcmt/analyse.py

Prints the three comparisons recorded in cases/t2_mcmt/SOURCE.md:
  1. Would Ullage flag the process (deterministic + Monte Carlo)?
  2. Time to maximum rate after cooling failure vs. the observed ~10 min.
  3. Passive heat loss vs. heat release in the 1 L lab reactor and the plant reactor.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from ullage.engine import run_study
from ullage.kinetics import R_GAS
from ullage.schema import Study
from ullage.uncertainty import run_monte_carlo
from ullage.units import format_volume, to_celsius

HERE = Path(__file__).resolve().parent


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    study = Study.from_yaml(HERE / "study.yaml")
    scan = run_study(study)
    rx = study.recipe.reactions[0]
    cp, rho = study.recipe.properties.cp, study.recipe.properties.rho
    dH_mass = -rx.dH.nominal * study.recipe.initial["Na"] / rho  # J/kg of mixture

    print("1. Would Ullage flag it?")
    for V in [study.lab.V_working, *study.plant.scales]:
        r = scan.at("F2", V)
        print(f"   {format_volume(V):>7}: F2 {r.verdict}, class {int(r.quantities['class'])}, "
              f"MTSR {to_celsius(r.quantities['MTSR_K']):.0f} °C vs T_D24 {to_celsius(r.quantities['T_D24_K']):.0f} °C")
    mc = run_monte_carlo(study, samples=100, seed=1)
    for m in mc.mode_ids:
        lo, med, hi = mc.critical_quantiles(m)
        fmt = lambda v: "lab" if v == 0 else ("none" if math.isinf(v) else format_volume(v))  # noqa: E731
        print(f"   Monte Carlo {m}: critical scale {fmt(med)} [{fmt(lo)} - {fmt(hi)}], "
              f"P(fail at {format_volume(max(study.plant.scales))}) = {mc.p_fail_at(m, max(study.plant.scales)):.0%}")

    print("\n2. Time to maximum rate if cooling fails at 360 °F (182.2 °C), zero-order (Stoessel Eq. 2.55)")
    T0 = 182.2 + 273.15
    for Ea_kcal in (25.0, 27.5, 30.0):
        Ea = Ea_kcal * 4184
        k = rx.k_ref.nominal * math.exp(-Ea / R_GAS * (1 / T0 - 1 / rx.T_ref))
        q0 = dH_mass * k  # W/kg at zero conversion (conservative)
        tmr = cp * R_GAS * T0**2 / (q0 * Ea)
        print(f"   Ea {Ea_kcal:4.1f} kcal/mol: q0 = {q0:5.1f} W/kg, TMR_ad = {tmr / 60:4.1f} min")
    print("   Observed [CSB p.9]: cooling problem reported 1:23 pm, reactor burst 1:33 pm (~10 min).")

    print("\n3. Can heat loss to ambient alone remove the reaction heat at 150 °C?  (h = 10 W/m²K, ambient 25 °C)")
    q_init = dH_mass * rx.k_ref.nominal  # W/kg at the start of the batch at 150 °C
    for V in (study.lab.V_working, max(study.plant.scales)):
        geom = scan.contexts[V].geom
        loss = 10.0 * geom.wetted_area(V) * (study.recipe.T_process - (25 + 273.15))
        gen = q_init * rho * V
        print(f"   {format_volume(V):>7}: heat release {gen:9.1f} W, passive loss {loss:9.1f} W "
              f"-> {'needs active cooling' if gen > loss else 'no cooling needed'}")
    print("   Observed [CSB p.26-27]: the 1-litre lab reactor needed occasional heating, not cooling;")
    print("   the plant reactor needed cooling (runaway in Batch 1 and Batch 5).")


if __name__ == "__main__":
    main()
