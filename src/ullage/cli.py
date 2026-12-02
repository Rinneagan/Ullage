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
) -> None:
    """Screen a study across scales and print the verdicts."""
    _utf8_stdout()
    from ullage.engine import run_study
    from ullage.report import text_report
    from ullage.schema import Study

    try:
        study = Study.from_yaml(study_file)
    except ValidationError as exc:
        typer.echo(f"Problem in {study_file}:\n{exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(text_report(run_study(study), detail=detail))


@app.command()
def correlations() -> None:
    """Print every correlation with its source and valid range (Markdown)."""
    _utf8_stdout()
    from ullage import safety  # noqa: F401  (registers tmr_adiabatic)
    from ullage.correlations import registry_markdown

    typer.echo(registry_markdown())


if __name__ == "__main__":  # pragma: no cover
    app()
