"""Failure-mode evaluators. Each returns a margin (> 0 is safe), a verdict and the reasons.

v0.1 implements:
  F1 heat removal       F2 thermal runaway (Stoessel)
  F3 macromixing        F8 accumulation (semibatch)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Literal

import numpy as np

from ullage.context import Analysis, ScaleContext
from ullage.safety import stoessel_class
from ullage.units import to_celsius

Verdict = Literal["OK", "WARN", "FAIL"]


@dataclass
class FailureResult:
    mode: str
    V: float
    margin: float
    verdict: Verdict
    quantities: dict[str, float]
    explanation: str
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FailureMode:
    id: str
    title: str
    margin_meaning: str
    applies: Callable[[Analysis], bool]
    evaluate: Callable[[ScaleContext], FailureResult]


# --------------------------------------------------------------------------- #
# F1 heat removal
# --------------------------------------------------------------------------- #


def _heat_removal(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    iso = ctx.analysis.iso
    T_p = ctx.study.recipe.T_process
    dT_drive = T_p - ctx.T_coolant_min
    V_t = iso.V * ctx.V  # iso run is per m³ of final volume
    Q_t = iso.Q_rx * ctx.V
    capacity = np.array([ctx.UA(v) for v in V_t]) * dT_drive
    with np.errstate(divide="ignore"):
        ratio_t = np.where(capacity > 0, Q_t / capacity, np.inf)
    i = int(np.argmax(ratio_t))
    ratio = float(ratio_t[i])
    q_peak = float(Q_t[i])
    q_specific = q_peak / (iso.rho * V_t[i])
    sim = ctx.sim
    overheat = sim.dT_max
    recipe = ctx.study.recipe

    if ratio > crit.heat_ratio_fail or sim.boiled:
        verdict: Verdict = "FAIL"
    elif ratio > crit.heat_ratio_warn:
        verdict = "WARN"
    else:
        verdict = "OK"
    explanation = (
        f"Peak heat release {q_peak / 1e3:.3g} kW ({q_specific:.3g} W/kg) needs {ratio:.0%} of the "
        f"jacket's maximum cooling ({capacity[i] / 1e3:.3g} kW with coolant at "
        f"{to_celsius(ctx.T_coolant_min):.0f} °C). With the real jacket the batch runs up to "
        f"{overheat:.1f} K above {to_celsius(T_p):.0f} °C."
    )
    if sim.boiled:
        explanation += (
            f" The batch reaches its boiling point ({to_celsius(recipe.MTT):.0f} °C) and boils off up to "
            f"{sim.Q_evap_peak / 1e3:.3g} kW: the condenser must handle this vapour load, or the "
            "vessel pressurises."
        )
    elif recipe.system == "closed" and sim.T.max() > recipe.MTT:
        explanation += (
            f" Closed vessel: the batch passes MTT ({to_celsius(recipe.MTT):.0f} °C, the pressure limit)."
        )
    margin = crit.heat_ratio_fail - ratio
    if sim.boiled:
        margin = min(margin, -1e-6)  # boiling is a failure even if the ratio looks fine
    return FailureResult(
        "F1", ctx.V, margin, verdict,
        {"heat_ratio": ratio, "q_peak_W": q_peak, "q_peak_W_per_kg": q_specific,
         "cooling_capacity_W": float(capacity[i]), "U": ctx.U, "overheat_K": overheat,
         "boiled": float(sim.boiled), "Q_evap_peak_W": sim.Q_evap_peak},
        explanation,
    )


# --------------------------------------------------------------------------- #
# F2 thermal runaway (Stoessel criticality)
# --------------------------------------------------------------------------- #


def _stoessel(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    recipe = ctx.study.recipe
    sim = ctx.sim
    MTSR, MTT, T_D24 = sim.MTSR, recipe.MTT, ctx.analysis.T_D24
    cls = stoessel_class(MTSR, MTT, T_D24)
    td24_headroom = T_D24 - MTSR
    thin_margin = cls <= crit.stoessel_max_class and td24_headroom < crit.td24_margin_warn
    if cls <= crit.stoessel_max_class:
        verdict: Verdict = "WARN" if thin_margin else "OK"
    elif cls == 3:
        verdict = "WARN"
    else:
        verdict = "FAIL"
    # Margin: K of headroom before MTSR reaches T_D24, the boundary between the passing classes
    # (1-3) and the failing ones (4-5). Its sign must agree with the verdict, since the critical
    # scale is where the margin turns negative: class 3 (MTT < MTSR < T_D24) is a WARN, not a failure.
    margin = td24_headroom
    if verdict == "FAIL" and not margin < 0:
        margin = -1e-6  # fails without reaching T_D24 (class 2 with stoessel_max_class 1)
    elif verdict != "FAIL" and margin < 0:
        margin = 0.0  # past T_D24 but within the accepted class (stoessel_max_class 4 or 5)
    td24_text = "unknown (no decomposition data)" if math.isinf(T_D24) else f"{to_celsius(T_D24):.0f} °C"
    explanation = (
        f"Class {cls}: if cooling fails at the worst moment, the batch reaches MTSR "
        f"{to_celsius(MTSR):.0f} °C (MTT {to_celsius(MTT):.0f} °C, T_D24 {td24_text}). "
        f"Accumulation peaks at {sim.X_ac_max:.0%} of the {sim.key} charge; full adiabatic "
        f"rise would be {sim.dT_ad:.0f} K."
    )
    if cls == 3:
        explanation += " Relies on evaporative cooling at MTT: check reflux capacity."
    if thin_margin:
        explanation += (
            f" MTSR is only {td24_headroom:.1f} K below T_D24 (warn below "
            f"{crit.td24_margin_warn:g} K): decomposition could start after a cooling failure."
        )
    warnings = [] if not math.isinf(T_D24) else ["No decomposition data: T_D24 treated as infinite."]
    return FailureResult(
        "F2", ctx.V, margin, verdict,
        {"class": cls, "MTSR_K": MTSR, "MTT_K": MTT, "T_D24_K": T_D24, "td24_headroom_K": td24_headroom,
         "X_ac_max": sim.X_ac_max,
         "dT_ad_K": sim.dT_ad},
        explanation, warnings,
    )


# --------------------------------------------------------------------------- #
# F3 macromixing
# --------------------------------------------------------------------------- #


def _macromixing(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    tau = ctx.analysis.iso.tau_min
    t_half = math.log(2) * tau
    theta = ctx.agitation.blend_time
    ratio = t_half / (crit.macromixing_factor * theta)
    verdict: Verdict = "FAIL" if ratio < 1 else ("WARN" if ratio < 2 else "OK")
    explanation = (
        f"Fastest reaction half-life of {ctx.analysis.iso.key} is {t_half:.3g} s; blend time is "
        f"{theta:.3g} s at {ctx.agitation.N * 60:.0f} rpm, so the reaction is "
        f"{'slow enough' if ratio >= 1 else 'too fast'} for the vessel to stay uniform "
        f"(rule: half-life >= {crit.macromixing_factor:g} x blend time)."
    )
    if ctx.agitation.note:
        explanation += f" Note: {ctx.agitation.note}."
    return FailureResult(
        "F3", ctx.V, math.log10(ratio) if ratio > 0 else -math.inf, verdict,
        {"t_half_s": t_half, "blend_time_s": theta, "N_rpm": ctx.agitation.N * 60,
         "P_per_V": ctx.agitation.P_per_V, "Re": ctx.agitation.Re},
        explanation,
    )


# --------------------------------------------------------------------------- #
# F8 accumulation
# --------------------------------------------------------------------------- #


def _accumulation(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    X = ctx.sim.X_ac_max
    verdict: Verdict = "FAIL" if X >= crit.accumulation_fail else ("WARN" if X >= crit.accumulation_warn else "OK")
    explanation = (
        f"Up to {X:.0%} of the dosed {ctx.sim.key} is present unreacted "
        f"(limits: warn {crit.accumulation_warn:.0%}, fail {crit.accumulation_fail:.0%}). "
        "Unreacted feed is stored energy if cooling or stirring fails."
    )
    return FailureResult("F8", ctx.V, crit.accumulation_fail - X, verdict, {"X_ac_max": X}, explanation)


MODES: list[FailureMode] = [
    FailureMode("F1", "Heat removal", "1 - heat/cooling ratio", lambda a: True, _heat_removal),
    FailureMode("F2", "Thermal runaway (Stoessel)", "K of MTSR below T_D24", lambda a: True, _stoessel),
    FailureMode("F3", "Macromixing", "log10(t_half / (8 x blend time))", lambda a: True, _macromixing),
    FailureMode(
        "F8", "Feed accumulation", "fail limit - X_ac,max",
        lambda a: a.recipe.mode == "semibatch", _accumulation,
    ),
]


def evaluate(mode: FailureMode, ctx: ScaleContext) -> FailureResult:
    result = mode.evaluate(ctx)
    result.warnings = list(dict.fromkeys(ctx.warnings + result.warnings))
    return result
