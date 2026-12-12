"""Plotly figures for the web UI. Every chart is built from a ScanResult or one ScaleContext."""

from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ullage.context import ScaleContext
from ullage.engine import ScanResult
from ullage.units import format_volume, to_celsius

OK, WARN, FAIL = "#2e9d5b", "#e0a526", "#d64545"
VERDICT_COLOR = {"OK": OK, "WARN": WARN, "FAIL": FAIL}
INK = "#4c5a6a"
LINE = "#3b7dd8"
LINE2 = "#d9763b"
LINE3 = "#7a5bd1"
FONT = "IBM Plex Sans, Segoe UI, system-ui, sans-serif"


def _layout(fig: go.Figure, title: str, height: int = 340) -> go.Figure:
    fig.update_layout(
        font=dict(family=FONT, size=12),
        title=dict(text=title, x=0, font=dict(size=15, family=FONT)),
        height=height,
        margin=dict(l=10, r=10, t=48, b=10),
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="left", x=0),
        hovermode="x unified",
    )
    return fig


def _log_volume_axis(fig: go.Figure, scan: ScanResult, **kw) -> None:
    ticks = sorted({scan.study.lab.V_working, *scan.study.plant.scales})
    # a little room at both ends, so the end labels (lab, largest plant vessel) are never clipped
    lo, hi = math.log10(min(scan.volumes)), math.log10(max(scan.volumes))
    pad = 0.04 * (hi - lo or 1.0)
    fig.update_xaxes(
        type="log", title_text="Working volume", tickvals=ticks, ticktext=[format_volume(v) for v in ticks],
        range=[lo - pad, hi + pad], **kw
    )


def _critical_line(fig: go.Figure, scan: ScanResult, mode_id: str, **kw) -> None:
    c = scan.critical[mode_id]
    if c.status == "at":
        fig.add_vline(x=c.V, line_dash="dash", line_color=FAIL, **kw)
        fig.add_annotation(
            x=math.log10(c.V), y=0.98, yref="paper", text=f"critical {format_volume(c.V)}",
            showarrow=False, yanchor="top", xanchor="left", xshift=4, font=dict(color=FAIL, size=11), **kw,
        )


def _plant_markers(fig: go.Figure, scan: ScanResult, **kw) -> None:
    for V in scan.study.plant.scales:
        fig.add_vline(x=V, line_color="rgba(120,130,140,0.35)", line_width=1, **kw)


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #


def verdict_map(scan: ScanResult) -> go.Figure:
    """Failure modes (rows) x vessel sizes (columns), coloured OK / WARN / FAIL."""
    code = {"OK": 0, "WARN": 1, "FAIL": 2}
    z, text = [], []
    for mode in scan.modes:
        row = [code[r.verdict] for r in scan.results[mode.id]]
        z.append(row)
        text.append([r.verdict for r in scan.results[mode.id]])
    labels = [f"{m.id} {m.title}" for m in scan.modes]
    x = [format_volume(v) for v in scan.volumes]
    fig = go.Figure(
        go.Heatmap(
            z=z, x=x, y=labels, text=text, zmin=0, zmax=2, showscale=False, xgap=2, ygap=2,
            colorscale=[[0, OK], [0.33, OK], [0.34, WARN], [0.66, WARN], [0.67, FAIL], [1, FAIL]],
            hovertemplate="%{y}<br>%{x}: %{text}<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="Working volume (lab → plant)", tickangle=-45)
    return _layout(fig, "Where each failure mode appears", height=110 + 55 * len(scan.modes))


# --------------------------------------------------------------------------- #
# Scale-up physics
# --------------------------------------------------------------------------- #


def heat_chart(scan: ScanResult) -> go.Figure:
    V = scan.volumes
    ratio = [r.quantities["heat_ratio"] for r in scan.results["F1"]]
    over = [r.quantities["overheat_K"] for r in scan.results["F1"]]
    # Two panels on one shared volume axis (not two y-scales on one panel, which invites reading
    # a crossing of the curves as meaningful): the heat ratio above, its consequence below.
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.62, 0.38])
    fig.add_trace(go.Scatter(x=V, y=ratio, name="Q̇<sub>rx</sub> / UA(T<sub>p</sub> − T<sub>c,min</sub>)",
                             line=dict(color=LINE, width=3)), row=1, col=1)
    fig.add_trace(go.Scatter(x=V, y=over, name="ΔT over setpoint (K)", line=dict(color=LINE2, width=2)), row=2, col=1)
    crit = scan.study.criteria
    fig.add_hline(y=crit.heat_ratio_fail, line_color=FAIL, annotation_text="cooling limit", row=1, col=1)
    fig.add_hline(y=crit.heat_ratio_warn, line_color=WARN, line_dash="dot", annotation_text="warn", row=1, col=1)
    _log_volume_axis(fig, scan, row=2, col=1)
    lo, hi = math.log10(min(V)), math.log10(max(V))
    pad = 0.04 * (hi - lo or 1.0)
    fig.update_xaxes(type="log", range=[lo - pad, hi + pad], row=1, col=1)
    _critical_line(fig, scan, "F1")  # on both panels
    fig.update_yaxes(title_text="Heat ratio", tickformat=".0%", row=1, col=1)
    fig.update_yaxes(title_text="ΔT (K)", rangemode="tozero", row=2, col=1)
    return _layout(fig, "F1 · Heat removal: Q̇<sub>rx</sub> vs. jacket cooling UA(T<sub>p</sub> − T<sub>c,min</sub>)",
                   height=420)


def mixing_chart(scan: ScanResult) -> go.Figure:
    V = scan.volumes
    rs = scan.results["F3"]
    factor = scan.study.criteria.macromixing_factor
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=V, y=[r.quantities["t_half_s"] for r in rs], name="Reaction half-life t<sub>1/2</sub>",
                             line=dict(color=LINE2, width=3)))
    fig.add_trace(go.Scatter(x=V, y=[factor * r.quantities["blend_time_s"] for r in rs],
                             name=f"{factor:g} θ<sub>95</sub>", line=dict(color=LINE, width=3)))
    fig.add_trace(go.Scatter(x=V, y=[r.quantities["blend_time_s"] for r in rs], name="Blend time θ<sub>95</sub>",
                             line=dict(color=LINE, dash="dot")))
    _log_volume_axis(fig, scan)
    _critical_line(fig, scan, "F3")
    fig.update_yaxes(title_text="t (s)", type="log", dtick=1)  # decades only: no crowded 2 and 5 labels
    return _layout(fig, f"F3 · Macromixing: t<sub>1/2</sub> must exceed {factor:g} θ<sub>95</sub>", height=380)


def feed_zone_chart(scan: ScanResult) -> go.Figure | None:
    """F4 and F5: feed time against circulation, and feed-zone selectivity (fast competing feeds only)."""
    if "F5" not in scan.results:
        return None
    V = scan.volumes
    crit = scan.study.criteria
    f4, f5 = scan.results["F4"], scan.results["F5"]
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.14, subplot_titles=(
        "F5 · Feed-zone selectivity S", "F4 · Feed time / circulation time",
    ))
    fig.add_trace(go.Scatter(x=V, y=[r.quantities["selectivity"] for r in f5], name="S, feed zone (E-model)",
                             mode="lines+markers", line=dict(color=MODE_COLORS["F5"], width=3),
                             marker=dict(color=[VERDICT_COLOR[r.verdict] for r in f5], size=8)), 1, 1)
    S_lab = f5[0].quantities["selectivity_lab"]
    if math.isfinite(S_lab):
        fig.add_hline(y=S_lab - crit.selectivity_drop_fail, line_color=FAIL, annotation_text="fail", row=1, col=1)
        fig.add_hline(y=S_lab - crit.selectivity_drop_warn, line_color=WARN, line_dash="dot",
                      annotation_text="warn", row=1, col=1)
    fig.add_trace(go.Scatter(x=V, y=[r.quantities["feed_over_circulation"] for r in f4],
                             name="t<sub>feed</sub> / t<sub>c</sub>", mode="lines+markers",
                             line=dict(color=MODE_COLORS["F4"], width=3),
                             marker=dict(color=[VERDICT_COLOR[r.verdict] for r in f4], size=8)), 1, 2)
    fig.add_hline(y=crit.mesomixing_factor, line_color=FAIL, annotation_text="fail", row=1, col=2)
    fig.add_hline(y=2 * crit.mesomixing_factor, line_color=WARN, line_dash="dot", annotation_text="warn", row=1, col=2)
    ticks = sorted({scan.study.lab.V_working, *scan.study.plant.scales})
    for col in (1, 2):
        fig.update_xaxes(type="log", title_text="Working volume", tickvals=ticks,
                         ticktext=[format_volume(v) for v in ticks], row=1, col=col)
    fig.update_yaxes(tickformat=".1%", row=1, col=1)
    fig.update_yaxes(type="log", row=1, col=2)
    return _layout(fig, "Feed-zone mixing (fast reactions with a competing feed)", height=380)


def safety_chart(scan: ScanResult) -> go.Figure:
    V = scan.volumes
    rs = scan.results["F2"]
    recipe = scan.study.recipe
    fig = go.Figure()
    T_D24 = scan.analysis.T_D24
    top = max(to_celsius(r.quantities["MTSR_K"]) for r in rs)
    if math.isfinite(T_D24):
        fig.add_hline(y=to_celsius(T_D24), line_color=FAIL, annotation_text="T<sub>D24</sub> (decomposition)")
        top = max(top, to_celsius(T_D24))
    fig.add_hline(y=to_celsius(recipe.MTT), line_color=WARN, annotation_text="MTT (boiling / pressure limit)")
    fig.add_hline(y=to_celsius(recipe.T_process), line_color=OK, line_dash="dot", annotation_text="T<sub>p</sub> (process)")
    fig.add_trace(go.Scatter(
        x=V, y=[to_celsius(r.quantities["MTSR_K"]) for r in rs], name="MTSR",
        mode="lines+markers", line=dict(color=LINE3, width=3),
        marker=dict(color=[VERDICT_COLOR[r.verdict] for r in rs], size=9),
        text=[f"class {int(r.quantities['class'])}" for r in rs], hovertemplate="MTSR %{y:.0f} °C, %{text}",
    ))
    _log_volume_axis(fig, scan)
    _critical_line(fig, scan, "F2")
    fig.update_yaxes(title_text="T (°C)", range=[to_celsius(recipe.T_process) - 10, max(top, to_celsius(recipe.MTT)) + 15])
    return _layout(fig, "F2 · Thermal runaway: MTSR vs. MTT and T<sub>D24</sub> (Stoessel)", height=380)


def accumulation_chart(scan: ScanResult) -> go.Figure | None:
    if "F8" not in scan.results:
        return None
    V = scan.volumes
    crit = scan.study.criteria
    fig = go.Figure(go.Scatter(x=V, y=[r.quantities["X_ac_max"] for r in scan.results["F8"]],
                               name="X<sub>ac,max</sub>", line=dict(color=LINE3, width=3)))
    fig.add_hline(y=crit.accumulation_fail, line_color=FAIL, annotation_text="fail")
    fig.add_hline(y=crit.accumulation_warn, line_color=WARN, line_dash="dot", annotation_text="warn")
    _log_volume_axis(fig, scan)
    fig.update_yaxes(title_text="X<sub>ac,max</sub> (unreacted dosed reactant)", tickformat=".0%", rangemode="tozero")
    return _layout(fig, "F8 · Feed accumulation X<sub>ac,max</sub> (semibatch)")


def process_chart(scan: ScanResult) -> go.Figure:
    """How the vessel and agitation change with scale."""
    V = scan.volumes
    ctxs = [scan.contexts[v] for v in V]
    sel = [c.selectivity() for c in ctxs]
    fig = make_subplots(rows=2, cols=2, subplot_titles=(
        "Agitator speed N (min<sup>−1</sup>)", "Power per volume P/V (W m<sup>−3</sup>)",
        "Cooling capacity per volume UA/V (W m<sup>−3</sup> K<sup>−1</sup>)", "Selectivity S",
    ), vertical_spacing=0.18, horizontal_spacing=0.1)
    fig.add_trace(go.Scatter(x=V, y=[c.agitation.N * 60 for c in ctxs], line=dict(color=LINE, width=3), name="rpm"), 1, 1)
    fig.add_trace(go.Scatter(x=V, y=[c.agitation.P_per_V for c in ctxs], line=dict(color=LINE2, width=3), name="P/V"), 1, 2)
    fig.add_trace(go.Scatter(x=V, y=[c.UA(v) / v for c, v in zip(ctxs, V)], line=dict(color=LINE3, width=3), name="UA/V"), 2, 1)
    fig.add_trace(go.Scatter(x=V, y=sel, line=dict(color=OK, width=3), name="selectivity"), 2, 2)
    for r in (1, 2):
        for c in (1, 2):
            fig.update_xaxes(type="log", row=r, col=c)
    fig.update_yaxes(type="log", row=2, col=1)
    fig.update_layout(showlegend=False)
    return _layout(fig, "What changes as the reactor gets bigger", height=560)


# --------------------------------------------------------------------------- #
# Batch history at one scale
# --------------------------------------------------------------------------- #


def batch_chart(ctx: ScaleContext) -> go.Figure:
    sim = ctx.sim
    recipe = ctx.study.recipe
    t = sim.t / 3600
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.07, subplot_titles=(
        "Temperatures T (°C)", "Heat flows Q̇ (kW)", "Accumulation X<sub>ac</sub> and conversion",
    ))
    fig.add_trace(go.Scatter(x=t, y=sim.T - 273.15, name="Batch T", line=dict(color=LINE2, width=3)), 1, 1)
    if not np.all(np.isnan(sim.T_jacket)):
        fig.add_trace(go.Scatter(x=t, y=sim.T_jacket - 273.15, name="Jacket T<sub>j</sub>", line=dict(color=LINE)), 1, 1)
    fig.add_trace(go.Scatter(x=t, y=sim.MTSR_t - 273.15, name="MTSR(t): if cooling failed now",
                             line=dict(color=LINE3, dash="dot")), 1, 1)
    fig.add_hline(y=to_celsius(recipe.MTT), line_color=WARN, line_dash="dash", row=1, col=1)
    if math.isfinite(ctx.analysis.T_D24):
        fig.add_hline(y=to_celsius(ctx.analysis.T_D24), line_color=FAIL, line_dash="dash", row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=sim.Q_rx / 1e3, name="Q̇<sub>rx</sub> reaction", line=dict(color=FAIL, width=3)), 2, 1)
    fig.add_trace(go.Scatter(x=t, y=sim.Q_cool / 1e3, name="Q̇<sub>cool</sub> jacket", line=dict(color=LINE, width=2)), 2, 1)
    if sim.boiled:
        fig.add_trace(go.Scatter(x=t, y=sim.Q_evap / 1e3, name="Q̇<sub>evap</sub> boil-off", line=dict(color=WARN, width=2)), 2, 1)
    fig.add_trace(go.Scatter(x=t, y=sim.X_ac, name="X<sub>ac</sub>", line=dict(color=LINE3, width=3)), 3, 1)
    fig.add_trace(go.Scatter(x=t, y=sim.conversion, name=f"Conversion of {sim.limiting}",
                             line=dict(color=OK, width=2, dash="dot")), 3, 1)
    fig.add_hline(y=sim.target_conversion, line_color=OK, line_dash="dash", line_width=1, row=3, col=1)
    end_color = {"complete": OK, "stalled": WARN, "time_limit": FAIL, "runaway": FAIL}[sim.end_reason]
    end_text = {"complete": "complete", "stalled": "stalled", "time_limit": "time limit", "runaway": "runaway"}[sim.end_reason]
    for row in (1, 2, 3):
        fig.add_vline(x=sim.t_end / 3600, line_color=end_color, line_dash="dash", row=row, col=1)
    fig.add_annotation(x=sim.t_end / 3600, y=1.02, xref="x3", yref="y3", text=f"batch end: {end_text}",
                       showarrow=False, xanchor="right", font=dict(color=end_color, size=11))
    fig.update_yaxes(tickformat=".0%", row=3, col=1)
    fig.update_xaxes(title_text="t (h)", row=3, col=1)
    _layout(fig, f"Batch history in the {format_volume(ctx.V)} vessel", height=720)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.08, xanchor="left", x=0),
                      margin=dict(l=10, r=10, t=60, b=10))
    return fig


# --------------------------------------------------------------------------- #
# Monte Carlo uncertainty
# --------------------------------------------------------------------------- #

MODE_COLORS = {"F1": FAIL, "F2": LINE3, "F3": LINE, "F4": LINE2, "F5": "#b3478f", "F6": "#1f9e9e",
               "F7": "#8c6d3f", "F8": WARN, "F9": "#5a8f29"}


def p_fail_chart(mc) -> go.Figure:
    """Probability of FAIL against vessel size, one line per failure mode."""
    fig = go.Figure()
    for m in mc.mode_ids:
        fig.add_trace(go.Scatter(x=mc.volumes, y=mc.p_fail(m), name=f"{m} {mc.mode_titles[m]}",
                                 mode="lines+markers", line=dict(color=MODE_COLORS.get(m, INK), width=3),
                                 hovertemplate="%{y:.0%}"))
    for V in mc.study.plant.scales:
        fig.add_vline(x=V, line_color="rgba(120,130,140,0.35)", line_width=1)
    ticks = sorted({mc.study.lab.V_working, *mc.study.plant.scales})
    fig.update_xaxes(type="log", title_text="Working volume", tickvals=ticks, ticktext=[format_volume(v) for v in ticks])
    fig.update_yaxes(title_text="P(fail)", tickformat=".0%", range=[-0.03, 1.03])
    return _layout(fig, f"Probability of failure vs. vessel size ({mc.n} samples)", height=400)


def critical_range_chart(mc) -> go.Figure:
    """Median critical scale with its 5-95 % range, per failure mode (log axis)."""
    V_lab, V_max = mc.study.lab.V_working, max(mc.study.plant.scales)
    lo_cap, hi_cap = V_lab / 1.5, V_max * 2.0
    clip = lambda v: lo_cap if v == 0 else (hi_cap if v == float("inf") else v)  # noqa: E731
    fig = go.Figure()
    labels = [f"{m} {mc.mode_titles[m]}" for m in mc.mode_ids]
    for m, label in zip(mc.mode_ids, labels):
        lo, med, hi = mc.critical_quantiles(m)
        color = MODE_COLORS.get(m, INK)
        text = ("no failure up to " + format_volume(V_max)) if med == float("inf") else (
            "fails at lab" if med == 0 else f"{format_volume(med)} [{format_volume(clip(lo))} – {format_volume(clip(hi))}]")
        fig.add_trace(go.Scatter(x=[clip(lo), clip(hi)], y=[label, label], mode="lines",
                                 line=dict(color=color, width=10), opacity=0.35, showlegend=False, hoverinfo="skip"))
        position = "middle left" if med == float("inf") else ("middle right" if med == 0 else "top center")
        fig.add_trace(go.Scatter(x=[clip(med)], y=[label], mode="markers+text", text=[text], textposition=position,
                                 marker=dict(color=color, size=14, symbol="diamond"), showlegend=False,
                                 hovertemplate=text + "<extra></extra>"))
    for V in mc.study.plant.scales:
        fig.add_vline(x=V, line_color="rgba(120,130,140,0.35)", line_width=1)
    fig.add_vrect(x0=V_max, x1=hi_cap, fillcolor="rgba(46,157,91,0.08)", line_width=0,
                  annotation_text="no failure", annotation_position="top left")
    ticks = sorted({V_lab, *mc.study.plant.scales})
    fig.update_xaxes(type="log", title_text="Critical scale (median ◆, 5–95 % bar)", tickvals=ticks,
                     ticktext=[format_volume(v) for v in ticks], range=[math.log10(lo_cap), math.log10(hi_cap)])
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(hovermode="closest")
    return _layout(fig, "Critical scale with uncertainty", height=120 + 70 * len(mc.mode_ids))


def sensitivity_chart(mc, mode_id: str) -> go.Figure:
    """Share of the spread explained by each input (S1), coloured by direction of effect."""
    target, sens = mc.sensitivity(mode_id)
    sens = sorted(sens, key=lambda s: s.s1)
    colors = [OK if s.spearman >= 0 else FAIL for s in sens]
    fig = go.Figure(go.Bar(
        x=[s.s1 for s in sens], y=[s.label for s in sens], orientation="h", marker_color=colors,
        text=[f"S<sub>1</sub> {s.s1:.2f} · ρ {s.spearman:+.2f}" for s in sens], textposition="outside",
        hovertemplate="%{y}: %{text}<extra></extra>",
    ))
    fig.update_xaxes(title_text="S<sub>1</sub> = share of the spread explained", range=[0, 1.15], tickformat=".0%")
    fig.update_layout(hovermode="closest")
    return _layout(fig, f"{mode_id} {mc.mode_titles[mode_id]}: what drives the {target}",
                   height=120 + 45 * len(sens))
