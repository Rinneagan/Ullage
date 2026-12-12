import math

import numpy as np
import pytest

from ullage.engine import run_study
from ullage.schema import Study, Uncertain
from ullage.uncertainty import (
    apply_sample,
    critical_from_margins,
    first_order_index,
    run_monte_carlo,
    sample_matrix,
    uncertain_inputs,
)

from conftest import EXAMPLE


@pytest.fixture
def study() -> Study:
    return Study.from_yaml(EXAMPLE)


def _only(study: Study, keep: set[str]) -> Study:
    """Copy of the study with every uncertain input fixed except the labels in ``keep``."""
    s = study.model_copy(deep=True)
    for inp in uncertain_inputs(s):
        if inp.label not in keep:
            s = apply_sample(s, [inp], np.array([inp.value.nominal]))
    return s


def test_finds_uncertain_inputs_with_labels(study):
    labels = [i.label for i in uncertain_inputs(study)]
    assert labels == ["Ea (main)", "heat-transfer correlation (C)", "power number (Np)", "blend-time correlation"]


def test_latin_hypercube_marginals(study):
    inputs = uncertain_inputs(study)
    X = sample_matrix(inputs, 400, seed=3)
    assert X.shape == (400, 4)
    Ea = X[:, 0]  # normal, mean 60 kJ/mol, sd 5 kJ/mol
    assert Ea.mean() == pytest.approx(60e3, rel=0.01)
    assert Ea.std() == pytest.approx(5e3, rel=0.05)
    f_h = X[:, 1]  # lognormal, median 1, gsd 1.35
    assert np.median(f_h) == pytest.approx(1.0, rel=0.03)
    assert np.exp(np.log(f_h).std()) == pytest.approx(1.35, rel=0.03)
    # Latin hypercube: every 1/400 slice of each margin is used exactly once
    from scipy import stats
    q = stats.norm.cdf(Ea, loc=60e3, scale=5e3)
    assert np.array_equal(np.sort(np.floor(q * 400).astype(int)), np.arange(400))


def test_apply_sample_fixes_values_without_touching_original(study):
    inputs = uncertain_inputs(study)
    s2 = apply_sample(study, inputs, np.array([70e3, 2.0, 1.1, 0.9]))
    assert s2.recipe.reactions[0].Ea == Uncertain(nominal=70e3)
    assert s2.uncertainty.heat_transfer_factor.nominal == 2.0
    assert study.recipe.reactions[0].Ea.nominal == pytest.approx(60e3)  # original unchanged
    assert uncertain_inputs(s2) == []


def test_critical_scale_interpolation():
    V = [1.0, 10.0, 100.0]
    assert critical_from_margins(V, np.array([1.0, 0.5, -0.5])) == pytest.approx(10 ** 1.5)
    assert critical_from_margins(V, np.array([-0.1, -1.0, -2.0])) == 0.0
    assert math.isinf(critical_from_margins(V, np.array([1.0, 1.0, 0.1])))


def test_first_order_index_separates_relevant_and_irrelevant_inputs():
    rng = np.random.default_rng(0)
    x1, x2 = rng.uniform(size=500), rng.uniform(size=500)
    y = 3 * x1 + 0.1 * rng.normal(size=500)
    assert first_order_index(x1, y) > 0.9
    assert first_order_index(x2, y) < 0.05


@pytest.mark.slow
def test_heat_transfer_factor_drives_heat_removal(study):
    s = _only(study, {"heat-transfer correlation (C)"})
    mc = run_monte_carlo(s, samples=16, seed=2, workers=1)
    assert mc.n == 16 and not mc.failed_samples
    target, sens = mc.sensitivity("F1")
    assert target == "critical scale"
    assert sens[0].label == "heat-transfer correlation (C)"
    assert sens[0].spearman > 0.9  # better heat transfer -> fails at a larger vessel
    assert mc.p_fail_at("F1", 16.0) == 1.0
    lo, med, hi = mc.critical_quantiles("F1")
    assert lo < med < hi


@pytest.mark.slow
def test_without_uncertainty_matches_deterministic_scan(study):
    s = _only(study, set())
    mc = run_monte_carlo(s, samples=10, seed=1, workers=1)
    det = run_study(s)
    crit = mc.critical[:, mc.mode_ids.index("F1")]
    assert np.ptp(crit) == 0  # every sample identical
    assert crit[0] == pytest.approx(det.critical["F1"].V, rel=0.03)  # interpolated vs refined
    lo, med, hi = mc.critical_quantiles("F2")
    assert math.isinf(lo) and math.isinf(med) and math.isinf(hi)  # never fails: inf, not nan


def test_wilson_interval_brackets_the_estimate_and_narrows_with_samples():
    from ullage.uncertainty import wilson_interval

    lo, hi = wilson_interval(0.68, 200)
    assert lo < 0.68 < hi and hi - lo == pytest.approx(0.13, abs=0.01)
    lo2, hi2 = wilson_interval(0.68, 10_000)
    assert hi2 - lo2 < (hi - lo) / 5
    # No failures seen is not "0 % certain": the interval keeps a non-zero upper end.
    assert wilson_interval(0.0, 50) == (0.0, pytest.approx(0.071, abs=0.002))


def test_reports_show_the_seed_actually_used(study):
    # Regression: the reports printed study.uncertainty.seed even when --seed (or the web app's seed
    # box) overrode it, so a reader could not reproduce the run from the report.
    from ullage.report import mc_report

    s = study.model_copy(deep=True)
    mc = run_monte_carlo(s, samples=10, seed=42, workers=1)
    assert mc.seed == 42 != s.uncertainty.seed
    assert "seed 42" in mc_report(mc) and "from 10 samples" in mc_report(mc)
