"""Agitator power.

Typical turbulent power numbers for baffled tanks. These are generic values;
real impellers vary with blade count, angle, clearance and baffling, so users
should override ``Np`` with vendor or measured data where available.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

# Cross-check record for every value: docs/verification.md.
NP_TURBULENT = {
    "rushton": 5.0,  # verified: C&R Vol 6 Fig. 10.59 curve 1 (chart, ~5); open sources 5.0-5.5
    "pitched_blade": 1.3,  # verified: Perry's 9th p. 18-15 (Np = 1.3); open sources 1.27-1.37
    "hydrofoil": 0.3,  # verified: Perry's 9th p. 18-15 (Np = 0.3); open sources 0.27-0.33
    # cross-checked for a FULLY BAFFLED tank only: checalc 0.70; Chomcharn & Armenante (AIChE 2011) measured
    # Po ~0.7 with four baffles, ~0.5 with one beavertail baffle, 0.2-0.3 unbaffled. Glass-lined reactors
    # usually have one baffle, so set Np (about 0.5) or use vendor data for those.
    "retreat_curve": 0.70,
}
KP_LAMINAR = {  # laminar Np = Kp / Re
    "rushton": 70.0,  # verified: C&R Vol 6 Fig. 10.59 (Np ~ 70 at Re = 1, chart reading)
    "pitched_blade": 43.2,  # cross-checked: AIChE CEP 2018 and checalc
    "hydrofoil": 27.4,  # cross-checked: AIChE CEP 2018 and checalc
    "retreat_curve": 50.0,  # cross-checked (rough): checalc; Pfaudler curve in Verschuren (2001) ch. 6 Fig. 3
}


def reynolds(rho: float, N: float, D: float, mu: float) -> float:
    """Impeller Reynolds number, N in rev/s."""
    return rho * N * D**2 / mu


@correlation(
    "power_number",
    source=(
        "Baffled-tank values: Handbook of Industrial Mixing (2004) ch. 6; Bates, Fondy & Corpstein (1963); "
        "Nagata (1975) for laminar Kp"
    ),
    valid={"Re": (1.0e4, None)},
    status="cross-checked",
    notes="Turbulent Np constant; laminar Np = Kp/Re; transitional region approximated by max of the two.",
)
def power_number(Re: float, impeller: str, Np_override: float | None = None) -> float:
    Np_turbulent = Np_override if Np_override is not None else NP_TURBULENT[impeller]
    return max(KP_LAMINAR[impeller] / Re, Np_turbulent)


def power(Np: float, rho: float, N: float, D: float) -> float:
    """Agitator power in W."""
    return Np * rho * N**3 * D**5
