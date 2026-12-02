"""Jacket heat transfer for agitated vessels.

Inside (process-side) film coefficient:
    Nu = h_i·T/k = C · Re^(2/3) · Pr^(1/3) · (μ/μ_w)^0.14
The wall-viscosity correction is taken as 1 in v0.1.

Overall:  1/U = 1/h_i + s_wall/k_wall + R_fouling + 1/h_jacket
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

# Cross-check record: docs/verification.md. Published jacket correlations differ by up to
# a factor of ~3 at a given Re (VDI Heat Atlas comparison), so treat C as uncertain.
C_HEAT = {
    "rushton": 0.54,  # cross-checked: Perry's 9th Table 18-1 (via checalc) + CPE 2021 paper. Dream (1999) gives 0.74.
    "pitched_blade": 0.53,  # TODO-verify: one source (Perry's Table 18-1 via checalc)
    "hydrofoil": 0.54,  # TODO-verify: no hydrofoil-specific value found; propeller value used as proxy
    "retreat_curve": 0.33,  # TODO-verify: one source (Dream 1999, Chem. Eng., via checalc)
}


@correlation(
    "inside_film_coefficient",
    source=(
        "Nu = C Re^(2/3) Pr^(1/3) (mu/mu_w)^m; Perry's 9th ed. Eq. 18-11 and Table 18-1 "
        "(Chilton, Drew & Jebens 1944; Uhl 1955; Brooks & Su 1959); Dream (1999) for retreat curve"
    ),
    valid={"Re": (400.0, None)},
    notes="Viscosity-ratio correction (mu/mu_w)^0.14 set to 1.",
)
def inside_film_coefficient(
    Re: float, Pr: float, k: float, T: float, impeller: str, C_override: float | None = None
) -> float:
    C = C_override if C_override is not None else C_HEAT[impeller]
    Nu = C * Re ** (2 / 3) * Pr ** (1 / 3)
    return Nu * k / T


def overall_U(h_inside: float, h_jacket: float, wall_thickness: float, wall_k: float, fouling: float) -> float:
    """Overall heat-transfer coefficient in W/m²/K (thin-wall approximation)."""
    return 1.0 / (1.0 / h_inside + wall_thickness / wall_k + fouling + 1.0 / h_jacket)
