"""Actual plant vessels (plant.vessels): own diameter, fill and jacket instead of geometric similarity."""

import math

import pytest
import yaml

from conftest import EXAMPLE
from ullage.context import Analysis, ScaleContext
from ullage.engine import run_study
from ullage.geometry import actual_geometry, vessel_geometry
from ullage.report import mc_report, text_report
from ullage.schema import PlantVessel, Study
from ullage.uncertainty import run_monte_carlo


def _study(vessels: list[dict]) -> Study:
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["plant"]["vessels"] = vessels
    return Study.model_validate(data)


def test_actual_geometry_area_and_jacket_height():
    v = PlantVessel(name="R1", V="2 m3", T="1.6 m")
    g = actual_geometry(v, D_over_T=0.4)
    h = 2.0 / (math.pi * 1.6**2 / 4)
    assert g.liquid_height(2.0) == pytest.approx(h)
    assert g.H_over_T == pytest.approx(h / 1.6)
    assert g.wetted_area(2.0) == pytest.approx(math.pi * 1.6 * h + math.pi * 1.6**2 / 4)
    short = actual_geometry(PlantVessel(name="R2", V="2 m3", T="1.6 m", jacket_height="0.5 m"), 0.4)
    assert short.wetted_area(2.0) == pytest.approx(math.pi * 1.6 * 0.5 + math.pi * 1.6**2 / 4)
    assert short.wetted_area(0.5) == pytest.approx(g.wetted_area(0.5))  # level below the jacket top


def test_vessel_matching_the_family_gives_the_same_result():
    study = _study([])
    V = 6.3
    T = vessel_geometry(V, study.plant_design).T
    analysis = Analysis(study)
    family = ScaleContext(analysis, V)
    actual = ScaleContext(analysis, V, PlantVessel(name="same", V=V, T=T))
    assert actual.geom.wetted_area(V) == pytest.approx(family.geom.wetted_area(V))
    assert actual.agitation.N == pytest.approx(family.agitation.N)
    assert actual.UA(V) == pytest.approx(family.UA(V))
    assert actual.sim.T.max() == pytest.approx(family.sim.T.max())


def test_wide_part_filled_vessel_has_less_area_per_volume_and_is_screened():
    T_family = vessel_geometry(6.3, _study([]).plant_design).T
    study = _study([
        {"name": "similar", "V": "6.3 m3", "T": f"{T_family} m"},
        {"name": "tall", "V": "6.3 m3", "T": f"{0.6 * T_family} m", "N": "60 rpm"},
    ])
    scan = run_study(study)
    a = {n: c.geom.wetted_area(c.V) / c.V for n, c in scan.vessel_contexts.items()}
    assert a["tall"] > a["similar"]  # slimmer and taller: more wall per volume
    assert scan.vessel_contexts["tall"].agitation.N * 60 == pytest.approx(60.0)
    for m in scan.modes:
        assert scan.vessel(m.id, "similar").verdict == scan.at(m.id, 6.3).verdict
    report = text_report(scan)
    assert "Actual vessels" in report and "tall" in report


def test_vessel_validation():
    with pytest.raises(ValueError, match="unique"):
        _study([{"name": "R", "V": "1 m3", "T": "1 m"}, {"name": "R", "V": "2 m3", "T": "1 m"}])
    with pytest.raises(ValueError, match="larger than the lab"):
        _study([{"name": "tiny", "V": "0.1 L", "T": "0.05 m"}])


def test_monte_carlo_reports_vessels():
    study = _study([{"name": "R1", "V": "6.3 m3", "T": "1.8 m"}])
    mc = run_monte_carlo(study, samples=12, seed=3, workers=1)
    assert mc.vessel_names == ["R1"]
    for m in mc.mode_ids:
        assert 0.0 <= mc.p_fail_vessel(m, "R1") <= 1.0
    assert "P(fail) in the actual vessels" in mc_report(mc)


def test_report_lists_warnings_raised_only_by_an_actual_vessel():
    # Regression: the text report collected warnings from the similar family only.
    s = _study([{"name": "odd", "V": "5 m3", "T": "1.8 m", "N": 1, "impeller": {"type": "rushton", "D_over_T": 0.4}}])
    scan = run_study(s)
    family = {w for rs in scan.results.values() for r in rs for w in r.warnings}
    own = {w for r in scan.vessel_results["odd"].values() for w in r.warnings} - family
    assert own  # e.g. the Rushton power number outside its fitted Re range
    report = text_report(scan)
    assert all(w in report for w in own)


def test_vessel_jacket_uncertainty_has_its_own_label():
    # Regression: a vessel's jacket h and plant.vessel's were both labelled "plant jacket h".
    from ullage.uncertainty import uncertain_inputs

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    h = {"dist": "lognormal", "median": "1000 W/m2/K", "gsd": 1.5}
    data["plant"]["vessel"]["jacket"]["h_jacket"] = h
    data["plant"]["vessels"] = [{"name": "R-1", "V": "5 m3", "T": "1.8 m",
                                 "jacket": {**data["plant"]["vessel"]["jacket"], "h_jacket": h}}]
    labels = [i.label for i in uncertain_inputs(Study.model_validate(data))]
    assert "plant jacket h" in labels and "jacket h (R-1)" in labels
    assert len(labels) == len(set(labels))
