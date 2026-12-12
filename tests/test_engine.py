import math

import pytest

from ullage.engine import run_study
from ullage.report import text_report

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def scan(request):
    from ullage.schema import Study
    from conftest import EXAMPLE

    return run_study(Study.from_yaml(EXAMPLE))


def test_constant_P_per_V_is_held(scan):
    lab_pv = scan.analysis.lab.agitation.P_per_V
    for ctx in scan.contexts.values():
        assert ctx.agitation.P_per_V == pytest.approx(lab_pv, rel=1e-6)


def test_heat_removal_gets_worse_with_scale(scan):
    ratios = [r.quantities["heat_ratio"] for r in scan.results["F1"][1:]]  # skip lab (different vessel)
    assert all(b > a for a, b in zip(ratios, ratios[1:]))


def test_critical_scales_of_example(scan):
    f1, f3 = scan.critical["F1"], scan.critical["F3"]
    assert f1.status == "at" and 1.0 < f1.V < 6.3
    assert f3.status == "at" and 0.1 < f3.V < 1.0
    assert scan.critical["F2"].status == "none"


def test_critical_scale_is_where_margin_crosses_zero(scan):
    from ullage.context import ScaleContext
    from ullage.evaluators import MODES

    f1 = next(m for m in MODES if m.id == "F1")
    V = scan.critical["F1"].V
    below = f1.evaluate(ScaleContext(scan.analysis, V * 0.98)).margin
    above = f1.evaluate(ScaleContext(scan.analysis, V * 1.02)).margin
    assert below > 0 > above


def test_example_batch_stalls_because_side_reaction_uses_up_b(scan):
    for V in (scan.study.lab.V_working, 16.0):
        sim = scan.contexts[V].sim
        assert sim.end_reason == "stalled" and sim.exhausted == "B"
        assert sim.t_end < 6 * 3600  # stops at the stall, not at the 8 h time limit


def test_at_matches_rounded_volumes(scan):
    assert scan.at("F1", 0.1).V == pytest.approx(0.1)  # "100 L" parses to 0.10000000000000002
    with pytest.raises(KeyError):
        scan.at("F1", 0.2)


def test_report_mentions_every_mode(scan):
    text = text_report(scan, detail=True)
    for mode in ("F1", "F2", "F3", "F8"):
        assert mode in text
    assert "Per-scale detail" in text


def test_fast_dosing_boils_at_plant_scale(example_study):
    example_study.recipe.feed = example_study.recipe.feed.model_copy(
        update={"dosing_time": example_study.recipe.feed.dosing_time.model_copy(update={"nominal": 1200.0})}
    )
    scan = run_study(example_study)
    f1 = scan.at("F1", 16.0)
    sim = scan.contexts[16.0].sim
    assert sim.T.max() <= example_study.recipe.MTT + 0.05
    assert f1.verdict == "FAIL" and f1.quantities["boiled"] == 1.0
    assert "boiling point" in f1.explanation


def test_thin_td24_margin_warns(example_study):
    from ullage.schema import Decomposition

    example_study.recipe.decomposition = Decomposition(T_D24=55)
    scan = run_study(example_study)
    lab = scan.results["F2"][0]
    assert lab.quantities["class"] == 2
    assert lab.verdict == "WARN"
    assert "only" in lab.explanation and "below T_D24" in lab.explanation


def test_constant_tip_speed_rule(example_study):
    example_study.plant.scaleup_rule = "constant_tip_speed"
    scan = run_study(example_study)
    lab_tip = scan.analysis.lab.agitation.tip_speed
    assert all(math.isclose(c.agitation.tip_speed, lab_tip, rel_tol=1e-9) for c in scan.contexts.values())


def test_reflux_process_held_by_its_jacket_does_not_boil(example_study):
    # Regression: an open batch run at its boiling point (T_process = MTT) showed ~1e-10 W of
    # round-off "boiling", so F1 failed at lab scale although the jacket coped (66 % of capacity).
    recipe = example_study.recipe
    recipe.MTT = recipe.T_process
    recipe.feed = recipe.feed.model_copy(
        update={"dosing_time": recipe.feed.dosing_time.model_copy(update={"nominal": 6 * 3600.0})}
    )
    scan = run_study(example_study)
    assert not any(c.sim.boiled for c in scan.contexts.values())
    assert scan.critical["F1"].status == "none"
    assert all(r.verdict != "FAIL" for r in scan.results["F1"])


def test_stoessel_class_3_warns_and_is_not_a_critical_scale(example_study):
    # Regression: class 3 (MTT < MTSR < T_D24) is a WARN, but its margin was MTT - MTSR < 0,
    # so the report said "fails at lab scale" next to WARN verdicts.
    from ullage.schema import Decomposition

    mtsr = run_study(example_study).at("F2", example_study.lab.V_working).quantities["MTSR_K"]
    example_study.recipe.MTT = mtsr - 5.0
    example_study.recipe.decomposition = Decomposition(T_D24=f"{mtsr + 40.0} K")
    scan = run_study(example_study)
    assert {r.quantities["class"] for r in scan.results["F2"]} == {3}
    assert {r.verdict for r in scan.results["F2"]} == {"WARN"}
    assert all(r.margin >= 0 for r in scan.results["F2"])
    assert scan.critical["F2"].status == "none"
    assert "fails at lab scale" not in next(l for l in text_report(scan).splitlines() if l.startswith("F2"))


def test_stoessel_margin_sign_follows_the_accepted_class(example_study):
    from ullage.schema import Decomposition

    # Class 2 (MTSR < T_D24 < MTT) is a failure only when the accepted class is 1.
    example_study.recipe.decomposition = Decomposition(T_D24=70)
    example_study.criteria.stoessel_max_class = 1
    scan = run_study(example_study)
    lab = scan.results["F2"][0]
    assert lab.quantities["class"] == 2 and lab.verdict == "FAIL" and lab.margin < 0
    assert scan.critical["F2"].status == "lab"


def test_f1_with_coolant_at_process_temperature_reports_the_peak_release():
    # Regression: with no cooling capacity at T_process, F1 reported "0 kW needs inf%".
    from pathlib import Path

    from ullage.schema import Study

    study = Study.from_yaml(Path(__file__).resolve().parents[1] / "cases" / "hovione_ac2o" / "study.yaml")
    scan = run_study(study)
    r = scan.at("F1", 2.5)
    assert r.verdict == "FAIL" and math.isinf(r.quantities["heat_ratio"])
    assert r.quantities["q_peak_W"] > 10e3
    assert "not below the process temperature" in r.explanation


# -- failing regions: a margin that recovers at larger sizes ------------------ #


def _synthetic(margin_of_logV):
    """A failure mode whose margin is a function of log10 V, scanned like the engine does."""
    from types import SimpleNamespace

    import numpy as np

    from ullage.engine import _critical_scale
    from ullage.evaluators import FailureMode, FailureResult

    def evaluate(ctx):
        m = margin_of_logV(math.log10(ctx.V))
        return FailureResult("FX", ctx.V, m, "FAIL" if m < 0 else "OK", {}, "")

    mode = FailureMode("FX", "Synthetic", "test", lambda a: True, evaluate)
    context = lambda V: SimpleNamespace(V=V)  # noqa: E731
    series = [evaluate(context(V)) for V in np.geomspace(1e-3, 10.0, 25)]
    return _critical_scale(mode, series, context)


def test_a_recovering_margin_gives_its_failing_interval():
    # Fails between 50 L and 300 L only (log10 V = -1.301 and -0.523), then passes again.
    c = _synthetic(lambda x: (x + 1.301) * (x + 0.523))
    assert c.status == "at" and c.V == pytest.approx(0.05, rel=0.01)
    (lo, hi), = c.regions
    assert lo == pytest.approx(0.05, rel=0.01) and hi == pytest.approx(0.3, rel=0.01)
    assert c.recovers


def test_two_failing_intervals_and_a_failure_to_the_end():
    # Fails 10-100 L, passes, then fails again from 1 m3 to the largest size.
    c = _synthetic(lambda x: -1.0 if -2 < x < -1 or x > 0 else 1.0)
    assert [hi is None for _, hi in c.regions] == [False, True]
    assert not c.recovers


def test_lab_failure_that_recovers_is_still_reported_as_lab():
    from ullage.report import _critical_text

    c = _synthetic(lambda x: x + 2.0)  # fails below 10 L, including the 1 L lab
    assert c.status == "lab" and c.V is None and c.recovers
    assert _critical_text(c, 10.0) == "fails at lab scale (fails from the lab to 10 L, passes above 10 L)"


def test_monotonic_failure_has_one_open_region(scan):
    c = scan.critical["F1"]
    assert c.regions == ((c.V, None),) and not c.recovers
