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
    from ullage.web.equipment import drawn_levels, model_payload, spec_from_context

    ctx = scan.contexts[1.0]
    frames = animation_frames(ctx)
    spec = spec_from_context(ctx)
    model = {**model_payload(spec), "level_z": drawn_levels(spec, frames["level"])}
    html = vessel_html(frames, model)
    assert "webgl2" in html and "__DATA__" not in html and "requestAnimationFrame" in html
    assert '"theme": "auto"' in html and '"parts": [' in html and '"level_z": [' in html
    assert '"theme": "light"' in vessel_html(frames, model, theme="light")
    # the level rises with the fill and ends at the drawn level of the full batch
    assert model["level_z"][-1] == pytest.approx(spec.level, abs=2e-3 * spec.T)
    assert all(b >= a - 1e-9 for a, b in zip(model["level_z"], model["level_z"][1:]))


def test_vessel_is_an_inline_component_not_an_iframe():
    # Regression: components.v1.html put the drawing in a sandboxed iframe, which made the browser
    # log "Unrecognized feature" and "allow-scripts and allow-same-origin" warnings.
    import inspect

    from ullage.web import ui, vessel

    assert "components.v1" not in inspect.getsource(ui) and "components.html" not in inspect.getsource(ui)
    assert vessel.VESSEL_JS.rstrip().endswith("export default drawVessel;")
    # In a shadow root there is no document-level :root or <body>, and ids must be looked up locally.
    assert ":root" not in vessel.VESSEL_CSS and "html,body" not in vessel.VESSEL_CSS
    assert "document.getElementById" not in vessel._DRAW_JS
    # Streamlit calls the script again when the data changes: it must stop the previous animation.
    assert "__ullageStop" in vessel._DRAW_JS and "if (stopped) return;" in vessel._DRAW_JS
    assert vessel.vessel_data({"t_h": []}, theme="sepia")["theme"] == "auto"


def test_web_server_entry_is_detected_as_an_asgi_app():
    from streamlit.web.server.app_discovery import discover_asgi_app

    result = discover_asgi_app(APP.with_name("server.py"))
    assert result.is_asgi_app and result.app_name == "app"


def test_page_html_tells_the_frontend_where_the_server_is():
    # Regression: opening /overview directly logged 404s for /overview/_stcore/health and
    # /overview/_stcore/host-config while Streamlit's frontend guessed the server's base path.
    import asyncio

    from ullage.web.server import BackendHintMiddleware, backend_hint

    page = b"<!DOCTYPE html><html><head><title>x</title></head><body></body></html>"

    async def inner(scope, receive, send):
        assert not any(k == b"accept-encoding" for k, _ in scope["headers"])  # asked for uncompressed
        ctype = b"text/html" if scope["path"] != "/data.json" else b"application/json"
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", ctype), (b"content-length", str(len(page)).encode())]})
        await send({"type": "http.response.body", "body": page[:20], "more_body": True})
        await send({"type": "http.response.body", "body": page[20:]})

    async def fetch(path):
        sent = []

        async def send(message):
            sent.append(message)

        scope = {"type": "http", "method": "GET", "path": path, "headers": [(b"accept-encoding", b"gzip")]}
        await BackendHintMiddleware(inner)(scope, None, send)
        body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        return dict(sent[0]["headers"]), body

    headers, body = asyncio.run(fetch("/overview"))
    assert body.startswith(b"<!DOCTYPE html><html><head>" + backend_hint())
    assert int(headers[b"content-length"]) == len(body)
    assert b'window.location.origin + "/"' in backend_hint()
    assert b'"/ullage/"' in backend_hint("ullage")
    _, other = asyncio.run(fetch("/data.json"))
    assert other == page  # only HTML pages are touched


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


def test_mixing_case_shows_feed_zone_chart():
    at = _run_page("scaleup")
    n_charts = len(at.get("plotly_chart"))
    next(s for s in at.selectbox if s.label == "Example study").set_value("verschuren_bourne3").run()
    assert not at.exception, at.exception
    assert len(at.get("plotly_chart")) == n_charts + 1  # F4/F5 chart added for a fast competing feed
