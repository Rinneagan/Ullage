"""Self-contained HTML report of a scale scan (``ullage run study.yaml --report out.html``).

One file with no external resources: it opens offline and can be attached to an e-mail or a lab notebook.
It holds the same content as the text report (verdicts, critical scales, explanations, warnings,
per-scale detail, optional Monte Carlo) plus a verdict map over the scanned sizes.
"""

from __future__ import annotations

import hashlib
import math
import platform
from datetime import date, datetime, timezone
from html import escape
from importlib import metadata

from ullage import __version__
from ullage.engine import ScanResult
from ullage.report import _crit_volume, _critical_text
from ullage.units import format_volume, to_celsius

_CSS = """
:root { --bg:#fff; --fg:#1d232a; --muted:#5b6670; --line:#d9dee3; --ok:#2e7d4f; --warn:#b26a00; --fail:#b3261e;
        --ok-bg:#e3f3e9; --warn-bg:#fdf0d9; --fail-bg:#fbe4e2; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#15191d; --fg:#e4e8ec; --muted:#9aa5af; --line:#2e353c; --ok:#6fcf97; --warn:#f2b45a; --fail:#f28b82;
          --ok-bg:#1d3326; --warn-bg:#3a2d16; --fail-bg:#3d1f1d; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 24px 16px 48px; }
h1 { font-size: 1.5rem; margin: 0 0 4px; }
h2 { font-size: 1.1rem; margin: 32px 0 8px; border-bottom: 1px solid var(--line); padding-bottom: 4px; }
p, li { max-width: 75ch; }
.muted { color: var(--muted); }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; font-size: 0.9rem; }
th, td { border-bottom: 1px solid var(--line); padding: 4px 10px; text-align: left; vertical-align: top; }
th { font-weight: 600; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
.OK { color: var(--ok); background: var(--ok-bg); font-weight: 600; }
.WARN { color: var(--warn); background: var(--warn-bg); font-weight: 600; }
.FAIL { color: var(--fail); background: var(--fail-bg); font-weight: 600; }
svg text { fill: var(--fg); font: 12px system-ui, sans-serif; }
svg .axis { stroke: var(--muted); }
svg .crit { stroke: var(--fg); stroke-width: 2; }
footer { margin-top: 40px; font-size: 0.85rem; }
"""

_FILL = {"OK": "var(--ok)", "WARN": "var(--warn)", "FAIL": "var(--fail)"}


def _table(header: list[str], rows: list[list[str]], *, raw: bool = False, num_from: int | None = None) -> str:
    """HTML table. Cells are escaped unless ``raw``; a cell equal to a verdict gets its colour."""
    def cell(i: int, c: str) -> str:
        cls = c if c in _FILL else ("num" if num_from is not None and i >= num_from else "")
        body = c if raw else escape(c)
        return f'<td class="{cls}">{body}</td>' if cls else f"<td>{body}</td>"

    head = "".join(f"<th>{escape(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def verdict_map(scan: ScanResult) -> str:
    """Inline SVG: one row per failure mode, one cell per scanned size (log axis), coloured by verdict.
    A black tick marks the critical scale."""
    vols = scan.volumes
    lo, hi = math.log10(vols[0]), math.log10(vols[-1])
    span = hi - lo or 1.0
    left, width, row_h, top = 230, 640, 26, 10
    height = top + row_h * len(scan.modes) + 46

    def x(V: float) -> float:
        return left + (math.log10(V) - lo) / span * width

    # cell edges halfway (in log V) between scanned sizes
    edges = [vols[0]] + [math.sqrt(a * b) for a, b in zip(vols, vols[1:])] + [vols[-1]]
    parts = [f'<svg viewBox="0 0 {left + width + 20} {height}" width="100%" role="img" '
             'aria-label="Verdict of each failure mode at each scanned vessel size">']
    for j, mode in enumerate(scan.modes):
        y = top + j * row_h
        parts.append(f'<text x="{left - 8}" y="{y + row_h / 2 + 4:.1f}" text-anchor="end">'
                     f"{escape(mode.id + ' ' + mode.title)}</text>")
        for i, r in enumerate(scan.results[mode.id]):
            x0, x1 = x(edges[i]), x(edges[i + 1])
            parts.append(f'<rect x="{x0:.1f}" y="{y + 3}" width="{max(x1 - x0, 1):.1f}" height="{row_h - 6}" '
                         f'fill="{_FILL[r.verdict]}"><title>{escape(format_volume(r.V))}: {r.verdict}</title></rect>')
        c = scan.critical[mode.id]
        if c.status == "at" and c.V is not None:
            xc = x(c.V)
            parts.append(f'<line class="crit" x1="{xc:.1f}" x2="{xc:.1f}" y1="{y + 1}" y2="{y + row_h - 1}">'
                         f"<title>critical scale {escape(format_volume(c.V))}</title></line>")
    y_axis = top + row_h * len(scan.modes) + 6
    parts.append(f'<line class="axis" x1="{left}" x2="{left + width}" y1="{y_axis}" y2="{y_axis}"/>')
    ticks = [10.0**k for k in range(math.floor(lo), math.ceil(hi) + 1) if lo - 1e-9 <= k <= hi + 1e-9]
    # the end sizes get a label unless a decade label already sits close by
    ends = [V for V in (vols[0], vols[-1]) if all(abs(math.log10(V / t)) > 0.3 for t in ticks)]
    for V in sorted({*ticks, *ends}):
        parts.append(f'<line class="axis" x1="{x(V):.1f}" x2="{x(V):.1f}" y1="{y_axis}" y2="{y_axis + 5}"/>'
                     f'<text x="{x(V):.1f}" y="{y_axis + 18}" text-anchor="middle">{escape(format_volume(V))}</text>')
    parts.append(f'<text x="{left + width / 2}" y="{y_axis + 36}" text-anchor="middle">'
                 "batch volume (log scale); green OK, amber WARN, red FAIL; black tick = critical scale</text>")
    parts.append("</svg>")
    return "".join(parts)


def _mc_section(mc) -> str:
    study = mc.study
    plant = sorted(study.plant.scales)
    out = [f"<h2>Monte Carlo</h2><p>{mc.n} samples, {len(mc.inputs)} uncertain inputs "
           f"(seed {escape(str(mc.seed if mc.seed is not None else study.uncertainty.seed))}, Latin hypercube): "
           f"{escape(', '.join(i.label for i in mc.inputs))}. P(fail) values are estimates from {mc.n} samples: "
           f"within about ±{mc.p_half_width:.0%} (95 %).</p>"]
    rows = []
    for m in mc.mode_ids:
        lo, med, hi = mc.critical_quantiles(m)
        rows.append([f"{m} {mc.mode_titles[m]}", f"{_crit_volume(med)} [{_crit_volume(lo)} – {_crit_volume(hi)}]",
                     *[f"{mc.p_fail_at(m, V):.0%}" for V in plant]])
    out.append(_table(["Failure mode", "Critical scale: median [5–95 %]",
                       *[f"P(fail) {format_volume(V)}" for V in plant]], rows, num_from=2))
    if mc.vessel_names:
        vrows = [[f"{m} {mc.mode_titles[m]}", *[f"{mc.p_fail_vessel(m, n):.0%}" for n in mc.vessel_names]]
                 for m in mc.mode_ids]
        out.append("<p>P(fail) in the actual vessels:</p>")
        out.append(_table(["Failure mode", *mc.vessel_names], vrows, num_from=1))
    drows = []
    for m in mc.mode_ids:
        target, sens = mc.sensitivity(m)
        top = [s for s in sens if s.s1 >= 0.05][:3] or sens[:1]
        drows.append([m, target, "; ".join(f"{s.label}: S1 {s.s1:.2f}, rho {s.spearman:+.2f}" for s in top)])
    out.append("<p>What drives each result (S1 = share of the spread explained, rho = rank correlation):</p>")
    out.append(_table(["Mode", "Output", "Main drivers"], drows))
    if mc.failed_samples:
        out.append(f"<p>{len(mc.failed_samples)} sample(s) could not be simulated and were left out.</p>")
    return "".join(out)


def study_fingerprint(study) -> str:
    """SHA-256 of the validated study (every value in SI after parsing), so two reports can be
    checked to come from the same inputs even if the YAML was reformatted."""
    return hashlib.sha256(study.model_dump_json().encode("utf-8")).hexdigest()


def _provenance(study, mc) -> str:
    """What is needed to reproduce this report: versions, the study's fingerprint, the sample."""
    versions = [f"Ullage {__version__}", f"Python {platform.python_version()}"]
    for lib in ("numpy", "scipy", "pydantic", "pint"):
        try:
            versions.append(f"{lib} {metadata.version(lib)}")
        except metadata.PackageNotFoundError:  # pragma: no cover - all are dependencies
            pass
    rows = [
        ["Software", ", ".join(versions)],
        ["Study fingerprint (SHA-256)", study_fingerprint(study)],
        ["Vessel sizes scanned", f"{study.n_points} on a log scale, plus the lab and every plant scale"],
        ["Generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")],
    ]
    if mc is not None:
        seed = mc.seed if mc.seed is not None else study.uncertainty.seed
        rows.append(["Monte Carlo", f"{mc.n} samples (Latin hypercube), seed {seed}"])
    return "<h2>Reproduce this result</h2>" + _table(["Item", "Value"], rows)


def html_report(scan: ScanResult, mc=None) -> str:
    """The whole report as one HTML document."""
    study = scan.study
    recipe = study.recipe
    lab = scan.analysis.lab
    iso = scan.analysis.iso
    plant_scales = sorted(study.plant.scales)
    V_max = plant_scales[-1]
    a = lab.agitation

    o: list[str] = []
    o.append(f"<h1>{escape(study.name)}</h1>")
    o.append(f'<p class="muted">Ullage {escape(__version__)} scale-up screen, {date.today().isoformat()}. '
             "A screening result, not a process safety assessment.</p>")
    if study.description:
        o.append(f"<p>{escape(study.description.strip())}</p>")
    o.append("<ul>"
             f"<li>Lab: {escape(format_volume(study.lab.V_working))}, "
             f"{escape(study.lab.impeller.type.replace('_', ' '))}, {a.N * 60:.0f} rpm, "
             f"P/V {a.P_per_V:.3g} W/m³, blend time {a.blend_time:.3g} s</li>"
             f"<li>Plant rule: {escape(study.plant.scaleup_rule.replace('_', ' '))}; "
             f"{escape(recipe.mode)} at {to_celsius(recipe.T_process):.0f} °C; key reactant {escape(iso.key)}; "
             f"full adiabatic rise {iso.dT_ad:.0f} K</li></ul>")

    o.append("<h2>Verdicts</h2>")
    rows = [[f"{m.id} {m.title}", _critical_text(scan.critical[m.id], V_max),
             *[scan.at(m.id, V).verdict for V in plant_scales]] for m in scan.modes]
    o.append(_table(["Failure mode", "Critical scale", *[format_volume(V) for V in plant_scales]], rows))
    o.append(f'<div class="scroll">{verdict_map(scan)}</div>')

    if scan.vessel_results:
        names = list(scan.vessel_contexts)
        o.append("<h2>Actual vessels</h2><p>Own geometry; the critical scale above is for geometrically "
                 "similar vessels.</p>")
        o.append(_table(["Failure mode", *names],
                        [[f"{m.id} {m.title}", *[scan.vessel(m.id, n).verdict for n in names]] for m in scan.modes]))

    o.append(f"<h2>Why, at {escape(format_volume(V_max))}</h2><ul>")
    for m in scan.modes:
        r = scan.at(m.id, V_max)
        o.append(f'<li><strong>{escape(m.id)}</strong> <span class="{r.verdict}">&nbsp;{r.verdict}&nbsp;</span> '
                 f"{escape(r.explanation)}</li>")
    o.append("</ul>")

    lab_V = study.lab.V_working
    o.append("<h2>How the batch ends</h2><ul>"
             f"<li>Lab {escape(format_volume(lab_V))}: {escape(scan.contexts[lab_V].sim.status)}</li>"
             f"<li>Plant {escape(format_volume(V_max))}: {escape(scan.contexts[V_max].sim.status)}</li></ul>")

    warnings: list[str] = []
    for series in scan.results.values():
        for r in series:
            warnings.extend(r.warnings)
    for by_mode in scan.vessel_results.values():
        for r in by_mode.values():
            warnings.extend(r.warnings)
    warnings = list(dict.fromkeys(warnings))
    if warnings:
        o.append("<h2>Warnings</h2><ul>" + "".join(f"<li>{escape(w)}</li>" for w in warnings) + "</ul>")

    if mc is not None:
        o.append(_mc_section(mc))

    drows = []
    for V in scan.volumes:
        ctx = scan.contexts[V]
        ag = ctx.agitation
        sel = ctx.selectivity()
        drows.append([
            format_volume(V), f"{ctx.geom.T:.3g}", f"{ag.N * 60:.0f}", f"{ag.Re:.3g}", f"{ag.P_per_V:.3g}",
            f"{ag.tip_speed:.2f}", f"{ag.blend_time:.3g}", f"{ctx.U:.0f}", f"{ctx.UA(V):.3g}",
            f"{ctx.sim.dT_max:.1f}", f"{to_celsius(ctx.sim.MTSR):.0f}", f"{ctx.sim.X_ac_max:.2f}",
            "-" if sel is None else f"{sel:.3f}", f"{ctx.sim.t_end / 3600:.2f}", f"{ctx.sim.final_conversion:.1%}",
        ])
    o.append("<h2>Per-scale detail</h2>")
    o.append(_table(["V", "T [m]", "rpm", "Re", "P/V [W/m³]", "tip [m/s]", "blend [s]", "U [W/m²K]", "UA [W/K]",
                     "overheat [K]", "MTSR [°C]", "X_ac,max", "selectivity", "end [h]", "conversion"],
                    drows, num_from=1))
    o.append(_provenance(study, mc))
    o.append('<footer class="muted">Generated by Ullage. Correlations, sources and their verification status: '
             "<code>ullage correlations</code> and docs/verification.md.</footer>")

    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(study.name)} – Ullage</title><style>{_CSS}</style></head>"
            f"<body><main>{''.join(o)}</main></body></html>\n")
