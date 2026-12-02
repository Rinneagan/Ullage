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

Open vessels: the batch cannot rise above the boiling point ``T_boil``. Once it
boils, surplus heat goes into evaporation (reflux), reported as ``Q_evap``.
Closed vessels have no cap: the temperature (and pressure) keeps rising.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Literal

import numpy as np
from scipy.integrate import solve_ivp

from ullage.schema import Recipe

R_GAS = 8.314462618  # J/mol/K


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
) -> SimResult:
    """Simulate one batch in a vessel of final working volume ``V_final`` (m³).

    ``T_boil``: boiling point of an open vessel; ``None`` for a closed vessel (no cap).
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

    def rhs(t: float, y: np.ndarray, dosing: bool) -> np.ndarray:
        n, V, T = y[:ns], y[ns], y[ns + 1]
        r = model.rates(n / V, T)
        dn = V * (model.nu.T @ r)
        Q_rx = V * float(np.dot(-model.dH, r))
        dV, Q_sens = 0.0, 0.0
        if dosing:
            dn = dn + F_feed
            dV = Q_feed
            Q_sens = p.rho * p.cp * Q_feed * (T_feed - T)
        if mode == "isothermal":
            dT = 0.0
        else:
            _, Q_cool = jacket(T, V, Q_rx, Q_sens)
            dT = (Q_rx + Q_sens - Q_cool) / (p.rho * V * p.cp)
            if T_boil is not None and T >= T_boil and dT > 0:
                dT = 0.0  # boiling: surplus heat goes into evaporation
        return np.concatenate([dn, [dV, dT]])

    n_scale = max(float(n0.sum()), float(F_feed.sum()) * t_dose, 1e-30)
    atol = np.concatenate([np.full(ns, 1e-9 * n_scale), [1e-12 * V_final, 1e-6]])
    phases: list[tuple[float, float, bool]] = []
    if feed:
        phases.append((0.0, t_dose, True))
    phases.append((t_dose, t_dose + recipe.hold_time, False))

    y = np.concatenate([n0, [V0, T_p]])
    ts, ys, dosing_flags = [], [], []
    for i, (t0, t1, dosing) in enumerate(phases):
        sol = solve_ivp(
            rhs, (t0, t1), y, method="LSODA", args=(dosing,), rtol=1e-7, atol=atol,
            t_eval=np.linspace(t0, t1, 401), max_step=(t1 - t0) / 200.0,
        )
        if not sol.success:
            raise RuntimeError(f"Reactor simulation failed: {sol.message}")
        start = 0 if i == 0 else 1  # drop the duplicated phase boundary
        ts.append(sol.t[start:])
        ys.append(sol.y[:, start:])
        dosing_flags.append(np.full(sol.t[start:].size, dosing))
        y = sol.y[:, -1]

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

    Q_rx = np.empty_like(t)
    Q_cool = np.empty_like(t)
    Q_evap = np.zeros_like(t)
    T_j = np.empty_like(t)
    tau = np.full_like(t, np.inf)
    consuming = np.maximum(-model.nu[:, k], 0.0)
    for i in range(t.size):
        C = n[:, i] / V[i]
        r = model.rates(C, T[i])
        Q_rx[i] = V[i] * float(np.dot(-model.dH, r))
        Q_sens = p.rho * p.cp * Q_feed * (T_feed - T[i]) if dosing_t[i] else 0.0
        if mode == "isothermal":
            Q_cool[i], T_j[i] = Q_rx[i] + Q_sens, np.nan
        else:
            T_j[i], Q_cool[i] = jacket(T[i], V[i], Q_rx[i], Q_sens)
            if T_boil is not None and T[i] >= T_boil - 1e-3:
                Q_evap[i] = max(Q_rx[i] + Q_sens - Q_cool[i], 0.0)
        rate_key = float(np.dot(consuming, r))
        if C[k] > 1e-9 * (n_key_total / V_final) and rate_key > 0:
            tau[i] = C[k] / rate_key

    X_ac = np.maximum(n[k], 0.0) / n_key_total
    heat_potential = np.maximum(n[k], 0.0) / nu_key * max(-dH_main, 0.0)  # J
    MTSR_t = T + heat_potential / (p.rho * V * p.cp)
    dT_ad = n_key_total / nu_key * max(-dH_main, 0.0) / (p.rho * V_final * p.cp)

    return SimResult(
        mode=mode, t=t, T=T, V=V, n=n, Q_rx=Q_rx, Q_cool=Q_cool, Q_evap=Q_evap, T_jacket=T_j, X_ac=X_ac,
        MTSR_t=MTSR_t, tau_key=tau, species=list(model.species), key=key, T_process=T_p,
        dT_ad=dT_ad, rho=p.rho,
    )
