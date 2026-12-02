import pytest

from ullage import safety  # noqa: F401  (registers tmr_adiabatic)
from ullage.correlations import collect_warnings, registry, registry_markdown
from ullage.correlations.blending import TURBULENT_LIMIT, blend_time
from ullage.correlations.heat_transfer import overall_U
from ullage.correlations.power import power, power_number, reynolds


def test_blend_time_turbulent_value():
    # N = 2 rev/s, Np = 1.3, T/D = 2.5  ->  5.20 / (2 * 1.3^(1/3)) * 6.25
    theta = blend_time(N=2.0, Np=1.3, Re=1e6, D=0.4, T=1.0, H_over_T=1.0)
    assert theta == pytest.approx(5.20 / (2 * 1.3 ** (1 / 3)) * 6.25)


def test_blend_time_regimes_meet_at_boundary():
    Np = 1.3
    Re = TURBULENT_LIMIT / Np ** (1 / 3)
    with collect_warnings():
        above = blend_time(1.0, Np, Re * 1.0000001, 0.4, 1.0, 1.0)
        below = blend_time(1.0, Np, Re * 0.9999999, 0.4, 1.0, 1.0)
    assert above == pytest.approx(below, rel=0.02)


def test_power_and_reynolds():
    Re = reynolds(rho=1000, N=2.0, D=0.5, mu=1e-3)
    assert Re == pytest.approx(5e5)
    assert power(power_number(Re, "rushton"), 1000, 2.0, 0.5) == pytest.approx(5.0 * 1000 * 8 * 0.5**5)


def test_extrapolation_is_recorded():
    with collect_warnings() as w:
        power_number(500.0, "pitched_blade")
    assert any("power_number" in m and "extrapolated" in m for m in w)


def test_no_warning_inside_range():
    with collect_warnings() as w:
        power_number(1e5, "pitched_blade")
    assert w == []


def test_heat_transfer_warns_outside_fitted_range():
    from ullage.correlations.heat_transfer import inside_film_coefficient

    # Perry's Table 18-1: pitched-blade constant fitted only for 80 < Re < 200
    with collect_warnings() as w:
        inside_film_coefficient(Re=1e5, Pr=7, k=0.6, T=1.0, impeller="pitched_blade")
    assert any("pitched blade" in m and "80 < Re < 200" in m for m in w)
    with collect_warnings() as w:
        inside_film_coefficient(Re=1e5, Pr=7, k=0.6, T=1.0, impeller="rushton")  # 40 < Re < 300,000
    assert w == []
    with collect_warnings() as w:  # a user-supplied constant is the user's responsibility
        inside_film_coefficient(Re=1e5, Pr=7, k=0.6, T=1.0, impeller="pitched_blade", C_override=0.6)
    assert w == []


def test_perry_blend_time_constants():
    from ullage.correlations.blending import TRANSITIONAL_CONSTANT, TURBULENT_LIMIT

    assert TURBULENT_LIMIT == 6370.0  # Perry's 9th Eq. 18-10
    assert TRANSITIONAL_CONSTANT == pytest.approx(33490, abs=5)  # Perry's 9th Eq. 18-9


def test_overall_U_series_resistances():
    U = overall_U(h_inside=1000, h_jacket=1000, wall_thickness=0.01, wall_k=10, fouling=0.0)
    assert U == pytest.approx(1 / 0.003)


def test_registry_lists_everything_with_sources():
    names = {c.name for c in registry()}
    assert {"power_number", "blend_time_turbulent", "blend_time_transitional",
            "inside_film_coefficient", "tmr_adiabatic"} <= names
    assert all(c.source for c in registry())
    assert "| `power_number` |" in registry_markdown()
