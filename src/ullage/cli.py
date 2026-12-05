"""Command-line interface: ``ullage run study.yaml``."""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from pydantic import ValidationError

app = typer.Typer(add_completion=False, help="Ullage: screen a lab recipe for scale-up failure modes.")


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


@app.command()
def run(
    study_file: Path = typer.Argument(..., exists=True, dir_okay=False, help="Study file (YAML)."),
    detail: bool = typer.Option(False, "--detail", help="Also print a per-scale table."),
    mc: int = typer.Option(0, "--mc", help="Monte Carlo samples (0 = off). Try 200.", min=0),
    seed: int | None = typer.Option(None, "--seed", help="Random seed for the Monte Carlo sample."),
    report: Path | None = typer.Option(None, "--report", dir_okay=False,
                                       help="Also write a self-contained HTML report to this file."),
) -> None:
    """Screen a study across scales and print the verdicts."""
    _utf8_stdout()
    from ullage.engine import run_study
    from ullage.report import mc_report, text_report
    from ullage.schema import Study

    try:
        study = Study.from_yaml(study_file)
    except ValidationError as exc:
        typer.echo(f"Problem in {study_file}:\n{exc}", err=True)
        raise typer.Exit(code=2) from exc
    scan = run_study(study)
    typer.echo(text_report(scan, detail=detail))
    mc_result = None
    if mc:
        from ullage.uncertainty import run_monte_carlo

        def progress(done: int, total: int) -> None:
            if done == total or done % max(1, total // 20) == 0:
                typer.echo(f"\r  Monte Carlo: {done}/{total} samples", nl=done == total, err=True)

        typer.echo("")
        mc_result = run_monte_carlo(study, samples=mc, seed=seed, progress=progress)
        typer.echo(mc_report(mc_result))
    if report is not None:
        from ullage.html_report import html_report

        report.write_text(html_report(scan, mc_result), encoding="utf-8")
        typer.echo(f"\nReport written to {report}")


@app.command()
def web(
    port: int = typer.Option(8501, help="Port for the local web server."),
    headless: bool = typer.Option(False, "--headless", help="Don't open a browser window."),
) -> None:
    """Open the Ullage web interface in your browser."""
    import subprocess

    try:
        import plotly  # noqa: F401
        import streamlit  # noqa: F401
    except ImportError as exc:
        typer.echo('The web interface needs extra packages: pip install -e ".[web]"', err=True)
        raise typer.Exit(code=1) from exc
    web_dir = Path(__file__).resolve().parent / "web"
    # server.py serves app.py with a small middleware (see its docstring).
    cmd = [sys.executable, "-m", "streamlit", "run", str(web_dir / "server.py"), "--server.port", str(port)]
    if headless:
        cmd += ["--server.headless", "true"]
    # Run from the web folder so its .streamlit/config.toml (theme, fonts) applies.
    raise typer.Exit(subprocess.call(cmd, cwd=web_dir))


@app.command()
def correlations() -> None:
    """Print every correlation with its source and valid range (Markdown)."""
    _utf8_stdout()
    from ullage import safety  # noqa: F401  (registers tmr_adiabatic)
    from ullage.correlations import registry_markdown

    typer.echo(registry_markdown())


if __name__ == "__main__":  # pragma: no cover
    app()
