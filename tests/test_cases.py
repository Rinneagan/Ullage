"""Validation cases: regression tests that keep their headline results from changing silently."""

import math
from pathlib import Path

import numpy as np
import pytest

from ullage.engine import run_study
from ullage.kinetics import KineticModel, simulate
from ullage.schema import Study, Uncertain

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


# --------------------------------------------------------------------------- #
# Morton Yellow 96 (calibrated kinetics; see cases/morton_y96/SOURCE.md)
# --------------------------------------------------------------------------- #

MORTON = Path(__file__).resolve().parents[1] / "cases" / "morton_y96"


@pytest.fixture(scope="module")
def morton():
    import importlib.util

    spec = importlib.util.spec_from_file_location("morton_analyse", MORTON / "analyse.py")
    an = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(an)
    study = Study.from_yaml(MORTON / "study.yaml")
    return an, study, run_study(study)


def test_morton_calibration_matches_the_csb_observations(morton):
    from ullage.kinetics import R_GAS

    an, study, scan = morton
    rx, C = study.recipe.reactions[0], study.recipe.initial
    dT_ad = scan.analysis.iso.dT_ad
    assert dT_ad == pytest.approx(173.0, abs=0.1)  # RC1: 40 °C -> 213 °C
    # Fit target: batch sheet "exotherm from 90 to 110 °C over 10 minutes" -> 2 K/min at 100 °C
    assert dT_ad * rx.k_ref.nominal * C["EHA"] * 60 == pytest.approx(2.0, rel=1e-3)
    # Not fitted: Chilworth Dewar from 90 °C reached maximum rate in "clearly less than an hour"
    for Ea in (rx.Ea.params["low"], rx.Ea.params["high"]):
        rate90 = dT_ad * rx.k_ref.nominal * C["EHA"] * math.exp(-Ea / R_GAS * (1 / 363.15 - 1 / rx.T_ref))
        assert R_GAS * 363.15**2 / (Ea * rate90) < 3600.0


def test_morton_flagged_class_5_from_lab_scale(morton):
    _, study, scan = morton
    assert scan.critical["F2"].status == "lab"
    for V in [study.lab.V_working, *study.plant.scales]:
        r = scan.at("F2", V)
        assert r.verdict == "FAIL" and r.quantities["class"] == 5
        assert r.quantities["MTSR_K"] - 273.15 == pytest.approx(263.0, abs=0.5)


def test_morton_cooling_margin_shrinks_with_each_scale_step(morton):
    an, study, scan = morton
    T_nr = [an.no_return(study, ctx) for ctx in an.scale_contexts(study, scan.analysis).values()]
    assert all(a > b for a, b in zip(T_nr, T_nr[1:]))  # pilot -> 1000-gal -> 2000-gal kettle
    assert T_nr[0] > 110.0 > T_nr[2]  # the 108-110 °C hold is recoverable only at the smallest pilot
    assert T_nr[2] == pytest.approx(105.8, abs=0.3)  # actual 1000-gal kettle (60 in, assumed)
    assert T_nr[3] == pytest.approx(102.9, abs=0.3)  # actual K-7


def test_morton_actual_kettles_lose_area_per_gallon_like_the_csb_found(morton):
    _, _, scan = morton
    per_gal = {n: c.geom.wetted_area(c.V) / c.V for n, c in scan.vessel_contexts.items()}
    loss = 1 - per_gal["K-7 (2000 gal)"] / per_gal["1000-gal kettle"]
    assert loss == pytest.approx(0.085, abs=0.003)  # CSB: about 10 %; similar vessels give only 2.8 %
    assert scan.vessel("F2", "K-7 (2000 gal)").quantities["class"] == 5


def test_morton_simulations_near_the_runaway_threshold_finish(morton):
    # Regression: a jump in the abort switch or the boiling cap could trap LSODA indefinitely.
    an, study, scan = morton
    from ullage.context import ScaleContext

    pilot = ScaleContext(scan.analysis, 80 * an.GAL)
    for T0 in np.arange(115.0, 130.0, 0.5):
        an.cooling_from(study, pilot, float(T0))
    fast = study.recipe.reactions[0].k_ref.nominal * 8
    rx = study.recipe.reactions[0].model_copy(update={"k_ref": Uncertain(nominal=fast)})
    hot = study.model_copy(update={"recipe": study.recipe.model_copy(update={"reactions": [rx]})})
    boiled = run_study(hot)
    assert boiled.at("F1", max(study.plant.scales)).verdict == "FAIL"
    sim = boiled.contexts[max(study.plant.scales)].sim
    assert sim.boiled and sim.T.max() == pytest.approx(study.recipe.MTT, abs=1e-3)  # capped at boiling


def test_open_data_time_to_runaway_matches_observed_order(t2_open):
    from ullage.kinetics import R_GAS

    rx = t2_open.study.recipe.reactions[0]
    cp, rho = t2_open.study.recipe.properties.cp, t2_open.study.recipe.properties.rho
    dH_mass = -rx.dH.nominal * t2_open.study.recipe.initial["Na"] / rho
    T0 = 182.2 + 273.15
    tmrs = [cp * R_GAS * T0**2 / (dH_mass * rx.k_ref.nominal * math.exp(-Ea / R_GAS * (1 / T0 - 1 / rx.T_ref)) * Ea) / 60
            for Ea in (25 * 4184, 30 * 4184)]
    assert 3 < min(tmrs) and max(tmrs) < 20


# --------------------------------------------------------------------------- #
# Acetic anhydride hydrolysis, 2500 L (industrial cross-check; see cases/hovione_ac2o/SOURCE.md)
# --------------------------------------------------------------------------- #

AC2O = Path(__file__).resolve().parents[1] / "cases" / "hovione_ac2o"


@pytest.fixture(scope="module")
def ac2o():
    import importlib.util

    spec = importlib.util.spec_from_file_location("ac2o_analyse", AC2O / "analyse.py")
    an = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(an)
    return an, Study.from_yaml(AC2O / "study.yaml")


def test_ac2o_inputs_match_the_thesis(ac2o):
    an, study = ac2o
    rx = study.recipe.reactions[0]
    k25 = math.exp(12.2) * math.exp(-55.2e3 / (8.314462618 * 298.15)) / 1000  # [P21 Table 2.1], m³/mol/s
    assert rx.k_ref.nominal == pytest.approx(k25, rel=1e-3)
    assert study.recipe.feed.volume_fraction * 2500 == pytest.approx(135.0, rel=1e-3)  # 4.5 L/min x 30 min
    assert an._plant_context(study).UA(2.5) == pytest.approx(2918.8, rel=1e-3)  # [P21 p.19]


def test_ac2o_matches_the_published_scale_up_prediction(ac2o):
    an, study = ac2o
    sim = an.run(study)
    a = an.describe(sim)
    assert a["X_ac_max"] == pytest.approx(0.20, abs=0.015)  # [P21]: 20 %
    assert float(np.interp(1800.0, sim.t, sim.T)) - 273.15 == pytest.approx(27.6, abs=0.3)  # end of feed
    assert a["t_complete_min"] == pytest.approx(46.0, abs=4.0)
    b = an.describe(an.run(study, t_dose=133 * 60.0, T_jacket=296.15))
    assert b["X_ac_max"] == pytest.approx(0.05, abs=0.01)  # [P21]: optimised to 5 %
