"""Selectivity of a semibatch feed under micromixing control: the engulfment model (E-model).

Bałdyga & Bourne (1989b) describe a slowly fed reagent as a series of fluid elements. Each
element grows by engulfing the bulk around it at the rate E (1/s) and reacts as it grows:

    dV/dt = E·V·(1 - X)                      X = V / V_bulk (self-engulfment)
    dc/dt = E·(1 - X)·(<c> - c) + R(c)

with <c> the bulk concentrations. As in Verschuren (2001, ch. 2 and 6), the bulk is taken as
constant during one circulation time t_c, and an element is mixed into the bulk after one
circulation. So the feed is split into elements of the volume fed in one circulation time.

Implementation notes (choices of this code, not of the sources):
  * Elements fed close together in time meet the same bulk. The feed is grouped (``groups``),
    one element is solved per group, and the result is applied to the whole group. Two group
    counts (G and G/2) are combined by Richardson extrapolation (error ~1/G).
  * Inside an element only the *excess* rate R(c) - R(<c>) is counted. The engulfed bulk would
    have reacted at R(<c>) anyway, and that is integrated with the bulk (perfectly mixed)
    between groups. This avoids counting bulk reactions once per element.
  * Isothermal at T_process. Heat release in the feed zone is not modelled.
  * Mesomixing (turbulent dispersion of the feed plume) is not modelled; F4 screens for it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from ullage.kinetics import KineticModel, key_species
from ullage.schema import Recipe

RTOL = 1e-4  # results agree with 1e-7 to 4 decimals (Pfaudler test case)
CONSUMED = 1e-6  # element finished when its fed key reactant is below this fraction


@dataclass(frozen=True)
class FeedZoneResult:
    selectivity: float | None  # main product formed per mole of key reactant converted
    key: str
    groups: int


def _rates(model: KineticModel, k: np.ndarray, c: np.ndarray) -> np.ndarray:
    return k * np.prod(np.maximum(c, 0.0) ** model.order, axis=1)


def _element(
    model: KineticModel, k: np.ndarray, cb: np.ndarray, cf: np.ndarray, Vp: float, Vb: float,
    segments: list[tuple[float, float]], i_key: int, atol: float,
) -> tuple[np.ndarray, float]:
    """One fed element: returns its concentrations and volume growth ratio V/Vp at the end."""
    ns = len(cf)
    nuT = model.nu.T
    rb = _rates(model, k, cb)
    key0 = cf[i_key]

    def rhs(t, y, E):
        c, g = y[:ns], y[ns]
        X = min(Vp * np.exp(g) / Vb, 1.0)
        dc = E * (1.0 - X) * (cb - c) + nuT @ (_rates(model, k, c) - rb)
        return np.append(dc, E * (1.0 - X))

    def jac(t, y, E):
        c, g = y[:ns], y[ns]
        X = min(Vp * np.exp(g) / Vb, 1.0)
        cp = np.maximum(c, 1e-300)
        r = _rates(model, k, c)
        dr = r[:, None] * model.order / cp[None, :]
        J = np.zeros((ns + 1, ns + 1))
        J[:ns, :ns] = nuT @ dr - E * (1.0 - X) * np.eye(ns)
        J[:ns, ns] = -E * X * (cb - c)
        J[ns, ns] = -E * X
        return J

    def done(t, y, E):
        return y[i_key] * np.exp(y[ns]) - CONSUMED * key0

    done.terminal = True
    y = np.append(cf, 0.0)
    t0 = 0.0
    for E, t_end in segments:
        if t_end <= t0:
            continue
        sol = solve_ivp(rhs, (t0, t_end), y, method="BDF", jac=jac, args=(E,), events=done,
                        rtol=RTOL, atol=np.append(np.full(ns, atol), 1e-8))
        y = sol.y[:, -1]
        if sol.status == 1 or done(0, y, E) <= 0:
            break
        t0 = t_end
    return y[:ns], float(np.exp(y[ns]))


def _bulk(model: KineticModel, k: np.ndarray, c: np.ndarray, duration: float, atol: float) -> np.ndarray:
    if duration <= 0 or not np.any(_rates(model, k, c) > 0):
        return c
    nuT = model.nu.T
    sol = solve_ivp(lambda t, y: nuT @ _rates(model, k, y), (0.0, duration), c, method="BDF",
                    rtol=RTOL, atol=atol)
    return np.maximum(sol.y[:, -1], 0.0)


def _run(recipe: Recipe, model: KineticModel, T: float, V: float, E_path, t_c: float, groups: int):
    feed = recipe.feed
    sp = model.species
    ns = len(sp)
    f = feed.volume_fraction
    V_feed, Vb = f * V, (1.0 - f) * V
    n = np.array([recipe.initial.get(s, 0.0) for s in sp]) * Vb
    cf = np.array([feed.concentrations.get(s, 0.0) for s in sp])
    k = model.rate_constants(T)
    key = key_species(recipe, model)
    i_key = model.index[key]
    t_feed = float(feed.dosing_time.nominal)
    Vp = V_feed * min(1.0, t_c / t_feed)
    segments = [(E, t) for E, t in E_path]
    segments[-1] = (segments[-1][0], max(segments[-1][1], t_c))  # last region lasts to one circulation
    atol = 1e-9 * max(float(cf.max()), float(n.max() / Vb), 1e-30)
    dV = V_feed / groups
    for _ in range(groups):
        cb = n / Vb
        c, ratio = _element(model, k, cb, cf, Vp, Vb, segments, i_key, atol)
        n = n + dV * (c * ratio - cb * (ratio - 1.0))
        Vb += dV
        n = _bulk(model, k, n / Vb, t_feed / groups, atol) * Vb
    n = _bulk(model, k, n / Vb, float(recipe.hold_time), atol) * Vb
    return n


def selectivity_from_amounts(recipe: Recipe, model: KineticModel, n: np.ndarray, V: float) -> float | None:
    """Main product formed per mole of key reactant converted, from final amounts ``n`` (mol) in a
    batch of final volume ``V``. Same definition as ``ScaleContext.selectivity``."""
    main = recipe.reactions[0]
    products = [s for s, v in main.stoich.items() if v > 0]
    if not products:
        return None
    key = key_species(recipe, model)
    feed = recipe.feed
    f = feed.volume_fraction if feed else 0.0
    i_k, i_p = model.index[key], model.index[products[0]]
    fed = feed.concentrations.get(key, 0.0) * f * V if feed else 0.0
    supplied = recipe.initial.get(key, 0.0) * (1 - f) * V + fed
    converted = supplied - n[i_k]
    formed = n[i_p] - recipe.initial.get(products[0], 0.0) * (1 - f) * V
    if converted <= 0:
        return None
    return float(formed * (-main.stoich[key]) / main.stoich[products[0]] / converted)


def feed_zone_selectivity(
    recipe: Recipe, model: KineticModel, T: float, V: float,
    E_path: list[tuple[float, float]], t_c: float, groups: int = 8,
) -> FeedZoneResult:
    """Selectivity of the semibatch feed under micromixing control.

    ``E_path``: engulfment rate along the fed element's path as ``(E, t_end)`` pairs in s, in
    order; the last one lasts at least one circulation time ``t_c``.
    """
    if recipe.feed is None:
        raise ValueError("feed_zone_selectivity needs a semibatch recipe (with a feed)")
    key = key_species(recipe, model)
    s_full = selectivity_from_amounts(recipe, model, _run(recipe, model, T, V, E_path, t_c, groups), V)
    half = max(groups // 2, 1)
    if s_full is None or half == groups:
        return FeedZoneResult(s_full, key, groups)
    s_half = selectivity_from_amounts(recipe, model, _run(recipe, model, T, V, E_path, t_c, half), V)
    if s_half is None:
        return FeedZoneResult(s_full, key, groups)
    return FeedZoneResult(float(np.clip(2.0 * s_full - s_half, 0.0, 1.0)), key, groups)
