"""Plain-text report of a scale scan."""

from __future__ import annotations

from ullage.engine import CriticalScale, ScanResult
from ullage.units import format_volume, to_celsius


def _critical_text(c: CriticalScale, V_max: float) -> str:
    if c.status == "none":
        return f"none up to {format_volume(V_max)}"
    text = "fails at lab scale" if c.status == "lab" else f"{format_volume(c.V)}"
    if c.recovers or len(c.regions) > 1:
        text += f" ({regions_text(c)})"
    return text


def regions_text(c: CriticalScale) -> str:
    """Every failing interval in words, e.g. "fails 42 L to 310 L, passes above 310 L"."""
    parts = []
    for i, (lo, hi) in enumerate(c.regions):
        where = "the lab" if c.status == "lab" and i == 0 else format_volume(lo)
        parts.append(f"fails from {where} to {format_volume(hi)}" if hi is not None else f"fails from {where} up")
    if c.recovers:
        parts.append(f"passes above {format_volume(c.regions[-1][1])}")
    return ", ".join(parts)


def _table(rows: list[list[str]], header: list[str]) -> str:
    widths = [max(len(r[i]) for r in [header, *rows]) for i in range(len(header))]
    fmt = lambda r: "  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip()  # noqa: E731
    return "\n".join([fmt(header), fmt(["-" * w for w in widths]), *map(fmt, rows)])


def _crit_volume(v: float) -> str:
    if v == 0:
        return "lab"
    if v == float("inf"):
        return "none"
    return format_volume(v)


def mc_report(mc) -> str:
    """Plain-text summary of a Monte Carlo run (``ullage.uncertainty.MonteCarloResult``)."""
    study = mc.study
    plant = sorted(study.plant.scales)
    out = [
        f"Monte Carlo: {mc.n} samples, {len(mc.inputs)} uncertain inputs "
        f"(seed {mc.seed if mc.seed is not None else study.uncertainty.seed}, Latin hypercube)",
        "Uncertain inputs: " + ", ".join(i.label for i in mc.inputs),
        f"P(fail) values are estimates from {mc.n} samples: within about ±{mc.p_half_width:.0%} (95 %).",
        "",
    ]
    header = ["Failure mode", "Critical scale: median [5-95 %]", *[f"P(fail) {format_volume(V)}" for V in plant]]
    rows = []
    for m in mc.mode_ids:
        lo, med, hi = mc.critical_quantiles(m)
        rows.append([f"{m} {mc.mode_titles[m]}", f"{_crit_volume(med)} [{_crit_volume(lo)} - {_crit_volume(hi)}]",
                     *[f"{mc.p_fail_at(m, V):.0%}" for V in plant]])
    out.append(_table(rows, header))
    out.append("")
    if mc.vessel_names:
        vrows = [[f"{m} {mc.mode_titles[m]}", *[f"{mc.p_fail_vessel(m, n):.0%}" for n in mc.vessel_names]]
                 for m in mc.mode_ids]
        out.append("P(fail) in the actual vessels:")
        out.append(_table(vrows, ["Failure mode", *mc.vessel_names]))
        out.append("")
    out.append("What drives each result (S1 = share of the spread explained, rho = rank correlation):")
    for m in mc.mode_ids:
        target, sens = mc.sensitivity(m)
        top = [s for s in sens if s.s1 >= 0.05][:3] or sens[:1]
        drivers = "; ".join(f"{s.label} S1 {s.s1:.2f}, rho {s.spearman:+.2f}" for s in top)
        out.append(f"  {m} ({target}): {drivers}")
    if mc.failed_samples:
        out.append("")
        out.append(f"! {len(mc.failed_samples)} sample(s) could not be simulated and were left out.")
    return "\n".join(out)


def _vessel_section(scan: ScanResult) -> str:
    """Verdicts and geometry for the actual plant vessels (plant.vessels)."""
    names = list(scan.vessel_contexts)
    out = ["Actual vessels (own geometry; the critical scale above is for geometrically similar vessels):"]
    rows = [[f"{m.id} {m.title}", *[scan.vessel(m.id, n).verdict for n in names]] for m in scan.modes]
    out.append(_table(rows, ["Failure mode", *names]))
    out.append("")
    grows = []
    for n, ctx in scan.vessel_contexts.items():
        g, V = ctx.geom, ctx.V
        A = g.wetted_area(V)
        grows.append([n, format_volume(V), f"{g.T:.3g}", f"{g.liquid_height(V):.3g}", f"{A:.3g}", f"{A / V:.3g}",
                      f"{ctx.agitation.N * 60:.0f}", f"{ctx.U:.0f}", f"{ctx.UA(V):.3g}"])
    out.append(_table(grows, ["Vessel", "batch", "T [m]", "liquid [m]", "area [m²]", "area/V [1/m]", "rpm",
                              "U [W/m²K]", "UA [W/K]"]))
    return "\n".join(out)


def text_report(scan: ScanResult, detail: bool = False) -> str:
    study = scan.study
    recipe = study.recipe
    lab = scan.analysis.lab
    plant_scales = sorted(study.plant.scales)
    V_max = plant_scales[-1]
    iso = scan.analysis.iso
    out: list[str] = []

    out.append(f"Ullage scale-up screen: {study.name}")
    if study.description:
        out.append(study.description.strip())
    out.append("")
    out.append(
        f"Lab: {format_volume(study.lab.V_working)}, {study.lab.impeller.type.replace('_', ' ')}, "
        f"{lab.agitation.N * 60:.0f} rpm, P/V {lab.agitation.P_per_V:.3g} W/m³, "
        f"blend time {lab.agitation.blend_time:.3g} s"
    )
    out.append(
        f"Plant rule: {study.plant.scaleup_rule.replace('_', ' ')}; "
        f"{recipe.mode} at {to_celsius(recipe.T_process):.0f} °C; key reactant {iso.key}; "
        f"full adiabatic rise {iso.dT_ad:.0f} K"
    )
    out.append("")

    header = ["Failure mode", "Critical scale", *[format_volume(V) for V in plant_scales]]
    rows = []
    for mode in scan.modes:
        rows.append(
            [f"{mode.id} {mode.title}", _critical_text(scan.critical[mode.id], V_max),
             *[scan.at(mode.id, V).verdict for V in plant_scales]]
        )
    out.append(_table(rows, header))
    out.append("")
    if scan.vessel_results:
        out.append(_vessel_section(scan))
        out.append("")

    out.append(f"Why, at {format_volume(V_max)}:")
    for mode in scan.modes:
        out.append(f"  {mode.id}: {scan.at(mode.id, V_max).explanation}")

    out.append("")
    out.append("How the batch ends:")
    lab_V = study.lab.V_working
    out.append(f"  lab {format_volume(lab_V)}: {scan.contexts[lab_V].sim.status}")
    out.append(f"  plant {format_volume(V_max)}: {scan.contexts[V_max].sim.status}")

    warnings: list[str] = []
    for series in scan.results.values():
        for r in series:
            warnings.extend(r.warnings)
    for by_mode in scan.vessel_results.values():  # actual vessels can raise their own warnings
        for r in by_mode.values():
            warnings.extend(r.warnings)
    warnings = list(dict.fromkeys(warnings))
    if warnings:
        out.append("")
        out.append("Warnings:")
        out.extend(f"  ! {w}" for w in warnings)

    if detail:
        out.append("")
        out.append("Per-scale detail:")
        drows = []
        for V in scan.volumes:
            ctx = scan.contexts[V]
            a = ctx.agitation
            sel = ctx.selectivity()
            drows.append([
                format_volume(V), f"{ctx.geom.T:.3g}", f"{a.N * 60:.0f}", f"{a.Re:.3g}", f"{a.P_per_V:.3g}",
                f"{a.tip_speed:.2f}", f"{a.blend_time:.3g}", f"{ctx.U:.0f}", f"{ctx.UA(V):.3g}",
                f"{ctx.sim.dT_max:.1f}", f"{to_celsius(ctx.sim.MTSR):.0f}", f"{ctx.sim.X_ac_max:.2f}",
                "-" if sel is None else f"{sel:.3f}",
                f"{ctx.sim.t_end / 3600:.2f}", f"{ctx.sim.final_conversion:.1%}", ctx.sim.end_reason.replace("_", " "),
            ])
        out.append(_table(drows, [
            "V", "T [m]", "rpm", "Re", "P/V [W/m³]", "tip [m/s]", "blend [s]", "U [W/m²K]",
            "UA [W/K]", "overheat [K]", "MTSR [°C]", "X_ac,max", "selectivity", "end [h]", "conversion", "ended",
        ]))
    return "\n".join(out)
