"""Validation cases: regression tests that keep their headline results from changing silently."""

import math
from pathlib import Path

import pytest

from ullage.engine import run_study
from ullage.kinetics import KineticModel, simulate
from ullage.schema import Study

T2 = Path(__file__).resolve().parents[1] / "cases" / "t2_mcmt"
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def t2():
    return run_study(Study.from_yaml(T2 / "study.yaml"))


@pytest.fixture(scope="module")
def t2_open():
    return run_study(Study.from_yaml(T2 / "study_open_data.yaml"))


def test_t2_published_inputs_reproduce_the_books_values(t2):
    model = t2.analysis.model
    k = model.rate_constants(422.0)
    # Fogler (2020) Table E13-6.1: k1A(422 K) = 0.0562573 dm3/mol/h, k2S(422 K) = 8.428e-16 1/h
    assert k[0] * 1e3 * 3600 == pytest.approx(0.0562573, rel=2e-3)
    assert k[1] * 3600 == pytest.approx(8.428e-16, rel=0.2)  # E = 800 kJ/mol: R = 8.31 vs 8.3145 matters here
    assert t2.analysis.iso.dT_ad == pytest.approx(62.0, abs=0.2)


def test_t2_flagged_class_5_from_lab_scale(t2, t2_open):
    for scan, mtsr, td24 in ((t2, 210.8, 205.0), (t2_open, 235.3, 199.0)):
        assert scan.critical["F2"].status == "lab"
        r = scan.at("F2", scan.study.lab.V_working)
        assert r.verdict == "FAIL" and r.quantities["class"] == 5
        assert r.quantities["MTSR_K"] - 273.15 == pytest.approx(mtsr, abs=0.5)
        assert r.quantities["T_D24_K"] - 273.15 == pytest.approx(td24, abs=1.0)


def test_t2_reproduces_published_no_cooling_runaway(t2):
    # Fogler (2020) Example 13-6: with UA = 0 the solvent decomposition takes off at about 3.6 h
    recipe = t2.study.recipe.model_copy(update={"hold_time": 10 * 3600.0})
    sim = simulate(recipe, KineticModel(recipe), V_final=4.0, mode="cooling_limited", UA=lambda V: 1e-9,
                   T_jacket_min=373.15, T_abort=600.0, stop_when_complete=False)
    assert sim.end_reason == "runaway"
    assert sim.t_end / 3600 == pytest.approx(3.6, abs=0.1)
    m = sim.species.index("MCPD")
    assert sim.n[m, -1] / sim.V[-1] / 1000 == pytest.approx(9.9e-7, rel=0.1)


def test_t2_lab_needs_no_cooling_but_plant_does(t2):
    q_v = float(t2.analysis.iso.Q_rx[0])
    for V, needs in ((t2.study.lab.V_working, False), (4.0, True)):
        geom = t2.contexts[V].geom
        passive = 10.0 * geom.wetted_area(V) * (t2.study.recipe.T_process - 298.15)
        assert (q_v * V > passive) is needs


def test_t2_published_jacket_cannot_hold_422K_at_plant_scale(t2):
    assert t2.critical["F1"].status == "at"
    assert 0.5 < t2.critical["F1"].V < 2.0
    assert t2.at("F1", 4.0).quantities["heat_ratio"] == pytest.approx(1.66, abs=0.05)


def test_open_data_time_to_runaway_matches_observed_order(t2_open):
    from ullage.kinetics import R_GAS

    rx = t2_open.study.recipe.reactions[0]
    cp, rho = t2_open.study.recipe.properties.cp, t2_open.study.recipe.properties.rho
    dH_mass = -rx.dH.nominal * t2_open.study.recipe.initial["Na"] / rho
    T0 = 182.2 + 273.15
    tmrs = [cp * R_GAS * T0**2 / (dH_mass * rx.k_ref.nominal * math.exp(-Ea / R_GAS * (1 / T0 - 1 / rx.T_ref)) * Ea) / 60
            for Ea in (25 * 4184, 30 * 4184)]
    assert 3 < min(tmrs) and max(tmrs) < 20
