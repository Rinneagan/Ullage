"""Blend time (macromixing) in baffled stirred tanks, Grenville's correlations.

Turbulent:     N·θ95 = 5.20 · Np^(-1/3) · (T/D)^2            for Re·Np^(1/3) >= 6370
Transitional:  N·θ95 = 183² · Np^(-2/3) · Re^(-1) · (T/D)^2    below that, down to Re = 530

Verified against Perry's 9th ed. (2019) Eqs. 18-8 to 18-10, p. 18-15 (Grenville 1992).

183² = 33489. The transitional form is often written with 183 squared over
(Np^(1/3)·Re)²; it is the same equation. The two forms meet at Re·Np^(1/3) = 6370
(33489/6370 ≈ 5.26 vs 5.20), a consistency check on the constants. Both assume
H/T ≈ 1 and a fully baffled tank. Cross-check record: docs/verification.md.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

TURBULENT_LIMIT = 6370.0
TRANSITIONAL_CONSTANT = 183.0**2

_SOURCE = (
    "Grenville (1992) PhD thesis; Grenville & Nienow, Handbook of Industrial Mixing (2004), ch. 9; "
    "Perry's 9th ed. Eqs. 18-8 to 18-10"
)


@correlation(
    "blend_time_turbulent",
    source=_SOURCE,
    valid={"Re_Np13": (TURBULENT_LIMIT, None), "H_over_T": (0.9, 1.1)},
    status="verified",
    notes="Perry's 9th ed. Eq. 18-8, p. 18-15: Newtonian liquids, liquid level = tank diameter.",
)
def blend_time_turbulent(N: float, Np: float, D: float, T: float, Re_Np13: float, H_over_T: float) -> float:
    return 5.20 / (N * Np ** (1 / 3)) * (T / D) ** 2


@correlation(
    "blend_time_transitional",
    source=_SOURCE,
    valid={"Re": (530.0, None), "Re_Np13": (None, TURBULENT_LIMIT), "H_over_T": (0.9, 1.1)},
    status="verified",
    notes="Perry's 9th ed. Eqs. 18-9 and 18-10, p. 18-15: 33,490 (= 183^2), transition regime 530 < Re < 6400.",
)
def blend_time_transitional(
    N: float, Np: float, Re: float, D: float, T: float, Re_Np13: float, H_over_T: float
) -> float:
    return TRANSITIONAL_CONSTANT / (N * Np ** (2 / 3) * Re) * (T / D) ** 2


def blend_time(N: float, Np: float, Re: float, D: float, T: float, H_over_T: float) -> float:
    """95% blend time in s, choosing the regime from Re·Np^(1/3)."""
    x = Re * Np ** (1 / 3)
    if x >= TURBULENT_LIMIT:
        return blend_time_turbulent(N, Np, D, T, x, H_over_T)
    return blend_time_transitional(N, Np, Re, D, T, x, H_over_T)
