"""Jacket heat transfer for agitated vessels.

Inside (process-side) film coefficient, Perry's 9th ed. Eq. 18-11:
    Nu = h_i·T/k = a · Re^(2/3) · Pr^(1/3) · (μ/μ_w)^m
with T the inside vessel diameter and Re = ρ·N·D²/μ (impeller diameter D).
The wall-viscosity correction is taken as 1 in v0.1.

Overall:  1/U = 1/h_i + s_wall/k_wall + R_fouling + 1/h_jacket

Published constants disagree. For a disc (Rushton) turbine, Perry's Table 18-1 gives
0.54 (Brooks & Su 1959) while Coulson & Richardson Vol. 6 Eq. 12.86c gives 0.74 for
Re > 400, and a VDI Heat Atlas comparison finds a ~3x spread overall. Treat C as one
of the most uncertain inputs. Record: docs/verification.md.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation, record_warning

C_HEAT = {
    "rushton": 0.54,  # verified: Perry's 9th Table 18-1 (Brooks & Su 1959). C&R Vol 6 Eq. 12.86c: 0.74
    "pitched_blade": 0.53,  # verified: Perry's 9th Table 18-1 (Uhl 1955), but fitted only for 80 < Re < 200
    "hydrofoil": 0.54,  # TODO-verify: no hydrofoil constant found (searched 2026-12-03); propeller proxy (Perry's 0.54, C&R 0.64)
    # TODO-verify: Dream (1999) via checalc. Thermopedia's agitated-vessel table also lists 0.33 for a retreat
    # curve (seen only in a search snippet; its equation form and exponents could not be read).
    "retreat_curve": 0.33,
}

# Reynolds-number range each constant was fitted on (Perry's 9th Table 18-1).
FITTED_RE = {
    "rushton": (40.0, 3.0e5),
    "pitched_blade": (80.0, 200.0),
    "hydrofoil": (2000.0, 2000.0),  # propeller proxy: a single data point at Re = 2000
    "retreat_curve": (None, None),  # range not yet confirmed
}


@correlation(
    "inside_film_coefficient",
    source=(
        "Perry's 9th ed. (2019) Eq. 18-11 and Table 18-1, p. 18-16 (Chilton, Drew & Jebens 1944; "
        "Uhl 1955; Brooks & Su 1959; Brown et al. 1947); Dream (1999) for retreat curve"
    ),
    notes="Range checked per impeller (FITTED_RE). Viscosity-ratio correction set to 1.",
)
def inside_film_coefficient(
    Re: float, Pr: float, k: float, T: float, impeller: str, C_override: float | None = None
) -> float:
    lo, hi = FITTED_RE[impeller]
    if C_override is None and ((lo is not None and Re < lo) or (hi is not None and Re > hi)):
        fitted = f"Re = {lo:g}" if lo == hi else f"{lo:g} < Re < {hi:g}"
        side = "above" if hi is not None and Re > hi else "below"
        record_warning(
            f"inside_film_coefficient: the {impeller.replace('_', ' ')} constant was fitted for "
            f"{fitted} (Perry's Table 18-1); used {side} that range (extrapolated)"
        )
    C = C_override if C_override is not None else C_HEAT[impeller]
    Nu = C * Re ** (2 / 3) * Pr ** (1 / 3)
    return Nu * k / T


def overall_U(h_inside: float, h_jacket: float, wall_thickness: float, wall_k: float, fouling: float) -> float:
    """Overall heat-transfer coefficient in W/m²/K (thin-wall approximation)."""
    return 1.0 / (1.0 / h_inside + wall_thickness / wall_k + fouling + 1.0 / h_jacket)
