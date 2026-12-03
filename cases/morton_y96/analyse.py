"""Validation analysis for the Morton Yellow 96 case. Run from the repository root:

    .venv/Scripts/python cases/morton_y96/analyse.py

The kinetics are CALIBRATED, not published (see SOURCE.md). Prints the comparisons recorded
in cases/morton_y96/SOURCE.md:
  1. Calibration checks against CSB observations that were NOT used in the fit.
  2. Would Ullage flag the process (Stoessel class), and how robust is that to the assumptions?
  3. Cooling margin at each historical scale: heat ratio at 90 °C and the highest temperature
     the jacket can hold, pilot -> 1000-gal kettle -> 2000-gal kettle (actual kettles).
  4. The CSB's "10 % less heat-transfer area per gallon": geometric similarity vs. actual kettles.
  5. Batch 32: cooling started at 100 °C in K-7.
  6. Monte Carlo over the calibrated and assumed inputs.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from ullage.context import Analysis, ScaleContext
from ullage.engine import run_study
from ullage.kinetics import R_GAS, KineticModel, simulate
from ullage.safety import td24
from ullage.schema import Decomposition, Study
from ullage.uncertainty import run_monte_carlo
from ullage.units import format_volume, to_celsius

HERE = Path(__file__).resolve().parent
GAL = 3.785411784e-3  # m³ per US gallon
PILOTS = {"Ringwood pilot, smallest": 80 * GAL, "Ringwood pilot, largest": 425 * GAL}  # similar family
KETTLES = {"1000-gal kettle (batches 1-24)": "1000-gal kettle",  # actual vessels in study.yaml
           "2000-gal kettle K-7 (batches 25-32)": "K-7 (2000 gal)"}


def scale_contexts(study: Study, analysis: Analysis) -> dict[str, ScaleContext]:
    """The historical scales in order: pilots as geometrically similar vessels (dimensions not
    reported), kettles as the actual vessels listed in study.yaml."""
    vessels = {v.name: v for v in study.plant.vessels}
    out = {label: ScaleContext(analysis, V) for label, V in PILOTS.items()}
    out.update({label: ScaleContext(analysis, 0.0, vessels[name]) for label, name in KETTLES.items()})
    return out


def heat_release(study: Study, T: float) -> float:
    """Initial heat release (W/m³) at temperature T with fresh reactants (the batch maximum)."""
    rx = study.recipe.reactions[0]
    C = study.recipe.initial
    k = rx.k_ref.nominal * math.exp(-rx.Ea.nominal / R_GAS * (1 / T - 1 / rx.T_ref))
    return -rx.dH.nominal * k * C["oNCB"] * C["EHA"]


def cooling_from(study: Study, ctx: ScaleContext, T0_C: float):
    """Batch with fresh reactants at T0 in vessel ``ctx``, jacket at full cooling, run until 195 °C
    (decomposition onset)."""
    r = study.recipe.model_copy(update={"T_process": T0_C + 273.15, "hold_time": 3 * 3600.0})
    T_c = ctx.design.jacket.T_coolant_min
    return simulate(r, KineticModel(r), V_final=ctx.V, mode="cooling_limited", UA=ctx.UA,
                    T_jacket_min=T_c, T_jacket_max=T_c, T_abort=195 + 273.15, stop_when_complete=False)


def no_return(study: Study, ctx: ScaleContext) -> float:
    """Highest starting temperature (°C) from which full cooling stops the batch below 195 °C."""
    runs = lambda T0: cooling_from(study, ctx, T0).end_reason == "runaway"  # noqa: E731
    lo, hi = 60.0, 160.0
    assert not runs(lo) and runs(hi)
    while hi - lo > 0.1:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if runs(mid) else (mid, hi)
    return lo


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    study = Study.from_yaml(HERE / "study.yaml")
    rec = study.recipe
    rx = rec.reactions[0]
    cp, rho = rec.properties.cp, rec.properties.rho
    analysis = Analysis(study)

    print("1. Calibration checks (observations not used in the fit)")
    dT_ad = analysis.iso.dT_ad
    print(f"   Adiabatic rise: {dT_ad:.1f} K -> from 40 °C reaches {40 + dT_ad:.0f} °C "
          f"(Chilworth RC1 [TR p.54]: 213 °C; this one is an input, shown as a consistency check)")
    for Ea in (rx.Ea.params["low"], rx.Ea.nominal, rx.Ea.params["high"]):
        rate = lambda T: dT_ad * rx.k_ref.nominal * math.exp(-Ea / R_GAS * (1 / T - 1 / rx.T_ref)) \
            * rec.initial["EHA"]  # noqa: E731  initial adiabatic dT/dt, K/s
        tmr90 = R_GAS * 363.15**2 / (Ea * rate(363.15)) / 60
        print(f"   Ea {Ea / 1e3:.0f} kJ/mol: TMR_ad from 90 °C = {tmr90:.0f} min "
              f"(Dewar [TR p.57]: 'clearly less than an hour'); heat release at 38 °C = "
              f"{cp * rate(311.15):.2f} W/kg (Carius onset 38 °C [CSB p.29]; detection limit not reported)")

    print("\n2. Stoessel class (would Ullage flag it?)")
    scan = run_study(study)
    for V in [study.lab.V_working, *study.plant.scales]:
        r = scan.at("F2", V)
        print(f"   {format_volume(V):>8}: F2 {r.verdict}, class {int(r.quantities['class'])}, MTSR "
              f"{to_celsius(r.quantities['MTSR_K']):.0f} °C, MTT {to_celsius(rec.MTT):.0f} °C, "
              f"T_D24 {to_celsius(r.quantities['T_D24_K']):.0f} °C")
    print("   T_D24 against the assumed decomposition activation energy (onset 195 °C taken as 10 W/kg):")
    for Ed in (50e3, 100e3, 150e3, 200e3):
        d = Decomposition(q_ref="10 W/kg", T_ref="195 °C", Ea=Ed)
        print(f"     Ea {Ed / 1e3:.0f} kJ/mol: T_D24 = {to_celsius(td24(d, cp)):.0f} °C "
              f"({'below' if td24(d, cp) < rec.MTT else 'above'} MTT -> class "
              f"{5 if td24(d, cp) < rec.MTT else 4})")
    print("   Even starting at 40 °C (the batch-sheet mix temperature), MTSR = "
          f"{40 + dT_ad:.0f} °C > T_D24 and MTT: class 5 at any scale.")

    print("\n3. Cooling margin at the historical scales (jacket at full cooling, water at 20 °C)")
    print("   Pilots: geometrically similar vessels (dimensions not reported). Kettles: actual vessels.")
    contexts = scale_contexts(study, analysis)
    print(f"   {'scale':38} {'batch':>8} {'UA/V [W/m³K]':>13} {'ratio @90 °C':>13} {'T_max [°C]':>11}")
    for label, ctx in contexts.items():
        T_c = ctx.design.jacket.T_coolant_min
        ua_v = ctx.UA(ctx.V) / ctx.V
        ratio = heat_release(study, 363.15) / (ua_v * (363.15 - T_c))
        # highest batch temperature at which the jacket still removes the initial heat release
        T_max = brentq(lambda T: heat_release(study, T) - ua_v * (T - T_c), 330.0, 450.0)
        print(f"   {label:38} {format_volume(ctx.V):>8} {ua_v:13.1f} {ratio:13.0%} {to_celsius(T_max):11.1f}")
    print("   Observed [CSB p.36, p.44-45]: pilot batches controlled; 20 % of 1000-gal batches and 50 % of")
    print("   2000-gal batches had temperature excursions; batch sheet hold points 90 °C and 108-110 °C.")

    print("\n4. Heat-transfer area per gallon, 1000-gal kettle (800 gal) -> K-7 (872 gal)")
    per_gal = lambda c: c.geom.wetted_area(c.V) / c.V  # noqa: E731
    family = [ScaleContext(analysis, V * GAL) for V in (800, 872)]
    print(f"   geometrically similar vessels: {1 - per_gal(family[1]) / per_gal(family[0]):.1%} less")
    k1, k7 = (contexts[label] for label in KETTLES)
    print(f"   actual kettles, 1000-gal kettle 60 in (ASSUMED), K-7 78 in [CSB p.14]: "
          f"{1 - per_gal(k7) / per_gal(k1):.1%} less area, {1 - (k7.UA(k7.V) / k7.V) / (k1.UA(k1.V) / k1.V):.1%} "
          f"less UA (slower agitator in the wider kettle)")
    alt = ScaleContext(analysis, 0.0, k1.vessel.model_copy(update={"T": 66 * 0.0254}))
    print(f"   with a 66 in 1000-gal kettle instead: {1 - per_gal(k7) / per_gal(alt):.1%} less area")
    print("   CSB [p.7, p.45]: about 10 % less heat-transfer area per gallon")

    print("\n5. Full cooling switched on at temperature T0 with fresh reactants (batch 32: T0 = 100 °C [CSB p.21])")
    for label, ctx in contexts.items():
        print(f"   {label} ({format_volume(ctx.V)}):")
        for T0 in (90.0, 100.0, 110.0):
            sim = cooling_from(study, ctx, T0)
            if sim.end_reason == "runaway":
                j = int(np.argmax(sim.T >= 180 + 273.15))
                print(f"     from {T0:.0f} °C: RUNAWAY, 180 °C after {sim.t[j] / 60:.1f} min, "
                      f"195 °C after {sim.t_end / 60:.1f} min")
            else:
                print(f"     from {T0:.0f} °C: recovered, peak {to_celsius(sim.T.max()):.0f} °C")
        print(f"     highest T0 that full cooling still recovers: {no_return(study, ctx):.1f} °C")
    print(f"   For comparison, geometrically similar vessels at 800 / 872 gal: "
          f"{no_return(study, family[0]):.1f} / {no_return(study, family[1]):.1f} °C; "
          f"66 in 1000-gal kettle: {no_return(study, alt):.1f} °C")
    print("   Observed [CSB p.21-24]: K-7 at 100 °C and 'rising rapidly' at 20:05 when the jacket was switched")
    print("   from steam to cooling water; rupture disks at 180-190 °C; explosion at 20:18 (13 min later).")

    print("\n6. Monte Carlo (k_ref, Ea and the model factors)")
    mc = run_monte_carlo(study, samples=study.uncertainty.samples, seed=study.uncertainty.seed)
    for label, V in PILOTS.items():
        print(f"   {label:38} P(F1 FAIL at 90 °C) = {mc.p_fail_at('F1', V):.0%}")
    for label, name in KETTLES.items():
        print(f"   {label:38} P(F1 FAIL at 90 °C) = {mc.p_fail_vessel('F1', name):.0%}")
    fmt = lambda v: "lab" if v == 0 else ("none" if math.isinf(v) else format_volume(v))  # noqa: E731
    lo, med, hi = mc.critical_quantiles("F1")
    print(f"   F1 critical scale (similar family): median {fmt(med)} [5-95 %: {fmt(lo)} - {fmt(hi)}]")
    target, sens = mc.sensitivity("F1")
    print(f"   Drivers of F1 ({target}): " + ", ".join(f"{s.label} S1={s.s1:.2f}" for s in sens[:3]))
    print("   Observed [CSB p.4-5, p.36]: excursions in 0 of 6 pilot batches, 5 of 25 (20 %) in the")
    print("   1000-gal kettles and 3 of 6 (50 %) in the 2000-gal kettles.")

if __name__ == "__main__":
    main()
