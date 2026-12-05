"""Validation analysis for the acetic anhydride case (industrial cross-check). Run from the repository root:

    .venv/Scripts/python cases/hovione_ac2o/analyse.py

Compares Ullage with the 2500 L scale-up prediction in Pereira (2021) [P21], made at Hovione with
DynoChem from kinetics fitted to reaction calorimetry. Prints the comparisons in SOURCE.md:
  1. The screen (study.yaml).
  2. Scenario A [P21 Fig. 2.3]: 30 min feed, jacket 25 °C.
  3. Scenario B [P21 Fig. 2.4]: 2 h 13 min feed, jacket 23 °C.
  4. Sensitivity of scenario A to the assumed inputs.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from ullage.engine import run_study
from ullage.kinetics import KineticModel, simulate
from ullage.schema import Study
from ullage.units import format_volume, to_celsius

HERE = Path(__file__).resolve().parent
V_PLANT = 2.5  # m³ [P21 p.18]
UA_PLANT = 2918.8  # W/K at 2500 L [P21 p.19]

# [P21 pp.20-21], read from the text (the figures are not digitised)
PUBLISHED_A = {"T_peak_C": 27.6, "X_ac_max": 0.20, "t_X_ac_max_min": 26.0, "t_complete_min": 46.0}
PUBLISHED_B = {"X_ac_max": 0.05}


_CONTEXTS: dict[int, object] = {}


def _plant_context(study: Study):
    if id(study) not in _CONTEXTS:
        _CONTEXTS[id(study)] = run_study(study).contexts[V_PLANT]
    return _CONTEXTS[id(study)]


def run(study: Study, *, t_dose: float | None = None, T_jacket: float | None = None, T_process: float | None = None,
        UA=None, cp: float | None = None, T_feed: float | None = None, water_fixed: float | None = None):
    recipe = study.recipe
    upd = {}
    if t_dose is not None:
        upd["feed"] = recipe.feed.model_copy(update={"dosing_time": recipe.feed.dosing_time.model_copy(
            update={"nominal": t_dose})})
    if T_process is not None:
        upd["T_process"] = T_process
        upd["feed"] = (upd.get("feed") or recipe.feed).model_copy(update={"T_feed": T_process})
    if T_feed is not None:
        upd["feed"] = (upd.get("feed") or recipe.feed).model_copy(update={"T_feed": T_feed})
    if water_fixed is not None:  # pseudo-first order in Ac2O at a fixed water concentration (mol/m³)
        rx = recipe.reactions[0]
        k1 = rx.k_ref.model_copy(update={"nominal": rx.k_ref.nominal * water_fixed})
        upd["reactions"] = [rx.model_copy(update={"orders": {"Ac2O": 1.0}, "k_ref": k1})]
    if cp is not None:
        upd["properties"] = recipe.properties.model_copy(update={"cp": cp})
    recipe = recipe.model_copy(update=upd)
    ua = UA or _plant_context(study).UA
    T_j = T_jacket if T_jacket is not None else study.plant.vessel.jacket.T_coolant_min
    return simulate(recipe, KineticModel(recipe), V_final=V_PLANT, mode="cooling_limited", UA=ua,
                    T_jacket_min=T_j, T_jacket_max=T_j, T_boil=recipe.MTT)


def describe(sim) -> dict[str, float]:
    i_T = int(np.argmax(sim.T))
    i_X = int(np.argmax(sim.X_ac))
    return {
        "T_peak_C": to_celsius(float(sim.T[i_T])), "t_T_peak_min": float(sim.t[i_T]) / 60,
        "X_ac_max": sim.X_ac_max, "t_X_ac_max_min": float(sim.t[i_X]) / 60,
        "t_complete_min": (sim.t_complete or float("nan")) / 60,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    study = Study.from_yaml(HERE / "study.yaml")

    print("1. Screen (study.yaml)")
    scan = run_study(study)
    for m in scan.modes:
        c = scan.critical[m.id]
        print(f"   {m.id}: critical scale {c.status}{'' if c.V is None else ' ' + format_volume(c.V)}; "
              f"at 2.5 m³ {scan.at(m.id, V_PLANT).verdict}")
    ctx = scan.contexts[V_PLANT]
    print(f"   UA at 2500 L in Ullage's geometry: {ctx.UA(V_PLANT):.0f} W/K (published {UA_PLANT} W/K); "
          f"at the start of the feed ({V_PLANT * (1 - study.recipe.feed.volume_fraction) * 1000:.0f} L): "
          f"{ctx.UA(V_PLANT * (1 - study.recipe.feed.volume_fraction)):.0f} W/K "
          f"(published law 0.495 V + 1681: {0.495 * 2365 + 1681:.0f} W/K)")

    print("\n2. Scenario A: 30 min feed, jacket 25 °C [P21 Fig. 2.3]")
    a = describe(run(study))
    print(f"   peak temperature   Ullage {a['T_peak_C']:.1f} °C at {a['t_T_peak_min']:.0f} min;  "
          f"published {PUBLISHED_A['T_peak_C']} °C at the end of the feed (30 min)")
    print(f"   peak accumulation  Ullage {a['X_ac_max']:.1%} at {a['t_X_ac_max_min']:.0f} min;  "
          f"published {PUBLISHED_A['X_ac_max']:.0%} at about {PUBLISHED_A['t_X_ac_max_min']:.0f} min")
    print(f"   99 % conversion    Ullage {a['t_complete_min']:.0f} min;  "
          f"published 100 % yield at about {PUBLISHED_A['t_complete_min']:.0f} min")

    print("\n3. Scenario B: 2 h 13 min feed, jacket 23 °C [P21 Fig. 2.4]")
    for T0 in (25.0, 23.0):
        b = describe(run(study, t_dose=133 * 60.0, T_jacket=23 + 273.15, T_process=T0 + 273.15))
        print(f"   batch starting at {T0:.0f} °C: peak accumulation {b['X_ac_max']:.1%} "
              f"(published: at most {PUBLISHED_B['X_ac_max']:.0%}); peak temperature {b['T_peak_C']:.1f} °C")

    print("\n4. Scenario A: sensitivity to the assumed inputs")
    cases = {
        "as in study.yaml": {},
        "cp 4180 J/kg/K (water)": {"cp": 4180.0},
        "cp 3800 J/kg/K": {"cp": 3800.0},
        "UA from the published law 0.495 V + 1681": {"UA": lambda V: 0.495 * V * 1000 + 1681},
        "feed at 20 °C": {"T_feed": 293.15},
        "water fixed at 54 M (k_ap = 54 M x k) [P21 p.14]": {"water_fixed": 54000.0},
    }
    for label, kw in cases.items():
        d = describe(run(study, **kw))
        print(f"   {label:50s} peak {d['T_peak_C']:.2f} °C, accumulation {d['X_ac_max']:.1%}, "
              f"99 % at {d['t_complete_min']:.0f} min")


if __name__ == "__main__":
    main()
