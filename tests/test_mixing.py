"""Feed-zone mixing: F4 (mesomixing) and F5 (micromixing, E-model) and their correlations."""

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from ullage.context import Analysis
from ullage.correlations.mixing import circulation_time, engulfment_rate
from ullage.kinetics import KineticModel
from ullage.micromixing import feed_zone_selectivity, selectivity_from_amounts
from ullage.schema import FeedPoint, Study

CASE = Path(__file__).resolve().parents[1] / "cases" / "verschuren_bourne3"


def _analyse_module():
    spec = importlib.util.spec_from_file_location("bourne3_analyse", CASE / "analyse.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _base() -> dict:
    return yaml.safe_load((CASE / "study.yaml").read_text(encoding="utf-8"))


# -- correlations and schema (fast) ------------------------------------------- #


def test_engulfment_rate():
    # E = 0.058 (eps/nu)^0.5: 1 W/kg in water (nu 1e-6 m²/s) -> 58 1/s
    assert engulfment_rate(1.0, 1e-6) == pytest.approx(58.0)
    assert engulfment_rate(4.0, 1e-6) == pytest.approx(116.0)


def test_circulation_time():
    # t_c = V/(Nc N D³); Rushton Nc = 3 x 0.7 [Verschuren 2001, ch. 2]
    assert circulation_time(1.0, 1.0, 1.0, "rushton") == pytest.approx(1 / 2.1)
    assert circulation_time(1.0, 2.0, 0.5, "retreat_curve") == pytest.approx(1 / (0.4 * 2 * 0.125))
    assert circulation_time(1.0, 1.0, 1.0, "rushton", Nc_override=1.0) == pytest.approx(1.0)


def test_feed_point_validation():
    assert FeedPoint().eps_ratio == 1.0 and FeedPoint().path is None
    assert FeedPoint(path=[(0.13, 0.1), (0.63, 1.0)]).path[0] == (0.13, 0.1)
    for bad in ({"eps_ratio": 0}, {"path": []}, {"path": [(-1, 0.1)]}, {"path": [(1, -0.1)]}):
        with pytest.raises(ValidationError):
            FeedPoint(**bad)


def test_case_yaml_path_matches_the_derivation():
    mod = _analyse_module()
    assert _base()["lab"]["feed_point"]["path"] == mod.rushton_path(0.2, pieces=mod.YAML_PIECES)
    # bulk region before the impeller: 0.126 circulation times [V01 Eqs. 11-13, p.23]
    assert mod.rushton_path(0.2)[0] == [0.13, 0.12609]


# -- applicability (F4/F5 apply only to fast, competing feeds) ---------------- #


def test_mixing_sensitive_gating(example_study):
    from ullage.evaluators import MODES

    applies = {m.id: m.applies for m in MODES}
    bourne = Analysis(Study.model_validate(_base()))
    assert bourne.competing_feed and bourne.feed_reaction_time < 1e-3
    assert bourne.mixing_sensitive and applies["F4"](bourne) and applies["F5"](bourne)

    example = Analysis(example_study)  # feed reacts in ~100 s, slower than circulation
    assert example.feed_reaction_time == pytest.approx(100.0, rel=1e-6)
    assert not example.mixing_sensitive

    d = _base()  # take the side reaction away: the feed no longer competes
    d["recipe"]["reactions"] = d["recipe"]["reactions"][:1]
    assert not Analysis(Study.model_validate(d)).mixing_sensitive


# -- the E-model (slow) -------------------------------------------------------- #


@pytest.fixture(scope="module")
def bourne():
    return Analysis(Study.model_validate(_base()))


def _uniform(analysis: Analysis, E: float, t_c: float):
    r = analysis.recipe
    return feed_zone_selectivity(r, analysis.model, r.T_process, 0.01, [(E, t_c)], t_c).selectivity


@pytest.mark.slow
def test_fast_engulfment_recovers_perfect_mixing(bourne):
    # Only the excess rate is counted in the zone, so a fast-mixing zone must give the batch result.
    S_ideal = bourne.ideal_selectivity
    assert S_ideal > 0.999  # k1/k2 ~ 4e9: perfect mixing makes almost no ethanol
    assert _uniform(bourne, 1e7, 1.0) == pytest.approx(S_ideal, abs=2e-3)


@pytest.mark.slow
def test_selectivity_rises_with_engulfment_rate(bourne):
    S = [_uniform(bourne, E, 1.0) for E in (10.0, 100.0, 1000.0)]
    assert S[0] < S[1] < S[2] < 1.0


@pytest.mark.slow
def test_richardson_extrapolation_converges(bourne):
    r = bourne.recipe
    path = [(100.0, 1.0)]
    S8 = feed_zone_selectivity(r, bourne.model, r.T_process, 0.01, path, 1.0, groups=8).selectivity
    S32 = feed_zone_selectivity(r, bourne.model, r.T_process, 0.01, path, 1.0, groups=32).selectivity
    assert S8 == pytest.approx(S32, abs=3e-3)


@pytest.mark.slow
def test_selectivity_from_amounts_counts_fed_reagent(bourne):
    # All NaOH to NaCl: selectivity 1; half of it to ethanol: 0.5.
    r, m, V = bourne.recipe, bourne.model, 1.0
    f = r.feed.volume_fraction
    n = np.zeros(len(m.species))
    fed = 1800.0 * f * V
    n[m.index["HCl"]] = 90.0 * (1 - f) * V - fed
    n[m.index["NaCl"]] = fed
    assert selectivity_from_amounts(r, m, n, V) == pytest.approx(1.0)
    n[m.index["NaCl"]] = fed / 2
    assert selectivity_from_amounts(r, m, n, V) == pytest.approx(0.5)


@pytest.mark.slow
def test_pfaudler_reproduces_the_e_model_values():
    # Verschuren (2001) ch. 6, 6 L glass-lined vessel, uniform dissipation. Verschuren's own E-model
    # curve reads 0.270/0.152/0.071; this code gives about 7 % more ethanol at the two lower speeds
    # (cause not found, see SOURCE.md). Pinned here so changes show.
    mod = _analyse_module()
    imp = {"type": "retreat_curve", "D_over_T": 0.6, "Np": 0.64, "Nc": 0.4}
    V = 5.74e-3 * 21 / 20
    H = V / (math.pi / 4 * 0.2**3)
    X = [mod.experiment(_base(), V, N, 600.0, None, imp, H, 1 / 21) for N in (1.12, 2.97, 6.67)]
    assert X == pytest.approx([0.287, 0.165, 0.076], abs=0.003)


# -- the scale-up scenario (slow) --------------------------------------------- #


@pytest.fixture(scope="module")
def scan():
    from ullage.engine import run_study

    return run_study(Study.model_validate(_base()))


@pytest.mark.slow
def test_f5_flags_selectivity_loss_at_constant_P_per_V(scan):
    # Uniform-dissipation models predict no change at constant P/V. With the Rushton feed path the
    # time in the low-dissipation bulk grows with t_c ~ T^(2/3), and the measured 6 -> 44 L rise in
    # ethanol (+0.05, Verschuren Figs. 2-5, 2-8) is reproduced in direction and size.
    sel = [r.quantities["selectivity"] for r in scan.results["F5"]]
    assert all(b < a for a, b in zip(sel, sel[1:]))
    crit = scan.critical["F5"]
    assert crit.status == "at" and scan.study.lab.V_working < crit.V < 0.0438
    f5_44 = scan.at("F5", 0.0438)
    assert f5_44.verdict == "FAIL"
    assert 0.04 < f5_44.quantities["selectivity_lab"] - f5_44.quantities["selectivity"] < 0.10


@pytest.mark.slow
def test_f4_and_f3_on_the_bourne_case(scan):
    # F4: 10 min feed is many circulation times at 4 Hz; it fails only at plant scale.
    assert scan.at("F4", scan.study.lab.V_working).verdict == "OK"
    assert scan.critical["F4"].status == "at" and 0.1 < scan.critical["F4"].V < 10.0
    # F3: the instantaneous feed never builds up (tau_min = inf); the feed reaction time is used.
    f3 = scan.at("F3", scan.study.lab.V_working)
    assert math.isfinite(f3.margin) and f3.verdict == "FAIL"
    assert f3.quantities["t_half_s"] == pytest.approx(math.log(2) * scan.analysis.feed_reaction_time)


@pytest.mark.slow
def test_mixing_modes_do_not_apply_to_the_existing_cases(example_study):
    from ullage.engine import run_study

    result = run_study(example_study)
    assert "F4" not in result.results and "F5" not in result.results


@pytest.mark.slow
def test_feed_zone_chart_builds(scan):
    from ullage.web import charts

    fig = charts.feed_zone_chart(scan)
    assert fig is not None and len(fig.data) == 2


# -- Monte Carlo factors on the mixing correlations ---------------------------- #


def test_mixing_factors_are_sampled_only_where_f4_f5_apply(example_study):
    from ullage.uncertainty import uncertain_inputs

    bourne_labels = [i.label for i in uncertain_inputs(Study.model_validate(_base()))]
    assert "engulfment rate (E)" in bourne_labels and "circulating flow (Nc)" in bourne_labels
    example_labels = [i.label for i in uncertain_inputs(example_study)]
    assert not any("engulfment" in s or "circulating" in s for s in example_labels)


@pytest.mark.slow
def test_mixing_factors_act_on_circulation_time_and_engulfment():
    def lab(uniform: bool = False, **factors):
        d = _base()
        d.setdefault("uncertainty", {}).update(factors)
        if uniform:
            d["lab"]["feed_point"] = {"eps_ratio": 1.0}
        return Analysis(Study.model_validate(d)).lab

    base, faster = lab(), lab(circulation_factor=2.0)
    assert faster.t_circulation == pytest.approx(base.t_circulation / 2, rel=1e-9)
    assert faster.feed_E_path[0][1] == pytest.approx(base.feed_E_path[0][1] / 2, rel=1e-9)
    strong = lab(engulfment_factor=1.5)
    assert strong.feed_E_path[0][0] == pytest.approx(1.5 * base.feed_E_path[0][0], rel=1e-9)
    # One dissipation everywhere: faster engulfment, better selectivity. (Along the Rushton feed path the
    # response is not monotonic: a faster rate also moves engulfment into the low-dissipation bulk region,
    # and selectivity falls between factors 0.5 and 1.5 before rising; see docs/verification.md.)
    assert lab(uniform=True, engulfment_factor=1.5).feed_zone_direct() > lab(uniform=True).feed_zone_direct()
