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


def test_report_mentions_every_mode(scan):
    text = text_report(scan, detail=True)
    for mode in ("F1", "F2", "F3", "F8"):
        assert mode in text
    assert "Per-scale detail" in text


def test_constant_tip_speed_rule(example_study):
    example_study.plant.scaleup_rule = "constant_tip_speed"
    scan = run_study(example_study)
    lab_tip = scan.analysis.lab.agitation.tip_speed
    assert all(math.isclose(c.agitation.tip_speed, lab_tip, rel_tol=1e-9) for c in scan.contexts.values())
