"""Reaction kinetics and the stirred-tank reactor model (batch or semibatch).

The reactor is assumed perfectly mixed here; mixing limitations are screened
separately by comparing timescales (failure modes F3-F5).

Balances (n: moles, V: liquid volume, T: temperature):
    dn/dt = V·νᵀ·r + F_feed
    dV/dt = Q_feed
    ρ·V·cp·dT/dt = Q_rx + ρ·cp·Q_feed·(T_feed - T) - Q_cool

Two operating models:
  * ``isothermal``: perfect temperature control (T = T_process). Scale-independent.
  * ``cooling_limited``: an ideal controller that would hold T_process, but whose
    jacket temperature cannot go below the coldest available coolant. When the
    jacket saturates, the batch heats up.

Open vessels: the batch cannot rise above the boiling point ``T_boil``. As it
reaches it, surplus heat goes into evaporation (reflux), reported as ``Q_evap``.
Closed vessels have no cap: the temperature (and pressure) keeps rising.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Callable, Literal

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from ullage.schema import Recipe

R_GAS = 8.314462618  # J/mol/K
STALL_RATE_PER_HOUR = 1e-3  # below 0.1 % conversion per hour, the reaction is treated as stopped
MIN_STEPS_PER_PHASE = 50  # solver takes at least this many steps per phase (it adapts below that)
ABORT_RAMP_K = 1.0  # K above T_abort over which the equations are switched off (numerical only)
BOIL_RAMP_K = 0.05  # K below T_boil over which surplus heat shifts from heating to boiling (numerical only)
# Evaporation below this fraction of the peak heat flow is solver round-off, not boiling: a batch
# held at T_boil by its jacket (a process run at reflux) otherwise shows ~1e-10 W of "boiling".
BOIL_MIN_FRACTION = 1e-6


class KineticModel:
    def __init__(self, recipe: Recipe):
        self.species = recipe.species
        self.index = {s: i for i, s in enumerate(self.species)}
        nr, ns = len(recipe.reactions), len(self.species)
        self.nu = np.zeros((nr, ns))
        self.order = np.zeros((nr, ns))
        for j, rx in enumerate(recipe.reactions):
            for s, v in rx.stoich.items():
                self.nu[j, self.index[s]] = v
            for s, o in rx.rate_orders().items():
                self.order[j, self.index[s]] = o
        self.k_ref = np.array([rx.k_ref.nominal for rx in recipe.reactions])
        self.Ea = np.array([rx.Ea.nominal for rx in recipe.reactions])
        self.T_ref = np.array([rx.T_ref for rx in recipe.reactions])
        self.dH = np.array([rx.dH.nominal for rx in recipe.reactions])

    def rate_constants(self, T: float) -> np.ndarray:
        return self.k_ref * np.exp(-self.Ea / R_GAS * (1.0 / T - 1.0 / self.T_ref))

    def rates(self, C: np.ndarray, T: float) -> np.ndarray:
        """Reaction rates (mol/m³/s) for concentrations C (mol/m³)."""
        C_pos = np.maximum(C, 0.0)
        return self.rate_constants(T) * np.prod(C_pos**self.order, axis=1)

    def rates_many(self, C: np.ndarray, T: np.ndarray) -> np.ndarray:
        """Rates for many states at once: C shape (species, n), T shape (n,) -> (reactions, n)."""
        C_pos = np.maximum(C, 0.0)
        k = self.k_ref[:, None] * np.exp(-self.Ea[:, None] / R_GAS * (1.0 / T[None, :] - 1.0 / self.T_ref[:, None]))
        return k * np.prod(C_pos[None, :, :] ** self.order[:, :, None], axis=1)


def key_species(recipe: Recipe, model: KineticModel) -> str:
    """The reactant whose unreacted amount defines accumulation.

    Semibatch: the dosed reactant of the first (main) reaction.
    Batch: the limiting reactant of the main reaction.
    """
    main = recipe.reactions[0]
    reactants = [s for s, v in main.stoich.items() if v < 0]
    if recipe.feed is not None:
        dosed = [s for s in reactants if recipe.feed.concentrations.get(s, 0.0) > 0.0]
        if dosed:
            return dosed[0]
    charged = [s for s in reactants if recipe.initial.get(s, 0.0) > 0.0]
    if not charged:
        raise ValueError("The main reaction has no reactant in the initial charge or the feed")
    return min(charged, key=lambda s: recipe.initial[s] / -main.stoich[s])


def limiting_species(recipe: Recipe, model: KineticModel) -> str:
    """Reactant of the main reaction that runs out first (initial charge plus everything fed)."""
    main = recipe.reactions[0]
    feed = recipe.feed

    def available(s: str) -> float:  # mol per m³ of final volume
        f = feed.volume_fraction if feed else 0.0
        charged = recipe.initial.get(s, 0.0) * (1.0 - f)
        fed = feed.concentrations.get(s, 0.0) * f if feed else 0.0
        return charged + fed

    reactants = [s for s, v in main.stoich.items() if v < 0 and available(s) > 0]
    if not reactants:
        raise ValueError("The main reaction has no reactant in the initial charge or the feed")
    return min(reactants, key=lambda s: available(s) / -main.stoich[s])


@dataclass
class SimResult:
    mode: str
    t: np.ndarray  # s
    T: np.ndarray  # K
    V: np.ndarray  # m³
    n: np.ndarray  # mol, shape (species, time)
    Q_rx: np.ndarray  # W
    Q_cool: np.ndarray  # W
    Q_evap: np.ndarray  # W, heat removed by boiling (open vessel at T_boil)
    T_jacket: np.ndarray  # K
    X_ac: np.ndarray  # accumulation of the key reactant (fraction of total)
    MTSR_t: np.ndarray  # K, MTSR if cooling failed at time t
    tau_key: np.ndarray  # s, characteristic consumption time of the key reactant
    species: list[str]
    key: str
    T_process: float
    dT_ad: float  # K, adiabatic rise for full conversion of the key reactant (final mass)
    rho: float
    limiting: str  # limiting reactant of the main reaction
    conversion: np.ndarray  # conversion of the limiting reactant over time
    target_conversion: float  # the batch ends when this conversion is reached
    t_complete: float | None  # s, when the target was reached; None if it never was
    t_dose: float  # s, end of dosing (0 for batch)
    max_hold: float  # s, longest hold allowed after dosing
    end_reason: str = "complete"  # "complete" | "stalled" | "time_limit" | "runaway"
    exhausted: str | None = None  # a co-reactant that ran out, if any

    @property
    def completed(self) -> bool:
        return self.end_reason == "complete"

    @property
    def t_end(self) -> float:
        return float(self.t[-1])

    @property
    def final_conversion(self) -> float:
        return float(self.conversion[-1])

    @property
    def status(self) -> str:
        """One-line description of how the batch ended."""
        h = self.t_end / 3600
        if self.end_reason == "complete":
            return f"Reaction complete: {self.target_conversion:.0%} of {self.limiting} converted at t = {h:.2f} h."
        if self.end_reason == "runaway":
            return (f"RUNAWAY: the batch reached the abort temperature at t = {h:.2f} h "
                    f"({self.final_conversion:.1%} of {self.limiting} converted).")
        if self.end_reason == "stalled":
            why = (f"{self.exhausted} ran out (used up by side reactions)" if self.exhausted
                   else "the reaction effectively stopped")
            return (f"Reaction stalled at t = {h:.2f} h: {why}, with {self.final_conversion:.1%} of {self.limiting} "
                    f"converted (target {self.target_conversion:.0%}).")
        return (f"Reaction NOT complete: {self.final_conversion:.1%} of {self.limiting} converted after the "
                f"maximum hold of {self.max_hold / 3600:.2g} h following dosing (target "
                f"{self.target_conversion:.0%}); it is still reacting slowly.")

    @property
    def MTSR(self) -> float:
        return float(np.max(self.MTSR_t))

    @property
    def X_ac_max(self) -> float:
        return float(np.max(self.X_ac))

    @property
    def dT_max(self) -> float:
        return float(np.max(self.T - self.T_process))

    @property
    def boiled(self) -> bool:
        return bool(np.any(self.Q_evap > 0))

    @property
    def Q_evap_peak(self) -> float:
        return float(np.max(self.Q_evap))

    @property
    def tau_min(self) -> float:
        finite = self.tau_key[np.isfinite(self.tau_key)]
        return float(np.min(finite)) if finite.size else float("inf")

    def final_amount(self, species: str) -> float:
        return float(self.n[self.species.index(species), -1])


def _solve(rhs, span, y, **kw):
    """solve_ivp with LSODA, falling back to BDF if LSODA fails. LSODA is fast for ordinary
    recipes but can fail on near-instantaneous reactions (k ~ 1e8 m³/mol/s, e.g. the Bourne
    test reactions), where BDF succeeds."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # LSODA convergence chatter; failure is checked below
        sol = solve_ivp(rhs, span, y, method="LSODA", **kw)
    if sol.success:
        return sol
    return solve_ivp(rhs, span, y, method="BDF", **kw)


def simulate(
    recipe: Recipe,
    model: KineticModel,
    V_final: float,
    mode: Literal["isothermal", "cooling_limited"] = "isothermal",
    UA: Callable[[float], float] | None = None,
    T_jacket_min: float | None = None,
    T_jacket_max: float | None = None,
    gain: float = 5.0,
    T_boil: float | None = None,
    T_abort: float | None = None,
    stop_when_complete: bool = True,
) -> SimResult:
    """Simulate one batch in a vessel of final working volume ``V_final`` (m³).

    ``T_boil``: boiling point of an open vessel; ``None`` for a closed vessel (no cap).
    ``T_abort``: stop the simulation if the batch reaches this temperature (end reason
    "runaway"), e.g. the temperature at which the vessel is taken to fail.
    ``stop_when_complete``: end the batch when the main reaction completes or stalls (normal
    screening). Set False to keep simulating secondary reactions, e.g. to test whether a
    decomposition runs away after the main reaction has finished.
    """
    if mode == "cooling_limited" and (UA is None or T_jacket_min is None):
        raise ValueError("cooling_limited mode needs UA(V) and T_jacket_min")
    p = recipe.properties
    ns = len(model.species)
    T_p = recipe.T_process
    T_j_max = T_jacket_max if T_jacket_max is not None else T_p + 50.0

    feed = recipe.feed
    f = feed.volume_fraction if feed else 0.0
    V0 = V_final * (1.0 - f)
    n0 = np.zeros(ns)
    for s, c in recipe.initial.items():
        n0[model.index[s]] = c * V0
    # A reactant supplied from a gas phase is held at saturation (the lab has no transfer limit; F6).
    gas = recipe.gas
    g_idx = model.index[gas.species] if gas is not None else None
    if gas is not None:
        n0[g_idx] = gas.C_sat * V0
    if feed:
        t_dose = feed.dosing_time.nominal
        Q_feed = V_final * f / t_dose
        F_feed = np.zeros(ns)
        for s, c in feed.concentrations.items():
            F_feed[model.index[s]] = c * Q_feed
        T_feed = feed.T_feed if feed.T_feed is not None else T_p
    else:
        t_dose, Q_feed, F_feed, T_feed = 0.0, 0.0, np.zeros(ns), T_p

    def jacket(T: float, V: float, Q_rx: float, Q_sens: float) -> tuple[float, float]:
        """Jacket temperature and cooling duty of the capacity-limited controller."""
        ua = UA(V)
        T_j_ideal = T - (Q_rx + Q_sens) / ua - gain * (T - T_p)
        T_j = min(max(T_j_ideal, T_jacket_min), T_j_max)
        return T_j, ua * (T - T_j)

    def heating_fraction(T):
        """Share of surplus heat that still heats an open batch; the rest boils off.

        1 below T_boil - BOIL_RAMP_K, falling linearly to 0 at T_boil. A continuous ramp rather
        than a jump at T_boil, which can trap LSODA in endless step rejections. The batch
        approaches T_boil from below and never exceeds it."""
        return np.clip((T_boil - T) / BOIL_RAMP_K, 0.0, 1.0)

    def rhs(t: float, y: np.ndarray, dosing: bool) -> np.ndarray:
        n, V, T = y[:ns], y[ns], y[ns + 1]
        # Above the abort temperature the state is frozen (the "switch" of Fogler 2020,
        # Eq. E13-6.29), which keeps a violent runaway numerically stable. The switch is a
        # continuous ramp over ABORT_RAMP_K rather than a jump: a jump can trap LSODA in
        # endless step rejections. Below T_abort the equations are unchanged, and the output
        # is cut at the first crossing of T_abort, so the ramp never appears in results.
        scale = 1.0
        if T_abort is not None and T > T_abort:
            scale = max(0.0, 1.0 - (T - T_abort) / ABORT_RAMP_K)
            if scale == 0.0:
                return np.zeros_like(y)
        r = model.rates(n / V, T)
        dn = V * (model.nu.T @ r)
        Q_rx = V * float(np.dot(-model.dH, r))
        dV, Q_sens = 0.0, 0.0
        if dosing:
            dn = dn + F_feed
            dV = Q_feed
            Q_sens = p.rho * p.cp * Q_feed * (T_feed - T)
        if g_idx is not None:
            dn[g_idx] = gas.C_sat * dV  # concentration stays at saturation as the batch grows
        if mode == "isothermal":
            dT = 0.0
        else:
            _, Q_cool = jacket(T, V, Q_rx, Q_sens)
            dT = (Q_rx + Q_sens - Q_cool) / (p.rho * V * p.cp)
            if T_boil is not None and dT > 0:
                dT *= heating_fraction(T)  # boiling: surplus heat goes into evaporation
        return scale * np.concatenate([dn, [dV, dT]])

    n_scale = max(float(n0.sum()), float(F_feed.sum()) * t_dose, 1e-30)
    atol = np.concatenate([np.full(ns, 1e-9 * n_scale), [1e-12 * V_final, 1e-6]])

    # The batch ends when the limiting reactant reaches the target conversion, or when the
    # maximum hold time after dosing runs out (slow or incomplete reactions).
    lim = model.index[limiting_species(recipe, model)]
    n_lim_total = n0[lim] + F_feed[lim] * t_dose
    target = recipe.completion

    def conversion(y_: np.ndarray) -> float:
        return 1.0 - max(float(y_[lim]), 0.0) / n_lim_total

    def complete(t: float, y_: np.ndarray, dosing: bool) -> float:
        return conversion(y_) - target

    complete.terminal = True  # type: ignore[attr-defined]
    complete.direction = 1  # type: ignore[attr-defined]

    def conversion_rate(y_: np.ndarray) -> float:
        """d(conversion)/dt in 1/s after dosing (no feed)."""
        n_, V_, T_ = y_[:ns], y_[ns], y_[ns + 1]
        r_ = model.rates(n_ / V_, T_)
        return -V_ * float(model.nu[:, lim] @ r_) / n_lim_total

    def stalled(t: float, y_: np.ndarray, dosing: bool) -> float:
        return conversion_rate(y_) * 3600.0 - STALL_RATE_PER_HOUR

    stalled.terminal = True  # type: ignore[attr-defined]
    stalled.direction = -1  # type: ignore[attr-defined]

    def runaway_time(sol) -> float | None:
        """First time the (frozen-at-T_abort) solution reaches T_abort, refined on the dense output."""
        if T_abort is None:
            return None
        hits = np.where(sol.y[ns + 1] >= T_abort - 1e-9)[0]
        if not hits.size:
            return None
        j = int(hits[0])
        if j == 0:
            return float(sol.t[0])
        f = lambda tt: float(sol.sol(tt)[ns + 1]) - T_abort  # noqa: E731
        lo, hi = float(sol.t[j - 1]), float(sol.t[j])
        return brentq(f, lo, hi, xtol=1e-6) if f(lo) < 0 < f(hi) else hi

    y = np.concatenate([n0, [V0, T_p]])
    ts, ys, dosing_flags = [], [], []
    t_complete: float | None = None
    end_reason = "complete"
    ran_away = False
    if feed:
        sol = _solve(
            rhs, (0.0, t_dose), y, args=(True,), rtol=1e-7, atol=atol,
            dense_output=True, max_step=t_dose / MIN_STEPS_PER_PHASE,
        )
        if not sol.success:
            raise RuntimeError(f"Reactor simulation failed during dosing: {sol.message}")
        t_run = runaway_time(sol)
        t_stop = t_run if t_run is not None else t_dose
        t_grid = np.linspace(0.0, t_stop, 401)
        ts.append(t_grid)
        ys.append(sol.sol(t_grid))
        dosing_flags.append(np.full(t_grid.size, True))
        y = ys[-1][:, -1]
        if t_run is not None:
            ran_away, end_reason = True, "runaway"

    t0 = t_dose
    if ran_away:
        pass
    elif stop_when_complete and conversion(y) >= target:
        t_complete = t0
    elif stop_when_complete and conversion_rate(y) * 3600.0 < STALL_RATE_PER_HOUR and ts:
        end_reason = "stalled"  # already stopped by the end of dosing
    else:
        t_max = t0 + recipe.hold_time
        sol = _solve(
            rhs, (t0, t_max), y, args=(False,), rtol=1e-7, atol=atol,
            events=(complete, stalled) if stop_when_complete else None,
            dense_output=True, max_step=(t_max - t0) / MIN_STEPS_PER_PHASE,
        )
        if not sol.success:
            raise RuntimeError(f"Reactor simulation failed after dosing: {sol.message}")
        t_end = float(sol.t[-1])
        t_run = runaway_time(sol)
        if t_run is not None:
            end_reason, t_end = "runaway", t_run
        elif stop_when_complete and sol.t_events[0].size:
            t_complete = t_end = float(sol.t_events[0][0])
        elif stop_when_complete and sol.t_events[1].size:
            end_reason, t_end = "stalled", float(sol.t_events[1][0])
        else:
            end_reason = "time_limit"
        t_hold = np.linspace(t0, t_end, 401)
        start = 1 if ts else 0  # drop the duplicated phase boundary
        ts.append(t_hold[start:])
        ys.append(sol.sol(t_hold)[:, start:])
        dosing_flags.append(np.full(t_hold[start:].size, False))
    if not ts:  # nothing simulated (degenerate: complete or stalled at t = 0)
        ts.append(np.array([0.0]))
        ys.append(y[:, None])
        dosing_flags.append(np.array([False]))

    t = np.concatenate(ts)
    Y = np.concatenate(ys, axis=1)
    dosing_t = np.concatenate(dosing_flags)
    n, V, T = Y[:ns], Y[ns], Y[ns + 1]

    k = model.index[key_species(recipe, model)]
    key = model.species[k]
    main = recipe.reactions[0]
    nu_key = -main.stoich[key]
    dH_main = main.dH.nominal
    n_key_total = n0[k] + F_feed[k] * t_dose

    # Post-processing, vectorised over all output times.
    C = n / V
    r = model.rates_many(C, T)  # (reactions, time)
    Q_rx = V * ((-model.dH) @ r)
    Q_sens = np.where(dosing_t, p.rho * p.cp * Q_feed * (T_feed - T), 0.0)
    Q_evap = np.zeros_like(t)
    if mode == "isothermal":
        Q_cool, T_j = Q_rx + Q_sens, np.full_like(t, np.nan)
    else:
        ua = np.array([UA(v) for v in V])
        T_j = np.clip(T - (Q_rx + Q_sens) / ua - gain * (T - T_p), T_jacket_min, T_j_max)
        Q_cool = ua * (T - T_j)
        if T_boil is not None:
            Q_evap = np.maximum(Q_rx + Q_sens - Q_cool, 0.0) * (1.0 - heating_fraction(T))
            Q_ref = max(float(np.max(np.abs(Q_rx))), float(np.max(np.abs(Q_cool))), 1e-30)
            Q_evap[Q_evap < BOIL_MIN_FRACTION * Q_ref] = 0.0
    rate_key = np.maximum(-model.nu[:, k], 0.0) @ r
    valid = (C[k] > 1e-9 * (n_key_total / V_final)) & (rate_key > 0)
    tau = np.full_like(t, np.inf)
    tau[valid] = C[k, valid] / rate_key[valid]

    X_ac = np.maximum(n[k], 0.0) / n_key_total
    heat_potential = np.maximum(n[k], 0.0) / nu_key * max(-dH_main, 0.0)  # J
    MTSR_t = T + heat_potential / (p.rho * V * p.cp)
    dT_ad = n_key_total / nu_key * max(-dH_main, 0.0) / (p.rho * V_final * p.cp)

    conv = 1.0 - np.maximum(n[lim], 0.0) / n_lim_total

    return SimResult(
        mode=mode, t=t, T=T, V=V, n=n, Q_rx=Q_rx, Q_cool=Q_cool, Q_evap=Q_evap, T_jacket=T_j, X_ac=X_ac,
        MTSR_t=MTSR_t, tau_key=tau, species=list(model.species), key=key, T_process=T_p,
        dT_ad=dT_ad, rho=p.rho, limiting=model.species[lim], conversion=conv, target_conversion=target,
        t_complete=t_complete, t_dose=t_dose, max_hold=recipe.hold_time, end_reason=end_reason,
        exhausted=_exhausted_reactant(recipe, model, n[:, -1], n0 + F_feed * t_dose, lim),
    )


def _exhausted_reactant(
    recipe: Recipe, model: KineticModel, n_end: np.ndarray, n_total: np.ndarray, lim: int
) -> str | None:
    """A main-reaction reactant (other than the limiting one) with under 0.5 % of its total amount left."""
    main = recipe.reactions[0]
    for s, v in main.stoich.items():
        i = model.index[s]
        if v < 0 and i != lim and n_total[i] > 0 and n_end[i] < 5e-3 * n_total[i]:
            return s
    return None
