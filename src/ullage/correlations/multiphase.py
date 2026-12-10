"""Gas–liquid mass transfer (F6) and solids suspension (F7).

Volumetric mass-transfer coefficient, van't Riet (1979), as quoted by Labík, Moucha & Kordač,
Kem. Ind. 62 (2013) 147–158, Eqs. 3–4 (cross-checked there; original not read):
    coalescing (water):              kLa = 0.026 (P/V)^0.4 v_s^0.5     [1/s]
    non-coalescing (electrolytes):   kLa = 0.002 (P/V)^0.7 v_s^0.2
with P/V in W/m³ and the superficial gas velocity v_s in m/s. Labík et al. note that the exponent on
P/V for non-coalescing liquids varies widely between studies. The validity range of the original
fit has not been checked (TODO-verify).

Just-suspended speed, Zwietering (1958), Chem. Eng. Sci. 8, 244–253:
    N_js = S ν^0.1 (g Δρ/ρ_L)^0.45 X^0.13 d_p^0.2 D^-0.85      [rev/s]
with X the solids loading in kg solid per 100 kg liquid, d_p and D in m, ν in m²/s. S depends on the
impeller type and the geometry (D/T, clearance) and has no default here: the user supplies it. Form and
exponents checked against the original (Eqs. 5-7; read 2026-12-10): n D^0.85 = K (T/D)^a x^0.20 B^0.13
ν^0.10 (g Δζ/ζ_L)^0.45 at fixed T/C, so S = K (T/D)^a, with B in kg solid per 100 kg liquid. Fitted in fully
baffled vessels of 0.154-0.60 m (2.9-170 L), T/D 1.5-6, T/C 1-7, Re above 3000, B 0.5-20, particles
125-850 µm, ν 0.39-11.1 mm²/s, Δρ 720-1810 kg/m³; criterion: no particle at rest on the bottom for more than
1-2 s; deviations rarely above 10 %. Plant vessels lie outside the fitted range of the dimensionless sizes,
which Zwietering himself extrapolates. At constant geometry it gives P/V ∝ D^-0.55 for suspension, so
constant P/V is conservative.
Record: docs/verification.md.
"""

from __future__ import annotations

from ullage.correlations.registry import correlation

G = 9.81  # m/s²

VANT_RIET = {
    True: (0.026, 0.4, 0.5),   # coalescing
    False: (0.002, 0.7, 0.2),  # non-coalescing
}


@correlation(
    "kla",
    source="van't Riet (1979) Ind. Eng. Chem. Process Des. Dev. 18, 357, via Labík et al. (2013) Kem. Ind. 62, "
    "147, Eqs. 3-4",
    status="cross-checked",
    notes="kLa = 0.026 (P/V)^0.4 vs^0.5 (coalescing) or 0.002 (P/V)^0.7 vs^0.2 (non-coalescing); ungassed P/V "
    "used. Validity range of the original fit not checked (TODO-verify).",
)
def kla(P_per_V: float, v_s: float, coalescing: bool = True) -> float:
    """Volumetric gas–liquid mass-transfer coefficient kLa in 1/s."""
    c, a, b = VANT_RIET[bool(coalescing)]
    return c * P_per_V**a * v_s**b


@correlation(
    "just_suspended_speed",
    source="Zwietering (1958) Chem. Eng. Sci. 8, 244",
    status="verified",
    notes="N_js = S nu^0.1 (g drho/rho_L)^0.45 X^0.13 d_p^0.2 D^-0.85; X in kg solid per 100 kg liquid; "
    "S geometry-specific, supplied by the user. Checked against the original, Eqs. 5-7; fitted at 2.9-170 L, "
    "T/D 1.5-6, Re > 3000.",
)
def just_suspended_speed(S: float, nu: float, rho_s: float, rho_l: float, X: float, d_p: float, D: float) -> float:
    """Zwietering just-suspended speed in rev/s. Returns 0 for particles not denser than the liquid."""
    if rho_s <= rho_l:
        return 0.0
    return S * nu**0.1 * (G * (rho_s - rho_l) / rho_l) ** 0.45 * X**0.13 * d_p**0.2 * D**-0.85
