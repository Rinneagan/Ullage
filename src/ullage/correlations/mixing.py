"""Feed-zone mixing: engulfment (micromixing) rate and circulation time.

Engulfment model (E-model), Bałdyga & Bourne (1989):
    E = 0.058·(ε/ν)^(1/2)          [1/s]
with ε the local energy dissipation rate per unit mass and ν the kinematic viscosity.
Valid when engulfment controls micromixing, i.e. Schmidt number ν/D_m < 4000.
Constant checked in two sources: Jasińska (2015) review, Eq. 53-54 and text, and
Verschuren (2001) thesis, ch. 2 Eq. 2 and ch. 6 Eq. 2.

Circulation time:  t_c = V / (Nc·N·D³),  Nc the circulation number (Verschuren 2001,
ch. 6 Eqs. 5-6; for a Rushton turbine Nc = r_c·N_q = 3 × 0.7, ch. 2 Eqs. 12-13).
Record: docs/verification.md.
"""

from __future__ import annotations

import math

from ullage.correlations.registry import correlation

ENGULFMENT_CONSTANT = 0.058

# Circulating flow = Nc·N·D³.
NC_CIRCULATION = {
    # Verschuren (2001) ch. 2 p. 18: flow number 0.7 and circulation ratio 3 (Schoenmakers 1998).
    # Flow number cross-checked (Grenville et al. 2017: 0.65); the ratio 3 has one source (TODO-verify).
    "rushton": 2.1,
    # Verschuren (2001) ch. 6 p. 123: 0.4 measured by LDV above a glass-lined retreat curve impeller
    # (upper loop only; no loop assumed below the impeller)
    "retreat_curve": 0.4,
    # Pumping (flow) numbers only, no circulation ratio found; using the pumping flow overestimates t_c,
    # which is conservative for F4. Cross-checked as pumping numbers: Grenville et al., Chem. Eng.
    # (Aug 2017) Table 1 gives 0.80 (pitched blade) and 0.52 (narrow hydrofoil).
    "pitched_blade": 0.79,
    "hydrofoil": 0.55,
}


@correlation(
    "engulfment_rate",
    source="Bałdyga & Bourne (1989) Chem. Eng. J. 42, 83; Jasińska (2015) Chem. Process Eng. 36, 171; "
    "Verschuren (2001) PhD thesis, TU Eindhoven",
    status="cross-checked",
    notes="E = 0.058 (eps/nu)^0.5. Valid for Schmidt number < 4000 (engulfment controls micromixing).",
)
def engulfment_rate(eps: float, nu: float) -> float:
    """Engulfment rate E in 1/s for local dissipation ``eps`` (W/kg) and kinematic viscosity ``nu`` (m²/s)."""
    return ENGULFMENT_CONSTANT * math.sqrt(eps / nu)


@correlation(
    "circulation_time",
    source="Verschuren (2001) PhD thesis, TU Eindhoven, ch. 2 and 6 (Rushton, retreat curve)",
    notes="t_c = V/(Nc N D^3). Rushton circulation ratio and retreat-curve Nc have one source each "
    "(TODO-verify); pitched-blade and hydrofoil Nc are pumping numbers (cross-checked as such).",
)
def circulation_time(V: float, N: float, D: float, impeller: str, Nc_override: float | None = None) -> float:
    Nc = Nc_override if Nc_override is not None else NC_CIRCULATION[impeller]
    return V / (Nc * N * D**3)
