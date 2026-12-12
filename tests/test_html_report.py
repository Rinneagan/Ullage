"""HTML report (``ullage run study.yaml --report out.html``)."""

from html.parser import HTMLParser

import pytest
from typer.testing import CliRunner

from conftest import EXAMPLE
from ullage.cli import app
from ullage.engine import run_study
from ullage.html_report import html_report
from ullage.units import format_volume


class _Collect(HTMLParser):
    """Text, tag balance and external references of a document."""

    VOID = {"meta", "br", "hr", "img", "input", "link", "rect", "line", "path", "circle"}

    def __init__(self):
        super().__init__()
        self.text, self.stack, self.unbalanced, self.external = [], [], [], []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("src", "href") and v and not v.startswith("#"):
                self.external.append(v)
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.unbalanced.append(tag)

    def handle_data(self, data):
        self.text.append(data)


@pytest.fixture(scope="module")
def scan():
    from ullage.schema import Study

    return run_study(Study.from_yaml(EXAMPLE))


def _parse(html: str) -> _Collect:
    p = _Collect()
    p.feed(html)
    p.close()
    return p


def test_report_is_self_contained_and_well_formed(scan):
    html = html_report(scan)
    p = _parse(html)
    assert html.startswith("<!doctype html>")
    assert p.external == []              # no scripts, stylesheets or images fetched from anywhere
    assert "<script" not in html
    assert p.unbalanced == [] and p.stack == []


def test_report_holds_every_verdict_and_critical_scale(scan):
    text = " ".join(_parse(html_report(scan)).text)
    for mode in scan.modes:
        assert f"{mode.id} {mode.title}" in text
        assert scan.at(mode.id, max(scan.study.plant.scales)).explanation in text
        c = scan.critical[mode.id]
        if c.status == "at":
            assert format_volume(c.V) in text
    # verdict map: one cell per mode and scanned size
    assert html_report(scan).count("<rect") == len(scan.modes) * len(scan.volumes)


def test_report_escapes_study_text(scan):
    old = scan.study.name
    scan.study.name = "A < B & <script>alert(1)</script>"
    try:
        html = html_report(scan)
    finally:
        scan.study.name = old
    assert "<script>" not in html
    assert "A &lt; B &amp; &lt;script&gt;" in html


def test_cli_writes_the_report(tmp_path):
    out = tmp_path / "r.html"
    res = CliRunner().invoke(app, ["run", str(EXAMPLE), "--report", str(out)])
    assert res.exit_code == 0, res.output
    assert "Report written to" in res.output
    html = out.read_text(encoding="utf-8")
    assert "Verdicts" in html and "Monte Carlo" not in html


@pytest.mark.slow
def test_cli_report_includes_the_monte_carlo(tmp_path):
    out = tmp_path / "r.html"
    res = CliRunner().invoke(app, ["run", str(EXAMPLE), "--mc", "8", "--seed", "1", "--report", str(out)])
    assert res.exit_code == 0, res.output
    html = out.read_text(encoding="utf-8")
    assert "Monte Carlo" in html and "P(fail)" in html


def test_report_says_how_to_reproduce_it(scan):
    from ullage import __version__
    from ullage.html_report import html_report, study_fingerprint

    html = html_report(scan)
    assert "Reproduce this result" in html and f"Ullage {__version__}" in html
    fp = study_fingerprint(scan.study)
    assert len(fp) == 64 and fp in html
    # Same inputs, reformatted YAML -> same fingerprint; any changed value -> a different one.
    assert study_fingerprint(scan.study.model_copy(deep=True)) == fp
    changed = scan.study.model_copy(update={"n_points": scan.study.n_points + 1})
    assert study_fingerprint(changed) != fp
