import json
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from ullage.engine import run_study  # noqa: E402
from ullage.schema import Study  # noqa: E402
from ullage.web import charts  # noqa: E402
from ullage.web.model import animation_frames, scale_rows, to_inline_yaml  # noqa: E402
from ullage.web.vessel import vessel_html  # noqa: E402

from conftest import EXAMPLE  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "src" / "ullage" / "web" / "app.py"
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def scan():
    return run_study(Study.from_yaml(EXAMPLE))


def test_inline_yaml_keeps_units_and_distributions():
    assert to_inline_yaml("2 h") == "2 h"
    assert to_inline_yaml({"dist": "normal", "mean": "60 kJ/mol", "sd": "5 kJ/mol"}).startswith("{")
    assert to_inline_yaml(["100 L", "1 m3"]) == "[100 L, 1 m3]"


def test_scale_rows_cover_every_volume(scan):
    rows = scale_rows(scan)
    assert len(rows) == len(scan.volumes)
    assert {"F1", "F2", "F3", "F8", "rpm", "MTSR_C"} <= set(rows[0])


def test_animation_frames_are_consistent(scan):
    frames = animation_frames(scan.contexts[16.0])
    n = len(frames["t_h"])
    assert 50 < n <= 240
    for key in ("T_C", "Tj_C", "level", "Qrx_kW", "Qcool_kW", "Qevap_kW", "Xac", "MTSR_C", "dosing"):
        assert len(frames[key]) == n
    assert frames["level"][-1] == pytest.approx(1.0, abs=1e-3)  # full at the end of dosing
    assert frames["meta"]["impeller"] == "pitched_blade"
    json.dumps(frames)  # must be serialisable for the browser


def test_vessel_html_embeds_data(scan):
    html = vessel_html(animation_frames(scan.contexts[1.0]))
    assert "<svg" in html and "__DATA__" not in html and "requestAnimationFrame" in html


def test_every_chart_builds(scan):
    figs = [charts.verdict_map(scan), charts.heat_chart(scan), charts.mixing_chart(scan),
            charts.safety_chart(scan), charts.accumulation_chart(scan), charts.process_chart(scan),
            charts.batch_chart(scan.contexts[16.0])]
    assert all(f is not None and len(f.data) > 0 for f in figs)


def test_app_runs_without_errors():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception, at.exception
    assert len(at.tabs) == 5
    assert "Illustrative" in at.title[0].value


def test_app_quick_edit_changes_result():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=120).run()
    box = next(t for t in at.text_input if t.label == "Dosing time")
    box.set_value("6 h")
    at.button[0].click().run()  # "Run screen"
    assert not at.exception, at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["F1 · Heat removal"] == "No failure"  # 6 h dosing removes the heat problem
