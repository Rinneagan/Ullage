"""Validation cases: regression tests that keep their headline results from changing silently."""

import math
from pathlib import Path

import pytest

from ullage.engine import run_study
from ullage.schema import Study

CASES = Path(__file__).resolve().parents[1] / "cases"
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def t2():
    return run_study(Study.from_yaml(CASES / "t2_mcmt" / "study.yaml"))


def test_t2_inputs_match_their_sources(t2):
    r = t2.study.recipe
    assert r.properties.rho == pytest.approx(840.0)  # CCPS slide 15
    assert r.reactions[0].dH.nominal == pytest.approx(-47.1e3, rel=1e-3)  # -217 J/g x 840 / 3869
    assert t2.analysis.T_D24 == pytest.approx(199 + 273.15)  # CSB: 390 °F onset
    assert t2.analysis.iso.dT_ad == pytest.approx(85.3, abs=0.2)  # CCPS: 235.3 °C from 150 °C


def test_t2_is_flagged_class_5_already_at_lab_scale(t2):
    assert t2.critical["F2"].status == "lab"
    for V in [t2.study.lab.V_working, *t2.study.plant.scales]:
        r = t2.at("F2", V)
        assert r.verdict == "FAIL" and r.quantities["class"] == 5
        assert r.quantities["MTSR_K"] - 273.15 == pytest.approx(235.3, abs=0.5)


def test_t2_design_cooling_is_adequate_as_the_csb_found(t2):
    assert t2.critical["F1"].status == "none"
    assert t2.at("F1", 6.5).quantities["heat_ratio"] < 0.5


def test_t2_time_to_runaway_matches_observed_order(t2):
    from ullage.kinetics import R_GAS

    rx = t2.study.recipe.reactions[0]
    cp, rho = t2.study.recipe.properties.cp, t2.study.recipe.properties.rho
    dH_mass = -rx.dH.nominal * t2.study.recipe.initial["Na"] / rho
    T0 = 182.2 + 273.15
    tmrs = []
    for Ea in (25 * 4184, 30 * 4184):
        k = rx.k_ref.nominal * math.exp(-Ea / R_GAS * (1 / T0 - 1 / rx.T_ref))
        tmrs.append(cp * R_GAS * T0**2 / (dH_mass * k * Ea) / 60)
    assert 3 < min(tmrs) and max(tmrs) < 20  # observed: ~10 min (CSB p.9)
