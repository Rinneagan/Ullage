"""Layout, toolbar and pages of the Ullage web interface."""

from __future__ import annotations

import copy
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Callable

import pandas as pd
import streamlit as st
import yaml
from pydantic import ValidationError

from ullage import __version__, safety  # noqa: F401  (safety registers tmr_adiabatic)
from ullage.correlations import registry
from ullage.engine import ScanResult
from ullage.html_report import html_report
from ullage.report import regions_text
from ullage.units import format_volume, to_celsius
from ullage.web import charts, guide
from ullage.web.model import (
    animation_frames,
    critical_text,
    get_path,
    has_path,
    scale_rows,
    scan_from_text,
    set_path,
    to_inline_yaml,
    worst_verdict,
)
from ullage.uncertainty import MonteCarloResult, run_monte_carlo, uncertain_inputs
from ullage.web.notation import EQUATIONS, explain
from ullage.web.equipment import build_equipment, drawn_levels, model_payload, spec_from_context, to_obj, to_stl
from ullage.web.vessel import render_vessel

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = {p.parent.name: p for p in sorted((ROOT / "cases").glob("*/study.yaml"))}
BADGE = {"OK": ("green", ":material/check_circle:"), "WARN": ("orange", ":material/warning:"),
         "FAIL": ("red", ":material/cancel:")}
TABLE_HEADERS = {  # data-table columns (tables cannot render LaTeX, so Unicode notation)
    "Diameter_m": "Tank Ø T (m)", "Impeller_D_m": "Impeller Ø D (m)", "rpm": "N (min⁻¹)", "Re": "Re",
    "P_per_V_W_m3": "P/V (W m⁻³)", "Tip_speed_m_s": "Tip speed (m s⁻¹)", "Blend_time_s": "θ₉₅ (s)",
    "U_W_m2K": "U (W m⁻² K⁻¹)", "UA_per_V_W_m3K": "UA/V (W m⁻³ K⁻¹)", "Overheat_K": "ΔT over setpoint (K)",
    "MTSR_C": "MTSR (°C)", "X_ac_max": "Peak accumulation", "Selectivity": "Selectivity S",
    "Boiled": "Boils?",
}
RULES = ["constant_P_per_V", "constant_tip_speed", "constant_N", "constant_blend_time"]
IMPELLERS = ["pitched_blade", "rushton", "hydrofoil", "retreat_curve"]

# Toolbar groups: (group, icon, [(label, path in study file, help)])
GROUPS = [
    ("Process conditions", ":material/thermostat:", [
        ("Process temperature $T_p$", ("recipe", "T_process"), "Temperature the batch is held at, e.g. 40 °C"),
        (r"$\mathrm{MTT}$", ("recipe", "MTT"), "Boiling point (open vessel) or temperature at the pressure limit (closed)"),
        ("Dosing time", ("recipe", "feed", "dosing_time"), "How long the feed is added over, e.g. 2 h or 30 min"),
    ]),
    ("Chemistry", ":material/science:", [
        (r"Rate constant $k_\mathrm{ref}$ (main reaction)", ("recipe", "reactions", 0, "k_ref"), "e.g. 5e-3 L/mol/s"),
        (r"Reaction enthalpy $\Delta H$ (main reaction)", ("recipe", "reactions", 0, "dH"), "Negative = exothermic, e.g. -150 kJ/mol"),
        ("Decomposition limit $T_{D24}$", ("recipe", "decomposition", "T_D24"), "From DSC/ARC data, e.g. 135 °C"),
    ]),
    ("Equipment and scale-up", ":material/factory:", [
        ("Lab agitator speed $N$", ("lab", "N"), "e.g. 600 rpm"),
        ("Plant vessel sizes", ("plant", "scales"), "A list, e.g. [100 L, 1 m3, 6.3 m3]"),
        (r"Coldest plant coolant $T_{c,\min}$", ("plant", "vessel", "jacket", "T_coolant_min"), "e.g. 5 °C (water) or -10 °C (brine)"),
        ("Max plant tip speed", ("plant", "max_tip_speed"), "e.g. 5 m/s"),
    ]),
]

CSS = """
<style>
.block-container { padding-top: 3.4rem; max-width: 1400px; }
/* Headline numbers share the condensed heading face (loaded by the theme) and line up in columns. */
div[data-testid="stMetricValue"] { font-family: "IBM Plex Sans Condensed", "IBM Plex Sans", sans-serif;
  font-variant-numeric: tabular-nums; letter-spacing: -.01em; }
div[data-testid="stMetricLabel"] p { font-size:.85rem; opacity:.8; }
h1, h2, h3 { letter-spacing: -.005em; }
div[data-testid="stCaptionContainer"] { max-width: 78ch; }
.ul-brand { display:flex; align-items:center; gap:.45rem; margin-right:.35rem; }
.ul-brand b { font-family:"IBM Plex Sans Condensed","IBM Plex Sans",sans-serif; font-size:1.3rem; font-weight:600;
  letter-spacing:.01em; }
.ul-brand svg { flex:none; }
.ul-brand .liq { fill:#3b7dd8; }
.ul-step { display:flex; align-items:baseline; gap:.55rem; margin-bottom:.35rem; }
.ul-step i { font-style:normal; font-family:"IBM Plex Sans Condensed","IBM Plex Sans",sans-serif; font-weight:600;
  font-size:1.6rem; line-height:1; color:#3b7dd8; }
.ul-muted { opacity:.72; font-size:.9rem; }
.ul-gauge { display:block; width:100%; height:auto; margin:.15rem 0 .35rem; color:inherit; }
.ul-gauge text { font-size:11.5px; fill:currentColor; opacity:.72; font-variant-numeric:tabular-nums; }
</style>
"""


# The mark: a vessel with the empty headspace above the liquid, which is what "ullage" means.
BRAND = (
    "<div class='ul-brand'><svg viewBox='0 0 24 24' width='24' height='24' aria-hidden='true'>"
    "<path class='liq' d='M7.2 11.5h9.6v3.6a4.8 4.8 0 0 1-9.6 0z'/>"
    "<path d='M6 4v11a6 6 0 0 0 12 0V4M4 4h16' fill='none' stroke='currentColor' stroke-width='1.7' "
    "stroke-linecap='round' stroke-linejoin='round'/></svg><b>Ullage</b></div>"
)
VERDICT_FILL = charts.VERDICT_COLOR  # the same colours as the charts


# --------------------------------------------------------------------------- #
# Shared pieces
# --------------------------------------------------------------------------- #


@st.cache_resource(show_spinner=False)
def _scan_store() -> tuple[OrderedDict, threading.Lock]:
    """Scans shared by every session, newest last."""
    return OrderedDict(), threading.Lock()


def run_cached(text: str, progress: Callable[[int, int], None] | None = None, keep: int = 12) -> ScanResult:
    """The scan of one study text; a study already run returns at once. ``progress`` hears how far a
    new scan has got. Not ``st.cache_resource`` on this function itself: Streamlit replays elements
    drawn inside a cached call, so a finished progress bar would reappear on every cache hit."""
    store, lock = _scan_store()
    with lock:
        if text in store:
            store.move_to_end(text)
            return store[text]
    scan = scan_from_text(text, progress=progress)
    with lock:
        store[text] = scan
        while len(store) > keep:
            store.popitem(last=False)
    return scan


def verdict_badge(verdict: str, suffix: str = "") -> None:
    color, icon = BADGE[verdict]
    st.badge(f"{verdict}{suffix}", color=color, icon=icon)


def scale_gauge(scan: ScanResult, mode_id: str) -> str:
    """One failure mode along the vessel sizes, lab to largest plant (log axis): the verdict at each
    scanned size, a marker at the critical scale and ticks at the plant vessels in the study."""
    import math
    from html import escape

    vols = scan.volumes
    lo, hi = math.log10(vols[0]), math.log10(vols[-1])
    span = hi - lo or 1.0
    x0, w = 3.0, 294.0

    def x(V: float) -> float:
        return x0 + (math.log10(V) - lo) / span * w

    edges = [vols[0]] + [math.sqrt(a * b) for a, b in zip(vols, vols[1:])] + [vols[-1]]
    out = []
    for i, r in enumerate(scan.results[mode_id]):
        out.append(f'<rect x="{x(edges[i]):.1f}" y="7" width="{max(x(edges[i + 1]) - x(edges[i]), 0.8):.1f}" '
                   f'height="7" fill="{VERDICT_FILL[r.verdict]}"/>')
    c = scan.critical[mode_id]
    if c.status in ("at", "lab"):
        xc = x(c.V) if c.status == "at" and c.V else x0
        out.append(f'<path d="M{xc - 4:.1f} 1h8l-4 5z" fill="currentColor"/>'
                   f'<line x1="{xc:.1f}" x2="{xc:.1f}" y1="5" y2="16" stroke="currentColor" stroke-width="1.6"/>')
    # Ticks at the lab and every plant vessel; labels from the largest down, so the largest vessel
    # (the one the badge below talks about) is always named and crowded smaller ones are skipped.
    marks = [(vols[0], "lab"), *((v, format_volume(v)) for v in sorted(scan.study.plant.scales))]
    nxt = 1e9
    labels = []
    for V, name in reversed(marks):
        xv = x(V)
        out.append(f'<line x1="{xv:.1f}" x2="{xv:.1f}" y1="15" y2="19" stroke="currentColor" stroke-opacity=".5"/>')
        if nxt - xv >= 40 or (V == vols[0] and nxt - xv >= 22):
            anchor = "start" if V == vols[0] else ("end" if xv > x0 + w - 18 else "middle")
            labels.append(f'<text x="{xv:.1f}" y="31" text-anchor="{anchor}">{escape(name)}</text>')
            nxt = xv
    out += labels
    crit = {"lab": "fails already at lab scale", "none": "no failure up to the largest vessel"}.get(
        c.status) or f"first fails at {format_volume(c.V)}"
    label = f"{mode_id}: {crit}"
    return (f'<svg class="ul-gauge" viewBox="0 0 300 35" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title>{''.join(out)}</svg>")


def page_header(title: str, subtitle: str, help_key: str | None = None) -> None:
    left, right = st.columns([5, 1.2], vertical_alignment="bottom")
    with left:
        st.header(title, anchor=False)
        st.caption(subtitle)
    if help_key:
        with right.popover("Page guide", icon=":material/help:", width="stretch",
                           help="How to read this page"):
            st.markdown("**How to read this page**")
            st.markdown(guide.PAGE_HELP[help_key])


def study_strip(scan: ScanResult) -> None:
    s = scan.study
    r = s.recipe
    with st.container(horizontal=True, gap="small"):
        st.badge(s.name, color="blue", icon=":material/description:")
        st.badge(f"{r.mode} at {to_celsius(r.T_process):.0f} °C", color="gray")
        st.badge(f"lab {format_volume(s.lab.V_working)} → plant {', '.join(format_volume(v) for v in sorted(s.plant.scales))}",
                 color="gray")
        st.badge(s.plant.scaleup_rule.replace("_", " ").replace("P per V", "P/V"), color="gray")
        st.badge("not yet validated", color="gray", icon=":material/info:")
        mc = current_mc()
        st.download_button(
            "Report", lambda: html_report(scan, mc), file_name=f"{_slug(s.name)}_report.html", mime="text/html",
            icon=":material/summarize:", type="tertiary",
            help="The whole screen as one HTML page to share or print: verdicts, critical scales, inputs, "
                 "sources" + (", and the uncertainty results" if mc else "") + ".")


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_") or "study"


def require_scan() -> ScanResult | None:
    scan = st.session_state.get("scan")
    if scan is None and st.session_state.get("scan_error"):
        st.info("The results appear here once the study runs: fix the value named above and press **Run screen**.",
                icon=":material/arrow_upward:")
    elif scan is None:
        st.info("No results yet. Choose a study with **Study** in the toolbar (or open **Start here** for a walkthrough).",
                icon=":material/arrow_back:")
    return scan


# --------------------------------------------------------------------------- #
# Toolbar
# --------------------------------------------------------------------------- #


def _group_fields(data: dict, edited: dict, group: str, fields: list, key_prefix: str) -> None:
    """The inputs of one toolbar group (rendered inside its dropdown)."""
    if group == "Process conditions" and has_path(data, ("recipe",)):
        system = data["recipe"].get("system", "open")
        edited["recipe"]["system"] = st.radio(
            "Vessel type", ["open", "closed"], index=["open", "closed"].index(system), horizontal=True,
            key=f"{key_prefix}system", help="open: boils and refluxes at MTT. closed: no cap, pressure rises.")
    for label, path, hint in fields:
        if not has_path(data, path):
            continue
        current = to_inline_yaml(get_path(data, path))
        new = st.text_input(label, value=current, help=hint, key=f"{key_prefix}{'.'.join(map(str, path))}")
        if new != current:
            try:
                set_path(edited, path, yaml.safe_load(new) if new.strip().startswith(("{", "[")) else new)
            except yaml.YAMLError:
                st.error(f"**{label}**: could not read `{new}` (check the brackets and commas). "
                         "The previous value is kept.", icon=":material/error:")
    if group == "Equipment and scale-up":
        rule = data.get("plant", {}).get("scaleup_rule", "constant_P_per_V")
        edited.setdefault("plant", {})["scaleup_rule"] = st.selectbox(
            "Scale-up rule", RULES, index=RULES.index(rule), key=f"{key_prefix}rule",
            format_func=lambda r: r.replace("_", " ").replace("P per V", "P/V"),
            help="How agitator speed is chosen in bigger vessels")
        if has_path(data, ("plant", "vessel", "impeller")):
            imp = data["plant"]["vessel"]["impeller"]
            edited["plant"]["vessel"]["impeller"]["type"] = st.selectbox(
                "Plant impeller", IMPELLERS, index=IMPELLERS.index(imp.get("type", "pitched_blade")),
                key=f"{key_prefix}impeller", format_func=lambda s: s.replace("_", " "))
            c_h = st.text_input(
                r"Jacket constant $C$ in $\mathrm{Nu} = C\,\mathrm{Re}^{2/3}\mathrm{Pr}^{1/3}$", value="" if imp.get("C_h") is None else str(imp["C_h"]),
                key=f"{key_prefix}C_h", placeholder="blank = library value",
                help="The most uncertain input: published values span about 0.35 to 1.0.")
            if c_h.strip():
                try:
                    edited["plant"]["vessel"]["impeller"]["C_h"] = float(c_h)
                except ValueError:
                    st.error(f"**Jacket constant C**: `{c_h}` is not a number, e.g. 0.5. "
                             "The library value is kept.", icon=":material/error:")
            else:
                edited["plant"]["vessel"]["impeller"].pop("C_h", None)


def _summary(edited: dict, group: str) -> str:
    """Short text shown on a toolbar button, e.g. 'semibatch · 40 °C · 2 h'."""
    try:
        if group == "Process conditions":
            r = edited["recipe"]
            parts = [str(r.get("T_process", ""))]
            if r.get("feed"):
                parts.append(f"dose {to_inline_yaml(r['feed'].get('dosing_time', ''))}")
            return ", ".join(p for p in parts if p)
        if group == "Equipment and scale-up":
            scales = edited["plant"]["scales"]
            return f"up to {scales[-1]}" if scales else ""
    except (KeyError, TypeError, IndexError):
        pass
    return ""


def toolbar() -> str | None:
    """Ribbon-style toolbar across the top: study, input groups, run and save."""
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown(BRAND, unsafe_allow_html=True)

            with st.popover("Study", icon=":material/description:", help="Choose an example or open your own study file"):
                st.markdown("**Study**")
                name = st.selectbox("Example study", list(EXAMPLES),
                                    format_func=lambda n: n.replace("_", " ").capitalize(), key="tb_example")
                up = st.file_uploader("…or open your own study file (YAML)", type=["yaml", "yml"], key="tb_upload")
                st.caption("The example is a good template: download it with **Save**, edit it, and open it here.")
            if up is not None:
                base_text, source_name = up.getvalue().decode("utf-8"), up.name
            else:
                base_text, source_name = EXAMPLES[name].read_text(encoding="utf-8"), name
            try:
                data = yaml.safe_load(base_text)
            except yaml.YAMLError as exc:
                st.error(f"Could not read the study file: {exc}")
                return None

            # Widget keys depend on the study, so switching study resets every field to its values.
            key_prefix = f"q{abs(hash(base_text)) % 10**8}_"
            edited = copy.deepcopy(data)
            with st.form("inputs", border=False, enter_to_submit=True):
                with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                    for group, icon, fields in GROUPS:
                        short = {"Process conditions": "Process", "Equipment and scale-up": "Equipment"}.get(group, group)
                        with st.popover(short, icon=icon, help=group):
                            st.markdown(f"**{group}**")
                            st.caption("Units are fine: `2 h`, `-10 °C`, `5e-3 L/mol/s`.")
                            _group_fields(data, edited, group, fields, key_prefix)
                    st.form_submit_button("Run screen", type="primary", icon=":material/play_arrow:",
                                          help="Apply your changes and re-run the screen")

            text = yaml.safe_dump(edited, sort_keys=False, allow_unicode=True)
            st.download_button("Save", text, file_name="study.yaml", mime="text/yaml",
                               icon=":material/download:", help="Download this study (with your edits) as YAML")
            summary = ", ".join(s for s in (_summary(edited, "Process conditions"),
                                             _summary(edited, "Equipment and scale-up")) if s)
            st.caption(f"{source_name.replace('_', ' ').capitalize()}{': ' + summary if summary else ''}")
    return text


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #


def page_start() -> None:
    page_header("Start here", "A two-minute guide to your first scale-up screen")
    with st.container(border=True):
        st.markdown(guide.WHAT_IT_DOES)

    st.subheader("Your first run in four steps", anchor=False)
    cols = st.columns(4)
    for i, (col, (title, text, target)) in enumerate(zip(cols, guide.STEPS), start=1):
        with col.container(border=True, height="stretch"):
            st.markdown(f"<div class='ul-step'><i>{i}</i><b>{title}</b></div>", unsafe_allow_html=True)
            st.markdown(text)
            if target != "guide" and target in PAGES:
                st.page_link(PAGES[target], label=f"Open {PAGES[target].title}", icon=":material/arrow_forward:")

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Where to find what", anchor=False)
        for page, question, what in guide.WHERE_TO_FIND:
            key = {"Overview": "overview", "Reactor simulator": "simulator", "Scale-up charts": "scaleup",
                   "Thermal safety": "thermal", "Uncertainty": "uncertainty", "Data & sources": "data"}[page]
            with st.container(border=True):
                c1, c2 = st.columns([3, 2], vertical_alignment="center")
                c1.markdown(f"**{question}**  \n<span class='ul-muted'>{what}</span>", unsafe_allow_html=True)
                with c2:
                    st.page_link(PAGES[key], label=page, icon=PAGES[key].icon)
    with right:
        st.subheader("Reading the colours", anchor=False)
        with st.container(border=True):
            for verdict, _, meaning in guide.VERDICTS:
                verdict_badge(verdict)
                st.caption(meaning)
            st.markdown("**Critical scale**: the smallest vessel where a check first fails.")
        st.subheader("Good to know", anchor=False)
        with st.container(border=True):
            for item in guide.GOOD_TO_KNOW:
                st.markdown(f"- {item}")

    st.subheader("Glossary", anchor=False)
    g1, g2 = st.columns(2)
    for i, (term, meaning) in enumerate(guide.GLOSSARY):
        with (g1 if i % 2 == 0 else g2).expander(term):
            st.markdown(meaning)
    st.caption(f"Ullage v{__version__} · screening tool in development, not yet validated")


def page_overview() -> None:
    page_header("Overview", "Which problems appear when this process is scaled up, and from what vessel size",
                "overview")
    scan = require_scan()
    if scan is None:
        return
    study_strip(scan)
    V_max = max(scan.study.plant.scales)

    cols = st.columns(len(scan.modes))
    for col, mode in zip(cols, scan.modes):
        c = scan.critical[mode.id]
        value = {"lab": "Lab scale", "none": "No failure"}.get(c.status) or format_volume(c.V)
        with col.container(border=True):
            st.markdown(f"**{mode.id} {mode.title}**")
            st.metric("First fails at", value, help=f"Critical scale: {critical_text(scan, mode.id)}")
            if c.recovers or len(c.regions) > 1:
                # Not monotonic: the first onset alone would hide that larger vessels pass again.
                st.caption(f"Not monotonic: {regions_text(c)}.")
            st.markdown(scale_gauge(scan, mode.id), unsafe_allow_html=True)
            verdict_badge(scan.at(mode.id, V_max).verdict, f" at {format_volume(V_max)}")
            mc = current_mc()
            if mc is not None and mode.id in mc.mode_ids:
                lo, _, hi = mc.critical_quantiles(mode.id)
                st.caption(f"Uncertainty: 90 % range {_crit(lo)} – {_crit(hi)} ({mc.n} samples)")

    with st.container(border=True):
        st.plotly_chart(charts.verdict_map(scan), width="stretch", theme="streamlit")

    if scan.vessel_results:
        st.subheader("Your actual vessels", anchor=False)
        st.caption("Screened with their own diameter and fill (`plant.vessels` in the study file). The critical "
                   "scales above are for geometrically similar vessels; real vessels, often part-filled, can have "
                   "less cooling area per volume.")
        mc = current_mc()
        rows = []
        for name, ctx in scan.vessel_contexts.items():
            row = {"Vessel": name, "Batch": format_volume(ctx.V), "Diameter [m]": ctx.geom.T,
                   "Liquid height [m]": ctx.geom.liquid_height(ctx.V),
                   "Area / volume [1/m]": ctx.geom.wetted_area(ctx.V) / ctx.V, "UA [W/K]": ctx.UA(ctx.V)}
            for mode in scan.modes:
                row[mode.id] = scan.vessel(mode.id, name).verdict
                if mc is not None and name in mc.vessel_names and mode.id in mc.mode_ids:
                    row[f"P({mode.id} fails)"] = f"{mc.p_fail_vessel(mode.id, name):.0%}"
            rows.append(row)
        st.dataframe(rows, hide_index=True, width="stretch", column_config={
            "Diameter [m]": st.column_config.NumberColumn(format="%.2f"),
            "Liquid height [m]": st.column_config.NumberColumn(format="%.2f"),
            "Area / volume [1/m]": st.column_config.NumberColumn(format="%.2f"),
            "UA [W/K]": st.column_config.NumberColumn(format="%.0f"),
        })

    st.subheader("Why: the verdicts explained", anchor=False)
    V_pick = st.segmented_control("Vessel", sorted(scan.study.plant.scales), default=V_max,
                                  format_func=format_volume, key="why_vessel") or V_max
    grid = st.columns(2)
    for i, mode in enumerate(scan.modes):
        r = scan.at(mode.id, V_pick)
        with grid[i % 2].container(border=True):
            st.markdown(f"**{mode.id} · {mode.title}**")
            verdict_badge(r.verdict)
            st.markdown(explain(r.explanation))
    warnings = list(dict.fromkeys(w for s in scan.results.values() for r in s for w in r.warnings))
    if warnings:
        with st.expander(f"{len(warnings)} model warning(s): some correlations are used outside their fitted range",
                         icon=":material/warning:"):
            for w in warnings:
                st.markdown(f"- {w}")


def page_simulator() -> None:
    page_header("Reactor simulator", "The batch replayed inside a 3-D model of the vessel at each scale", "simulator")
    scan = require_scan()
    if scan is None:
        return
    _simulator_body(scan)


@st.fragment
def _simulator_body(scan: ScanResult) -> None:
    """Picking another vessel reruns only this part of the page."""
    study = scan.study
    options = [study.lab.V_working, *sorted(study.plant.scales)]
    V = st.segmented_control(
        "Vessel", options, default=options[-1], key="sim_vessel",
        format_func=lambda v: f"{format_volume(v)} (lab)" if v == study.lab.V_working else format_volume(v),
    ) or options[-1]
    V = next(v for v in scan.volumes if abs(v - V) <= 1e-6 * V)
    ctx = scan.contexts[V]
    sim, a = ctx.sim, ctx.agitation

    left, right = st.columns([3, 2], gap="medium")
    with left.container(border=True):
        theme = getattr(getattr(st.context, "theme", None), "type", None)
        spec = spec_from_context(ctx, format_volume(V))
        model, obj, stl = _model3d_cached(spec)
        frames = animation_frames(ctx)
        render_vessel(frames, {**model, "level_z": drawn_levels(spec, frames["level"])}, theme=theme)
        c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="center")
        c1.caption("Open this vessel in CAD: millimetres, z up, without the liquid. In Fusion: Insert › Insert Mesh.")
        base = f"ullage_{format_volume(V).replace(' ', '_').replace('³', '3')}"
        c2.download_button("OBJ", obj, file_name=f"{base}.obj", mime="text/plain", icon=":material/download:",
                           width="stretch", help="Wavefront OBJ, one named object per part")
        c3.download_button("STL", stl, file_name=f"{base}.stl", mime="application/octet-stream",
                           icon=":material/download:", width="stretch", help="Binary STL, one mesh")
    with right:
        with st.container(border=True):
            st.markdown("**Verdicts at this size**")
            with st.container(horizontal=True, gap="small"):
                for mode in scan.modes:
                    color, icon = BADGE[scan.at(mode.id, V).verdict]
                    st.badge(f"{mode.id} {mode.title}", color=color, icon=icon)
            if sim.boiled:
                st.error(f"The batch boils: up to {sim.Q_evap_peak / 1e3:.3g} kW of vapour load on the condenser.",
                         icon=":material/local_fire_department:")
        with st.container(border=True):
            st.markdown("**How the batch ends**")
            show = {"complete": (st.success, ":material/check_circle:"),
                    "stalled": (st.warning, ":material/pause_circle:"),
                    "time_limit": (st.error, ":material/timer_off:"),
                    "runaway": (st.error, ":material/local_fire_department:")}[sim.end_reason]
            show[0](sim.status, icon=show[1])
            st.caption(f"The batch ends at {sim.target_conversion:.0%} conversion of the limiting reactant, when the "
                       f"reaction stops, or {sim.max_hold / 3600:.2g} h after dosing, whichever comes first "
                       "(set `completion` and `hold_time` in the study file).")
        with st.container(border=True):
            st.markdown("**Temperature and safety**")
            m1, m2 = st.columns(2)
            m1.metric("Peak temperature $T_{\\max}$", f"{to_celsius(sim.T.max()):.1f} °C",
                      delta=f"+{sim.dT_max:.1f} K over setpoint" if sim.dT_max > 0.05 else "held at setpoint",
                      delta_color="inverse")
            m2.metric("$\\mathrm{MTSR}$", f"{to_celsius(sim.MTSR):.0f} °C")
            m1.metric("Peak accumulation $X_{ac,\\max}$", f"{sim.X_ac_max:.0%}")
            sel = ctx.selectivity()
            m2.metric("Selectivity $S$", "-" if sel is None else f"{sel:.3f}")
        with st.container(border=True):
            st.markdown("**Equipment**")
            m1, m2 = st.columns(2)
            m1.metric("Tank diameter $T$", f"{ctx.geom.T:.2f} m")
            m2.metric("Agitator speed $N$", f"{a.N * 60:.0f} min⁻¹",
                      help=f"Tip speed πND = {a.tip_speed:.2f} m s⁻¹")
            m1.metric("Blend time $\\theta_{95}$", f"{a.blend_time:.1f} s")
            m2.metric("Overall coefficient $U$", f"{ctx.U:.0f} W m⁻² K⁻¹")
    with st.container(border=True):
        st.plotly_chart(charts.batch_chart(ctx), width="stretch", theme="streamlit")


@st.cache_data(show_spinner=False, max_entries=24)
def _model3d_cached(spec) -> tuple[dict, str, bytes]:
    """3-D meshes for the simulator drawing, plus the OBJ and STL exports of the same vessel."""
    parts = build_equipment(spec, "full")
    name = spec.label.replace(" ", "_").replace("³", "3")
    return model_payload(spec), to_obj(parts, name), to_stl(parts, name)


def page_scaleup() -> None:
    page_header("Scale-up charts", "Each check plotted against vessel size, with the critical scale marked", "scaleup")
    scan = require_scan()
    if scan is None:
        return
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.plotly_chart(charts.heat_chart(scan), width="stretch", theme="streamlit")
    with c2.container(border=True):
        st.plotly_chart(charts.mixing_chart(scan), width="stretch", theme="streamlit")
    acc = charts.accumulation_chart(scan)
    if acc is not None:
        with c1.container(border=True):
            st.plotly_chart(acc, width="stretch", theme="streamlit")
    with c2.container(border=True):
        st.plotly_chart(charts.safety_chart(scan), width="stretch", theme="streamlit")
    feed = charts.feed_zone_chart(scan)
    if feed is not None:
        with st.container(border=True):
            st.plotly_chart(feed, width="stretch", theme="streamlit")
    with st.container(border=True):
        st.plotly_chart(charts.process_chart(scan), width="stretch", theme="streamlit")


def page_thermal() -> None:
    page_header("Thermal safety", "If cooling fails at the worst moment, how hot does the batch get?", "thermal")
    scan = require_scan()
    if scan is None:
        return
    with st.container(border=True):
        st.plotly_chart(charts.safety_chart(scan), width="stretch", theme="streamlit")
    left, right = st.columns([3, 2], gap="large")
    with left.container(border=True):
        st.markdown("**Class at each vessel**")
        lines = ["| Vessel | Class | $\\mathrm{MTSR}$ (°C) | $T_{D24} - \\mathrm{MTSR}$ (K) | Verdict |",
                 "|---|:-:|--:|--:|---|"]
        for V in [scan.study.lab.V_working, *sorted(scan.study.plant.scales)]:
            r = scan.at("F2", V)
            head = r.quantities["td24_headroom_K"]
            head_txt = "∞" if head == float("inf") else f"{head:.1f}"
            color = BADGE[r.verdict][0]
            lines.append(f"| {format_volume(V)} | {int(r.quantities['class'])} | "
                         f"{to_celsius(r.quantities['MTSR_K']):.1f} | {head_txt} | :{color}-badge[{r.verdict}] |")
        st.markdown("\n".join(lines))
    with right.container(border=True):
        st.markdown("**What the classes mean**")
        st.markdown("- **1–2** ($\\mathrm{MTSR} < \\mathrm{MTT}$, $\\mathrm{MTSR} < T_{D24}$): low risk; avoid "
                    "holding the batch hot for long\n"
                    "- **3** ($\\mathrm{MTT} < \\mathrm{MTSR} < T_{D24}$): relies on boiling or venting as a barrier; "
                    "check reflux/vent capacity\n"
                    "- **4–5** ($\\mathrm{MTSR} > T_{D24}$): a decomposition can be triggered; needs reliable "
                    "technical measures")
        st.caption("Source: Stoessel, Thermal Safety of Chemical Processes, 2nd ed. (2020), §3.3.")


def page_data() -> None:
    page_header("Data & sources", "The numbers behind every result, and where the formulas come from", "data")
    scan = require_scan()
    if scan is None:
        return
    with st.container(border=True):
        st.markdown("**Every scanned vessel size**")
        df = pd.DataFrame(scale_rows(scan))
        shown = df.drop(columns=["V_m3"]).rename(columns=TABLE_HEADERS)
        number_format = {c: st.column_config.NumberColumn(c, format="%.4g") for c in shown.columns
                         if shown[c].dtype.kind == "f" and c != "Peak accumulation"}
        number_format["Peak accumulation"] = st.column_config.NumberColumn("Peak accumulation", format="percent")
        number_format["Re"] = st.column_config.NumberColumn("Re", format="%.3e")
        st.dataframe(shown, hide_index=True, width="stretch", column_config=number_format)
        st.download_button("Download table (CSV)", df.to_csv(index=False), file_name="ullage_scan.csv",
                           mime="text/csv", icon=":material/download:")
    with st.container(border=True):
        st.markdown("**Equations used**")
        st.caption("Every equation in the model, with its source. Symbols are defined under each equation.")
        groups = list(dict.fromkeys(g for g, *_ in EQUATIONS))
        for tab, group in zip(st.tabs(groups), groups):
            with tab:
                for _, title, tex, note, source in (e for e in EQUATIONS if e[0] == group):
                    st.markdown(f"**{title}**")
                    st.latex(tex)
                    st.caption(f"{note}  \nSource: {source}")
    with st.container(border=True):
        st.markdown("**Correlations and how far they are verified**")
        reg = pd.DataFrame([{"Correlation": c.name, "Status": c.status, "Source": c.source,
                             "Valid range": "; ".join(f"{k} {v}" for k, v in c.valid.items()) or "per impeller / -"}
                            for c in registry()])
        st.dataframe(reg, hide_index=True, width="stretch")
        st.caption("verified = checked against the primary source · cross-checked = two open sources agree · "
                   "TODO-verify = not yet confirmed. Full record: docs/verification.md.")
    with st.container(border=True):
        st.markdown("**Study file used for this run**")
        st.code(st.session_state.get("study_text", ""), language="yaml")


SECONDS_PER_SAMPLE = 0.45  # measured on a 4-core laptop with parallel workers; used only for the time hint


def _crit(v: float) -> str:
    return "lab" if v == 0 else ("none" if v == float("inf") else format_volume(v))


def current_mc() -> MonteCarloResult | None:
    """The stored Monte Carlo result, if it belongs to the study currently loaded."""
    stored = st.session_state.get("mc")
    if stored and stored["study_text"] == st.session_state.get("study_text"):
        return stored["result"]
    return None


def _dist_text(u) -> str:
    p = u.params
    return {
        "normal": lambda: f"normal: mean {p['mean']:.4g}, sd {p['sd']:.3g}",
        "lognormal": lambda: f"lognormal: median {p['median']:.4g}, ×/÷ {p['gsd']:.3g} (1 sd)",
        "uniform": lambda: f"uniform: {p['low']:.4g} to {p['high']:.4g}",
        "triangular": lambda: f"triangular: {p['low']:.4g}, {p['mode']:.4g}, {p['high']:.4g}",
    }[u.dist]()


def page_uncertainty() -> None:
    page_header("Uncertainty", "How sure are these answers? Monte Carlo over every uncertain input", "uncertainty")
    scan = require_scan()
    if scan is None:
        return
    study = scan.study
    inputs = uncertain_inputs(study)

    left, right = st.columns([3, 2], gap="medium")
    with left.container(border=True):
        st.markdown("**Uncertain inputs in this study**")
        lines = ["| Input | Distribution (SI units) |", "|---|---|"]
        lines += [f"| {inp.label} | {_dist_text(inp.value)} |" for inp in inputs]
        st.markdown("\n".join(lines))
        st.caption("Add uncertainty to any input in the study file, e.g. "
                   "`Ea: {dist: normal, mean: 60 kJ/mol, sd: 5 kJ/mol}`. The three correlation factors are "
                   "project defaults from the verification log; change them under `uncertainty:`.")
    with right.container(border=True):
        st.markdown("**Run the analysis**")
        n = st.select_slider("Samples", options=[50, 100, 200, 300, 500], value=100,
                             help="More samples give smoother results but take longer.")
        seed = st.number_input("Random seed", value=int(study.uncertainty.seed), step=1,
                               help="Same seed and inputs give the same results.")
        st.caption(f"Takes roughly {n * SECONDS_PER_SAMPLE / 60:.1f} min on a 4-core laptop "
                   "(the samples run in parallel).")
        run = st.button("Run uncertainty analysis", type="primary", icon=":material/casino:",
                        width="stretch")

    if run:
        bar = st.progress(0.0, text="Starting worker processes…")

        def progress(done: int, total: int) -> None:
            bar.progress(done / total, text=f"Sample {done} of {total}")

        try:
            result = run_monte_carlo(study, samples=n, seed=int(seed), progress=progress)
        except RuntimeError as exc:
            bar.empty()
            st.error(f"The Monte Carlo run failed: {exc}")
            return
        bar.empty()
        st.session_state.mc = {"study_text": st.session_state.study_text, "n": n, "seed": int(seed),
                               "result": result}

    mc = current_mc()
    if mc is None:
        st.info("Press **Run uncertainty analysis** to see ranges instead of single numbers.",
                icon=":material/casino:")
        return
    stored = st.session_state.mc
    if (stored["n"], stored["seed"]) != (n, int(seed)):
        st.caption(f"Showing the last run: {stored['n']} samples, seed {stored['seed']}. Press Run to update.")

    cols = st.columns(len(mc.mode_ids))
    for col, m in zip(cols, mc.mode_ids):
        lo, med, hi = mc.critical_quantiles(m)
        with col.container(border=True):
            st.markdown(f"**{m} · {mc.mode_titles[m]}**")
            st.metric("First fails at (median)", _crit(med))
            st.caption(f"90 % range: {_crit(lo)} – {_crit(hi)}")
            p = mc.p_ever_fails(m)
            color = "red" if p >= 0.5 else ("orange" if p > 0.05 else "green")
            st.badge(f"P(fails by {format_volume(max(study.plant.scales))}) = {p:.0%}", color=color)
            lo_p, hi_p = mc.p_interval(p)
            st.caption(f"95 % CI {lo_p:.0%}–{hi_p:.0%} from {mc.n} samples")

    with st.container(border=True):
        st.plotly_chart(charts.critical_range_chart(mc), width="stretch", theme="streamlit")
    with st.container(border=True):
        st.plotly_chart(charts.p_fail_chart(mc), width="stretch", theme="streamlit")
    with st.container(border=True):
        st.markdown("**What drives each result**")
        pick = st.segmented_control("Failure mode", mc.mode_ids, default=mc.mode_ids[0], key="sens_mode",
                                    format_func=lambda m: f"{m} {mc.mode_titles[m]}") or mc.mode_ids[0]
        st.plotly_chart(charts.sensitivity_chart(mc, pick), width="stretch", theme="streamlit")
        st.caption("$S_1$: share of the spread in the result explained by that input alone (first-order "
                   "sensitivity index). $\\rho$: rank correlation; green = raising the input raises the result, "
                   "red = lowers it.")
    if mc.failed_samples:
        with st.expander(f"{len(mc.failed_samples)} sample(s) could not be simulated and were left out"):
            for f in mc.failed_samples:
                st.markdown(f"- {f}")


PAGE_FUNCS: dict[str, tuple[Callable[[], None], str, str]] = {
    "guide": (page_start, "Start here", ":material/explore:"),
    "overview": (page_overview, "Overview", ":material/dashboard:"),
    "simulator": (page_simulator, "Reactor simulator", ":material/play_circle:"),
    "scaleup": (page_scaleup, "Scale-up charts", ":material/show_chart:"),
    "thermal": (page_thermal, "Thermal safety", ":material/local_fire_department:"),
    "uncertainty": (page_uncertainty, "Uncertainty", ":material/casino:"),
    "data": (page_data, "Data & sources", ":material/table_chart:"),
}
PAGES: dict[str, st.Page] = {}


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #


def _compute(text: str | None) -> None:
    st.session_state.scan = None
    st.session_state.study_text = text
    if text is None:
        return
    bar = None

    def progress(done: int, total: int) -> None:
        nonlocal bar
        if bar is None:
            bar = st.progress(0.0)
        bar.progress(done / total, text=f"Simulating the batch in every vessel size from lab to plant: "
                                        f"{done} of {total} checks")

    st.session_state.scan_error = False
    try:
        st.session_state.scan = run_cached(text, progress)
    except ValidationError as exc:
        st.session_state.scan_error = True
        lines = "\n".join(f"- {line}" for line in friendly_errors(exc))
        st.error(f"**This study can't run yet.** Fix the value below and press **Run screen**.\n\n{lines}",
                 icon=":material/error:")
    except (ValueError, RuntimeError) as exc:
        st.session_state.scan_error = True
        st.error(f"**The simulation stopped:** {exc}. Check the values you changed last and press **Run screen**.",
                 icon=":material/error:")
    finally:
        if bar is not None:
            bar.empty()


# Where each input lives in the toolbar, to name it the way the user sees it.
FIELD_NAMES = {".".join(map(str, path)): (label, hint) for _, _, fields in GROUPS for label, path, hint in fields}


def friendly_errors(exc: ValidationError) -> list[str]:
    """Validation errors in the toolbar's words: which input, what is wrong, an example of a good value."""
    out = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e["loc"])
        msg = str(e.get("msg", "")).removeprefix("Value error, ")
        given = e.get("input")
        label, hint = FIELD_NAMES.get(loc, (f"`{loc}` in the study file", ""))
        shown = f" (you entered `{given}`)" if isinstance(given, (str, int, float)) and str(given).strip() else ""
        out.append(f"**{label}**{shown}: {msg[0].lower() + msg[1:] if msg else 'not valid'}."
                   + (f" {hint[0].upper() + hint[1:]}." if hint else ""))
    return out


def _build_pages() -> None:
    PAGES.clear()
    for key, (func, title, icon) in PAGE_FUNCS.items():
        PAGES[key] = st.Page(func, title=title, icon=icon, url_path=key, default=key == "guide")


def main() -> None:
    st.set_page_config(page_title="Ullage", page_icon="⚗️", layout="wide", initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    _build_pages()
    nav = st.navigation(list(PAGES.values()), position="top")
    _compute(toolbar())
    if not st.session_state.get("welcomed"):
        st.session_state.welcomed = True  # once per session
        if nav.url_path != "":  # the Start here page is itself the welcome
            st.toast("New to Ullage? **Start here** (first tab) walks you through a first run.",
                     icon=":material/explore:", duration="long")
    nav.run()


def render_single_page(key: str) -> None:
    """Render one page without navigation (used by tests)."""
    st.markdown(CSS, unsafe_allow_html=True)
    _build_pages()
    _compute(toolbar())
    PAGE_FUNCS[key][0]()
