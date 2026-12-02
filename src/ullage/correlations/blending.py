"""Blend time (macromixing) in baffled stirred tanks, Grenville's correlations.

Turbulent:     N·θ95 = 5.20 · Np^(-1/3) · (T/D)^2          for Re·Np^(1/3) > 6370
Transitional:  N·θ95 = 33500 · Np^(-2/3) · Re^(-1) · (T/D)^2  below that

The two forms meet at Re·Np^(1/3) = 6370 (33500/6370 ≈ 5.26), a consistency
check that the constants are mutually right. Both assume H/T ≈ 1.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

TURBULENT_LIMIT = 6370.0

_SOURCE = "Grenville (1992); Grenville & Nienow, Handbook of Industrial Mixing (2004), ch. 9"


@correlation(
    "blend_time_turbulent",
    source=_SOURCE,
    valid={"Re_Np13": (TURBULENT_LIMIT, None), "H_over_T": (0.9, 1.1)},
)
def blend_time_turbulent(N: float, Np: float, D: float, T: float, Re_Np13: float, H_over_T: float) -> float:
    return 5.20 / (N * Np ** (1 / 3)) * (T / D) ** 2


@correlation(
    "blend_time_transitional",
    source=_SOURCE,
    valid={"Re_Np13": (None, TURBULENT_LIMIT), "H_over_T": (0.9, 1.1)},
    notes="Lower Reynolds limit of the transitional fit to be confirmed.",
)
def blend_time_transitional(
    N: float, Np: float, Re: float, D: float, T: float, Re_Np13: float, H_over_T: float
) -> float:
    return 33500.0 / (N * Np ** (2 / 3) * Re) * (T / D) ** 2


def blend_time(N: float, Np: float, Re: float, D: float, T: float, H_over_T: float) -> float:
    """95% blend time in s, choosing the regime from Re·Np^(1/3)."""
    x = Re * Np ** (1 / 3)
    if x >= TURBULENT_LIMIT:
        return blend_time_turbulent(N, Np, D, T, x, H_over_T)
    return blend_time_transitional(N, Np, Re, D, T, x, H_over_T)
