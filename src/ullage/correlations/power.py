"""Agitator power.

Typical turbulent power numbers for baffled tanks. These are generic values;
real impellers vary with blade count, angle, clearance and baffling, so users
should override ``Np`` with vendor or measured data where available.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

# TODO-verify all constants against Handbook of Industrial Mixing (2004), ch. 6.
NP_TURBULENT = {
    "rushton": 5.0,  # 6-blade disc turbine, baffled
    "pitched_blade": 1.3,  # 4-blade 45° pitched-blade turbine, baffled
    "hydrofoil": 0.3,  # e.g. 3-blade high-efficiency hydrofoil
    "retreat_curve": 0.6,  # glass-lined retreat-curve impeller with finger baffle
}
KP_LAMINAR = {  # laminar Np = Kp / Re
    "rushton": 70.0,
    "pitched_blade": 50.0,
    "hydrofoil": 40.0,
    "retreat_curve": 50.0,
}


def reynolds(rho: float, N: float, D: float, mu: float) -> float:
    """Impeller Reynolds number, N in rev/s."""
    return rho * N * D**2 / mu


@correlation(
    "power_number",
    source="Typical baffled-tank values, Handbook of Industrial Mixing (Paul et al., 2004), ch. 6",
    valid={"Re": (1.0e4, None)},
    notes="Turbulent Np constant; laminar Np = Kp/Re; transitional region approximated by max of the two.",
)
def power_number(Re: float, impeller: str, Np_override: float | None = None) -> float:
    Np_turbulent = Np_override if Np_override is not None else NP_TURBULENT[impeller]
    return max(KP_LAMINAR[impeller] / Re, Np_turbulent)


def power(Np: float, rho: float, N: float, D: float) -> float:
    """Agitator power in W."""
    return Np * rho * N**3 * D**5
