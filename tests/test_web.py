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
    assert 'data-theme="auto"' in html
    assert 'data-theme="light"' in vessel_html(animation_frames(scan.contexts[1.0]), theme="light")


def test_uncertainty_charts_build(scan):
    from ullage.uncertainty import run_monte_carlo

    mc = run_monte_carlo(scan.study, samples=10, seed=1, workers=1)
    for fig in (charts.p_fail_chart(mc), charts.critical_range_chart(mc), charts.sensitivity_chart(mc, "F1")):
        assert len(fig.data) > 0


def test_every_chart_builds(scan):
    figs = [charts.verdict_map(scan), charts.heat_chart(scan), charts.mixing_chart(scan),
            charts.safety_chart(scan), charts.accumulation_chart(scan), charts.process_chart(scan),
            charts.batch_chart(scan.contexts[16.0])]
    assert all(f is not None and len(f.data) > 0 for f in figs)


def _page_script(key: str):
    def script():
        from ullage.web.ui import render_single_page

        render_single_page(KEY)  # noqa: F821 (KEY is injected below)

    import inspect
    import textwrap

    src = textwrap.dedent(inspect.getsource(script)).replace("KEY", repr(key))
    return src + "\nscript()\n"


def _run_page(key: str):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(_page_script(key), default_timeout=180)
    at.session_state["welcomed"] = True
    return at.run()


def test_app_entry_runs_and_shows_guide():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=180)
    at.session_state["welcomed"] = True
    at.run()
    assert not at.exception, at.exception
    assert any("Start here" in h.value for h in at.header)


@pytest.mark.parametrize("key", ["guide", "overview", "simulator", "scaleup", "thermal", "uncertainty", "data"])
def test_every_page_renders(key):
    at = _run_page(key)
    assert not at.exception, at.exception


def test_quick_edit_changes_result():
    at = _run_page("overview")
    box = next(t for t in at.text_input if t.label == "Dosing time")
    box.set_value("6 h")
    next(b for b in at.button if b.label == "Run screen").click().run()
    assert not at.exception, at.exception
    first = [m.value for m in at.metric if m.label == "First fails at"]
    assert first[0] == "No failure"  # F1: 6 h dosing removes the heat problem


def test_overview_lists_actual_vessels():
    at = _run_page("overview")
    assert not any(s.value == "Your actual vessels" for s in at.subheader)  # example has none
    next(s for s in at.selectbox if s.label == "Example study").set_value("morton_y96").run()
    assert not at.exception, at.exception
    assert any(s.value == "Your actual vessels" for s in at.subheader)
    vessels = at.dataframe[0].value
    assert list(vessels["Vessel"]) == ["1000-gal kettle", "K-7 (2000 gal)"]
    assert list(vessels["F2"]) == ["FAIL", "FAIL"]


def test_inputs_live_in_toolbar_not_sidebar():
    at = _run_page("overview")
    assert len(at.sidebar.children) == 0
    assert any(b.label == "Run screen" for b in at.button)


def test_theme_config_sets_professional_font():
    import tomllib

    cfg = tomllib.loads((APP.parent / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["theme"]["font"].startswith("IBM Plex Sans")
    assert cfg["client"]["toolbarMode"] == "minimal"
