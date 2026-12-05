"""Failure-mode evaluators. Each returns a margin (> 0 is safe), a verdict and the reasons.

Implemented:
  F1 heat removal       F2 thermal runaway (Stoessel)
  F3 macromixing        F4 mesomixing (feed time)
  F5 micromixing        F6 gas-liquid mass transfer (recipe.gas)
  F7 solids suspension (recipe.solids)
  F8 accumulation (semibatch)
  F9 heat-up time (recipe.heat_up)
F4 and F5 apply only to semibatch recipes whose fed reagent is shared by two or more
reactions and reacts faster than the vessel circulates (a reaction zone at the feed point).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Literal

import numpy as np

from ullage.context import Analysis, ScaleContext
from ullage.correlations.multiphase import just_suspended_speed, kla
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
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio_t = np.where(capacity > 0, Q_t / capacity, np.where(Q_t > 0, np.inf, 0.0))
    # Report the moment that needs the most cooling. With no cooling capacity (coolant at or
    # above T_process) every heat-releasing moment has an infinite ratio: report the peak release.
    i = int(np.argmax(Q_t)) if np.isinf(ratio_t).any() else int(np.argmax(ratio_t))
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
    if dT_drive > 0:
        need = (f"needs {ratio:.0%} of the jacket's maximum cooling ({capacity[i] / 1e3:.3g} kW with coolant at "
                f"{to_celsius(ctx.T_coolant_min):.0f} °C)")
    else:
        need = (f"but the coolant is at {to_celsius(ctx.T_coolant_min):.0f} °C, not below the process "
                "temperature, so the jacket removes heat only once the batch has warmed up")
    explanation = (
        f"Peak heat release {q_peak / 1e3:.3g} kW ({q_specific:.3g} W/kg) {need}. With the real jacket the "
        f"batch runs up to {overheat:.1f} K above {to_celsius(T_p):.0f} °C."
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
    if not math.isfinite(tau):
        # The dosed reagent never builds up (it reacts as fast as it is fed), so the simulation has
        # no lifetime to measure: use its reaction time with the initial charge instead.
        tau = ctx.analysis.feed_reaction_time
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
# F4 mesomixing (feed time vs circulation)
# --------------------------------------------------------------------------- #


def _mesomixing(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    t_feed = float(ctx.study.recipe.feed.dosing_time.nominal)
    t_c = ctx.t_circulation
    ratio = t_feed / (crit.mesomixing_factor * t_c)
    verdict: Verdict = "FAIL" if ratio < 1 else ("WARN" if ratio < 2 else "OK")
    explanation = (
        f"The feed is dosed over {t_feed:.3g} s, {t_feed / t_c:.0f} circulation times "
        f"(t_c {t_c:.3g} s at {ctx.agitation.N * 60:.0f} rpm). Below about {crit.mesomixing_factor:g} "
        "circulation times the feed plume is not dispersed before it reacts and the product "
        f"distribution depends on the feed rate (Verschuren 2001). The fed reagent reacts in "
        f"{ctx.analysis.feed_reaction_time:.2g} s."
    )
    if ratio < 1:
        explanation += " Dose more slowly, use more feed points, or feed where the turbulence is higher."
    return FailureResult(
        "F4", ctx.V, math.log10(ratio), verdict,
        {"t_feed_s": t_feed, "t_circulation_s": t_c, "feed_over_circulation": t_feed / t_c,
         "t_reaction_s": ctx.analysis.feed_reaction_time, "N_rpm": ctx.agitation.N * 60},
        explanation,
    )


# --------------------------------------------------------------------------- #
# F5 micromixing (E-model selectivity)
# --------------------------------------------------------------------------- #


def _micromixing(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    analysis = ctx.analysis
    S, S_lab, S_ideal = ctx.feed_zone, analysis.lab.feed_zone, analysis.ideal_selectivity
    E0 = ctx.feed_E_path[0][0]
    eps_feed = ctx.design.feed_point.eps_ratio * ctx.eps_mean if ctx.design.feed_point.path is None else None
    q = {"selectivity": math.nan if S is None else S, "selectivity_lab": math.nan if S_lab is None else S_lab,
         "selectivity_ideal": math.nan if S_ideal is None else S_ideal, "E_per_s": E0,
         "t_engulfment_s": 1.0 / E0, "eps_mean_W_per_kg": ctx.eps_mean, "t_circulation_s": ctx.t_circulation}
    if S is None or S_lab is None:
        return FailureResult("F5", ctx.V, math.inf, "OK", q,
                             "No main product to measure selectivity on; micromixing not assessed.")
    drop = S_lab - S
    verdict: Verdict = "FAIL" if drop > crit.selectivity_drop_fail else (
        "WARN" if drop > crit.selectivity_drop_warn else "OK")
    where = (f"local dissipation {eps_feed:.3g} W/kg" if eps_feed is not None
             else f"mean dissipation {ctx.eps_mean:.3g} W/kg, feed path as given")
    explanation = (
        f"Feed-zone selectivity {S:.1%} vs {S_lab:.1%} in the lab (perfect mixing: "
        f"{'n/a' if S_ideal is None else f'{S_ideal:.1%}'}). Engulfment rate {E0:.3g} 1/s at the feed point "
        f"({where}). Limits on the fall from the lab: warn {crit.selectivity_drop_warn:.0%}, "
        f"fail {crit.selectivity_drop_fail:.0%}."
    )
    if drop > crit.selectivity_drop_warn:
        explanation += (" Raise the dissipation the feed meets: feed closer to the impeller, stir faster, or split the "
                        "feed over more points. Constant P/V alone does not hold it, because the feed spends longer "
                        "in the bulk as the circulation time grows.")
    return FailureResult("F5", ctx.V, crit.selectivity_drop_fail - drop, verdict, q, explanation)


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


# --------------------------------------------------------------------------- #
# F6 gas-liquid mass transfer
# --------------------------------------------------------------------------- #


def gas_demand_peak(analysis: Analysis) -> float:
    """Peak consumption rate of the gas reactant, mol/m³/s, with the dissolved gas at saturation
    (isothermal, perfectly mixed run)."""
    gas = analysis.recipe.gas
    iso, model = analysis.iso, analysis.model
    g = model.index[gas.species]
    r = model.rates_many(iso.n / iso.V, iso.T)
    return float(np.max(np.maximum(-model.nu[:, g], 0.0) @ r))


def _gas_transfer(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    gas = ctx.study.recipe.gas
    lab = ctx.analysis.lab
    v_s = gas.superficial_velocity
    if gas.scaleup == "constant_vvm":  # same gas volume per liquid volume: v_s grows with the liquid height
        v_s *= ctx.geom.liquid_height(ctx.V) / lab.geom.liquid_height(lab.V)
    k_la = kla(ctx.agitation.P_per_V, v_s, gas.coalescing)
    capacity = k_la * gas.C_sat
    demand = gas_demand_peak(ctx.analysis)
    ratio = demand / capacity
    verdict: Verdict = "FAIL" if ratio >= crit.gas_ratio_fail else ("WARN" if ratio >= crit.gas_ratio_warn else "OK")
    explanation = (
        f"Peak {gas.species} uptake {demand:.3g} mol/m³/s (at saturation) is {ratio:.0%} of the most the vessel can "
        f"transfer, kLa·C_sat = {k_la:.3g} 1/s × {gas.C_sat:.3g} mol/m³ (van't Riet, P/V {ctx.agitation.P_per_V:.3g} "
        f"W/m³, gas velocity {v_s * 1e3:.3g} mm/s). For a reaction first order in the dissolved gas the rate falls "
        f"to about {1 / (1 + ratio):.0%} of the saturated rate (limits: warn {crit.gas_ratio_warn:.0%}, fail "
        f"{crit.gas_ratio_fail:.0%}). Ungassed P/V is used; sparging lowers the power, so kLa is optimistic."
    )
    return FailureResult(
        "F6", ctx.V, crit.gas_ratio_fail - ratio, verdict,
        {"gas_ratio": ratio, "kLa": k_la, "v_s": v_s, "gas_demand": demand}, explanation,
    )


# --------------------------------------------------------------------------- #
# F7 solids suspension
# --------------------------------------------------------------------------- #


def _solids_suspension(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    solids = ctx.study.recipe.solids
    p = ctx.study.recipe.properties
    S = ctx.design.impeller.S_js
    N_js = just_suspended_speed(S, p.mu / p.rho, solids.rho_s, p.rho, solids.loading, solids.d_p, ctx.geom.D)
    N = ctx.agitation.N
    if N_js <= 0:
        return FailureResult("F7", ctx.V, math.inf, "OK", {"suspension_ratio": math.inf, "N_js": 0.0},
                             "The particles are not denser than the liquid; they do not settle.")
    ratio = N / N_js
    verdict: Verdict = "FAIL" if ratio < 1 else ("WARN" if ratio < crit.suspension_ratio_warn else "OK")
    explanation = (
        f"Agitator at {N * 60:.0f} rpm against a just-suspended speed of {N_js * 60:.0f} rpm (Zwietering, S {S:.3g}, "
        f"{solids.d_p * 1e6:.0f} µm particles, {solids.loading:.3g} kg per 100 kg liquid): {ratio:.2f} × N_js. "
        "Below 1 particles rest on the base, so the solid–liquid contact and any dissolution differ from the lab."
    )
    return FailureResult(
        "F7", ctx.V, math.log10(ratio), verdict, {"suspension_ratio": ratio, "N_js": N_js}, explanation,
    )


# --------------------------------------------------------------------------- #
# F9 heat-up time
# --------------------------------------------------------------------------- #


def heat_up_time(ctx: ScaleContext) -> float:
    """Seconds to bring the initial charge from T_start to T_process with the jacket at T_medium
    (lumped batch, constant UA, no reaction heat): t = m cp / UA · ln((T_m - T_0)/(T_m - T_p))."""
    recipe = ctx.study.recipe
    hu = recipe.heat_up
    T0, Tm, Tp = hu.T_start, hu.T_medium, recipe.T_process
    if math.isclose(T0, Tp):
        return 0.0
    if (Tm - Tp) * (Tp - T0) <= 0:  # the medium is not beyond T_process on the far side from T_start
        return math.inf
    f = recipe.feed.volume_fraction if recipe.feed else 0.0
    V0 = ctx.V * (1.0 - f)
    p = recipe.properties
    return p.rho * V0 * p.cp / ctx.UA(V0) * math.log((Tm - T0) / (Tm - Tp))


def _fmt_time(t: float) -> str:
    if not math.isfinite(t):
        return "never"
    return f"{t / 60:.0f} min" if t < 2 * 3600 else f"{t / 3600:.1f} h"


def _heat_up(ctx: ScaleContext) -> FailureResult:
    crit = ctx.study.criteria
    hu = ctx.study.recipe.heat_up
    t = heat_up_time(ctx)
    t_lab = heat_up_time(ctx.analysis.lab)
    ratio = t / hu.max_time
    verdict: Verdict = "FAIL" if ratio > 1 else ("WARN" if ratio > crit.heat_up_warn else "OK")
    if math.isfinite(t):
        explanation = (
            f"The initial charge takes {_fmt_time(t)} to go from {to_celsius(hu.T_start):.0f} to "
            f"{to_celsius(ctx.study.recipe.T_process):.0f} °C with the jacket at {to_celsius(hu.T_medium):.0f} °C "
            f"(lab: {_fmt_time(t_lab)}; acceptable: {_fmt_time(hu.max_time)}). Area per volume falls as the vessel "
            "grows, so heating slows; reactions that start during heat-up run longer at lower temperature."
        )
    else:
        explanation = (
            f"With the jacket at {to_celsius(hu.T_medium):.0f} °C the charge never reaches "
            f"{to_celsius(ctx.study.recipe.T_process):.0f} °C."
        )
    margin = 1.0 - ratio if math.isfinite(ratio) else -math.inf
    return FailureResult("F9", ctx.V, margin, verdict, {"heat_up_s": t, "heat_up_lab_s": t_lab}, explanation)


MODES: list[FailureMode] = [
    FailureMode("F1", "Heat removal", "1 - heat/cooling ratio", lambda a: True, _heat_removal),
    FailureMode("F2", "Thermal runaway (Stoessel)", "K of MTSR below T_D24", lambda a: True, _stoessel),
    FailureMode("F3", "Macromixing", "log10(t_half / (8 x blend time))", lambda a: True, _macromixing),
    FailureMode(
        "F4", "Mesomixing (feed time)", "log10(t_feed / (factor x circulation time))",
        lambda a: a.mixing_sensitive, _mesomixing,
    ),
    FailureMode(
        "F5", "Micromixing selectivity", "fail limit - fall in selectivity from the lab",
        lambda a: a.mixing_sensitive, _micromixing,
    ),
    FailureMode(
        "F6", "Gas-liquid mass transfer", "fail limit - gas demand / (kLa C_sat)",
        lambda a: a.recipe.gas is not None, _gas_transfer,
    ),
    FailureMode(
        "F7", "Solids suspension", "log10(N / N_js)",
        lambda a: a.recipe.solids is not None, _solids_suspension,
    ),
    FailureMode(
        "F8", "Feed accumulation", "fail limit - X_ac,max",
        lambda a: a.recipe.mode == "semibatch", _accumulation,
    ),
    FailureMode(
        "F9", "Heat-up time", "1 - heat-up time / acceptable time",
        lambda a: a.recipe.heat_up is not None, _heat_up,
    ),
]


def evaluate(mode: FailureMode, ctx: ScaleContext) -> FailureResult:
    result = mode.evaluate(ctx)
    result.warnings = list(dict.fromkeys(ctx.warnings + result.warnings))
    return result
