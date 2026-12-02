"""Thermal safety: time to maximum rate, T_D24 and Stoessel criticality classes."""

from __future__ import annotations

import math

from scipy.optimize import brentq

from ullage.correlations.registry import correlation
from ullage.kinetics import R_GAS
from ullage.schema import Decomposition

TMR_24H = 24 * 3600.0


@correlation(
    "tmr_adiabatic",
    source="Townsend & Tou (1980); Frank-Kamenetskii; Stoessel, Thermal Safety of Chemical Processes (2008/2020)",
    status="verified",
    notes=(
        "TMR_ad = cp R T^2 / (q(T) Ea): Stoessel (2020) Eq. 2.55, p. 57. Zero-order approximation, "
        "conservative (Stoessel p. 50)."
    ),
)
def tmr_adiabatic(T: float, q_T: float, cp: float, Ea: float) -> float:
    """Adiabatic time to maximum rate (s), from heat-release rate q_T (W/kg) at T (K)."""
    return cp * R_GAS * T**2 / (q_T * Ea)


def decomposition_heat_rate(decomp: Decomposition, T: float) -> float:
    return decomp.q_ref * math.exp(-decomp.Ea / R_GAS * (1.0 / T - 1.0 / decomp.T_ref))


def td24(decomp: Decomposition | None, cp: float) -> float:
    """Temperature (K) at which TMR_ad = 24 h. Infinity if no decomposition data."""
    if decomp is None:
        return math.inf
    if decomp.T_D24 is not None:
        return decomp.T_D24

    def f(T: float) -> float:
        return math.log(tmr_adiabatic(T, decomposition_heat_rate(decomp, T), cp, decomp.Ea) / TMR_24H)

    return brentq(f, 200.0, 1500.0, xtol=1e-3)


def stoessel_class(MTSR: float, MTT: float, T_D24: float) -> int:
    """Criticality class 1 (safest) to 5 after Stoessel.

    1: MTSR < MTT < T_D24      2: MTSR < T_D24 < MTT     3: MTT < MTSR < T_D24
    4: MTT < T_D24 < MTSR      5: T_D24 < MTT and T_D24 < MTSR
    """
    if MTSR >= T_D24:
        return 4 if MTT < T_D24 else 5
    if MTSR < MTT:
        return 1 if MTT < T_D24 else 2
    return 3
