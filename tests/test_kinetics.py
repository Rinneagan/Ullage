import numpy as np
import pytest

from ullage.kinetics import KineticModel, simulate

from conftest import make_recipe


def test_isothermal_second_order_batch_matches_analytic():
    recipe = make_recipe()
    model = KineticModel(recipe)
    sim = simulate(recipe, model, V_final=1.0)
    k = 1e-6  # m³/mol/s
    C0 = 1000.0  # mol/m³
    C_analytic = C0 / (1 + k * C0 * sim.t)
    C_A = sim.n[model.index["A"]] / sim.V
    assert np.allclose(C_A, C_analytic, rtol=1e-4)


def test_heat_release_integrates_to_reaction_enthalpy():
    recipe = make_recipe()
    model = KineticModel(recipe)
    sim = simulate(recipe, model, V_final=1.0)
    converted = 1000.0 - sim.n[model.index["A"], -1]
    heat = np.trapezoid(sim.Q_rx, sim.t)
    assert heat == pytest.approx(converted * 100e3, rel=1e-3)


def test_adiabatic_batch_reaches_adiabatic_rise():
    recipe = make_recipe(completion=0.999999, reactions=[
        {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1 L/mol/s", "T_ref": 50,
         "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
    ])
    model = KineticModel(recipe)
    sim = simulate(recipe, model, V_final=1.0, mode="cooling_limited", UA=lambda V: 1e-12, T_jacket_min=273.15)
    dT_ad = 1000 * 100e3 / (1000 * 4000)  # 25 K
    assert sim.dT_ad == pytest.approx(dT_ad)
    assert sim.T[-1] - sim.T[0] == pytest.approx(dT_ad, rel=1e-3)
    # Batch: everything is "accumulated" at t = 0, so MTSR = T_p + dT_ad
    assert sim.MTSR == pytest.approx(recipe.T_process + dT_ad, rel=1e-4)


def _fast_adiabatic():
    return make_recipe(reactions=[
        {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1 L/mol/s", "T_ref": 50,
         "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
    ])


def test_open_vessel_cannot_exceed_boiling_point():
    # Slow enough that the 18 s output spacing resolves the heat release.
    recipe = make_recipe(reactions=[
        {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1e-2 L/mol/s", "T_ref": 50,
         "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
    ])  # adiabatic rise would take it 25 K up, to 75 °C
    model = KineticModel(recipe)
    T_boil = 60 + 273.15
    sim = simulate(recipe, model, V_final=1.0, mode="cooling_limited",
                   UA=lambda V: 1e-12, T_jacket_min=273.15, T_boil=T_boil)
    assert sim.T.max() == pytest.approx(T_boil, abs=0.05)
    assert sim.boiled and sim.Q_evap_peak > 0
    # Heat balance: reaction heat = sensible heating + heat boiled off
    converted = 1000.0 - sim.n[model.index["A"], -1]
    sensible = 1000 * 4000 * 1.0 * (sim.T[-1] - recipe.T_process)
    boiled_off = np.trapezoid(sim.Q_evap, sim.t)
    # 3 %: Q_evap is integrated from output samples 18 s apart, not from the solver
    assert sensible + boiled_off == pytest.approx(converted * 100e3, rel=0.03)


def test_closed_vessel_is_not_capped():
    recipe = _fast_adiabatic()
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0, mode="cooling_limited",
                   UA=lambda V: 1e-12, T_jacket_min=273.15, T_boil=None)
    assert sim.T.max() == pytest.approx(recipe.T_process + 25, rel=1e-3)
    assert not sim.boiled


def _semibatch(k_ref: str):
    return make_recipe(
        initial={"A": "1 mol/L"},
        feed={"concentrations": {"B": "4 mol/L"}, "volume_fraction": 0.2, "dosing_time": "1 h"},
        reactions=[{"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": k_ref, "T_ref": 50,
                    "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}],
    )


def test_fast_semibatch_has_little_accumulation():
    recipe = _semibatch("10 L/mol/s")
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.key == "B"
    assert sim.X_ac_max < 0.01


def test_slow_semibatch_accumulates_whole_feed():
    recipe = _semibatch("1e-9 L/mol/s")
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.X_ac_max == pytest.approx(1.0, abs=1e-3)
    assert sim.V[-1] == pytest.approx(1.0)


def test_mtsr_matches_stoessel_semibatch_definition():
    # Stoessel (2020) Eq. 8.22: MTSR = Tr + X_ac * dT_ad(final mass) * m_final / m_now,
    # and Eq. 6.26: MTSR is the maximum over the batch of the cooling-failure temperature.
    recipe = _semibatch("1e-2 L/mol/s")
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    stoessel = sim.T + sim.X_ac * sim.dT_ad * (sim.V[-1] / sim.V)
    assert np.allclose(sim.MTSR_t, stoessel, rtol=1e-12)
    assert sim.MTSR == pytest.approx(stoessel.max())


def test_stoessel_worked_example_arithmetic():
    # Stoessel (2020), book p. 206: 80 °C + 0.25 x 176 K x 3000/2800 kg = 127 °C
    Tr, X_ac, dT_ad, m_final, m_now = 80.0, 0.25, 176.0, 3000.0, 2800.0
    assert Tr + X_ac * dT_ad * m_final / m_now == pytest.approx(127.1, abs=0.05)


def test_batch_stops_when_reaction_completes():
    recipe = make_recipe(reactions=[
        {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "0.1 L/mol/s", "T_ref": 50,
         "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
    ])  # kC0 = 0.1 /s -> 99 % conversion at t = 99 / 0.1 = 990 s, well inside the 2 h maximum
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.end_reason == "complete" and sim.completed
    assert sim.t_end == pytest.approx(990.0, rel=1e-3)
    assert sim.final_conversion == pytest.approx(0.99, abs=1e-6)
    assert "complete" in sim.status


def test_slow_reaction_stops_at_time_limit():
    recipe = make_recipe(reactions=[
        {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1e-4 L/mol/s", "T_ref": 50,
         "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
    ])
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.end_reason == "time_limit" and not sim.completed
    assert sim.t_end == pytest.approx(recipe.hold_time)
    assert sim.final_conversion < 0.99
    assert "NOT complete" in sim.status


def test_substoichiometric_feed_becomes_the_limiting_reactant():
    # Only 0.8 equivalents of B are dosed: B, not A, limits the reaction and the batch completes on B.
    recipe = make_recipe(
        initial={"A": "1 mol/L"},
        feed={"concentrations": {"B": "3.2 mol/L"}, "volume_fraction": 0.2, "dosing_time": "1 h"},
        reactions=[{"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1 L/mol/s", "T_ref": 50,
                    "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}],
    )
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.limiting == "B"
    assert sim.end_reason == "complete"


def test_reaction_stalls_when_side_reaction_uses_up_coreactant():
    # 1.05 eq of B, but a fast consecutive side reaction P + B -> S also consumes B,
    # so B runs out before A reaches 99 % conversion.
    recipe = make_recipe(
        initial={"A": "1 mol/L"},
        feed={"concentrations": {"B": "4.2 mol/L"}, "volume_fraction": 0.2, "dosing_time": "1 h"},
        reactions=[
            {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1 L/mol/s", "T_ref": 50,
             "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"},
            {"stoich": {"P": -1, "B": -1, "S": 1}, "k_ref": "0.2 L/mol/s", "T_ref": 50,
             "Ea": "50 kJ/mol", "dH": "-50 kJ/mol"},
        ],
    )
    sim = simulate(recipe, KineticModel(recipe), V_final=1.0)
    assert sim.limiting == "A"
    assert sim.end_reason == "stalled"
    assert sim.exhausted == "B"
    assert sim.final_conversion < 0.99
    assert sim.t_end < recipe.feed.dosing_time.nominal + recipe.hold_time
    assert "B ran out" in sim.status


def test_runaway_stop_and_running_past_completion():
    recipe = _fast_adiabatic()  # adiabatic: 50 °C + 25 K = 75 °C
    model = KineticModel(recipe)
    hot = simulate(recipe, model, V_final=1.0, mode="cooling_limited", UA=lambda V: 1e-12,
                   T_jacket_min=273.15, T_abort=333.15)  # abort at 60 °C, before the 75 °C plateau
    assert hot.end_reason == "runaway" and "RUNAWAY" in hot.status
    assert hot.T.max() == pytest.approx(333.15, abs=0.05)
    cool = simulate(recipe, model, V_final=1.0, mode="cooling_limited", UA=lambda V: 1e-12,
                    T_jacket_min=273.15, T_abort=400.0, stop_when_complete=False)
    assert cool.end_reason == "time_limit"  # never reaches 400 K; runs the full hold
    assert cool.t_end == pytest.approx(recipe.hold_time)


def test_known_jacket_U_overrides_correlations():
    from ullage.context import Analysis, ScaleContext
    from ullage.schema import Study
    import yaml
    from conftest import EXAMPLE

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["plant"]["vessel"]["jacket"]["U"] = "123 W/m2/K"
    ctx = ScaleContext(Analysis(Study.model_validate(data)), 4.0)
    assert ctx.U == pytest.approx(123.0)


def test_amounts_scale_linearly_with_volume():
    recipe = _semibatch("1e-2 L/mol/s")
    model = KineticModel(recipe)
    small = simulate(recipe, model, V_final=0.001)
    big = simulate(recipe, model, V_final=10.0)
    assert np.allclose(big.Q_rx, small.Q_rx * 1e4, rtol=1e-5)
    assert np.allclose(big.X_ac, small.X_ac, atol=1e-6)
