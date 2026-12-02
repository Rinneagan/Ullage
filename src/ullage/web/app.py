"""Ullage web interface. Run with ``ullage web`` (or ``streamlit run src/ullage/web/app.py``)."""

from __future__ import annotations

import copy
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yaml
from pydantic import ValidationError

from ullage import safety  # noqa: F401  (registers tmr_adiabatic in the correlation registry)
from ullage.correlations import registry
from ullage.engine import ScanResult
from ullage.units import format_volume, to_celsius
from ullage.web import charts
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
from ullage.web.vessel import vessel_html

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = {p.parent.name: p for p in sorted((ROOT / "cases").glob("*/study.yaml"))}
VERDICT_ICON = {"OK": "🟢", "WARN": "🟡", "FAIL": "🔴"}

# Quick-edit fields: (label, path in the study file, help)
QUICK_EDITS = [
    ("Process temperature", ("recipe", "T_process"), "e.g. 40 °C"),
    ("MTT (boiling point / pressure limit)", ("recipe", "MTT"), "e.g. 80 °C"),
    ("Dosing time", ("recipe", "feed", "dosing_time"), "e.g. 2 h, 30 min"),
    ("Main reaction rate constant k_ref", ("recipe", "reactions", 0, "k_ref"), "e.g. 5e-3 L/mol/s"),
    ("Main reaction enthalpy ΔH", ("recipe", "reactions", 0, "dH"), "e.g. -150 kJ/mol"),
    ("T_D24 (decomposition)", ("recipe", "decomposition", "T_D24"), "e.g. 135 °C"),
    ("Lab agitator speed", ("lab", "N"), "e.g. 600 rpm"),
    ("Plant scales", ("plant", "scales"), "list, e.g. [100 L, 1 m3, 6.3 m3]"),
    ("Plant coolant (coldest)", ("plant", "vessel", "jacket", "T_coolant_min"), "e.g. 5 °C"),
    ("Plant max tip speed", ("plant", "max_tip_speed"), "e.g. 5 m/s"),
]
RULES = ["constant_P_per_V", "constant_tip_speed", "constant_N", "constant_blend_time"]
IMPELLERS = ["pitched_blade", "rushton", "hydrofoil", "retreat_curve"]

st.set_page_config(page_title="Ullage", page_icon="⚗️", layout="wide")


@st.cache_resource(max_entries=12, show_spinner=False)
def run_cached(text: str) -> ScanResult:
    return scan_from_text(text)


# --------------------------------------------------------------------------- #
# Sidebar: choose and edit a study
# --------------------------------------------------------------------------- #


def sidebar() -> str | None:
    st.sidebar.title("⚗️ Ullage")
    st.sidebar.caption("Scale-up failure screening, from lab flask to plant reactor.")
    source = st.sidebar.radio("Study", ["Example", "Upload a study file"], horizontal=True)
    if source == "Example":
        name = st.sidebar.selectbox("Example", list(EXAMPLES), format_func=lambda n: n.replace("_", " "))
        base_text = EXAMPLES[name].read_text(encoding="utf-8")
    else:
        up = st.sidebar.file_uploader("Study file (YAML)", type=["yaml", "yml"])
        if up is None:
            st.sidebar.info("Upload a study file, or switch to an example.")
            return None
        base_text = up.getvalue().decode("utf-8")
    try:
        data = yaml.safe_load(base_text)
    except yaml.YAMLError as exc:
        st.sidebar.error(f"Could not read the YAML: {exc}")
        return None

    edited = copy.deepcopy(data)
    with st.sidebar.form("edits"):
        st.markdown("**Quick edits**: units allowed, e.g. `2 h`, `-10 °C`")
        for label, path, hint in QUICK_EDITS:
            if not has_path(data, path):
                continue
            current = to_inline_yaml(get_path(data, path))
            new = st.text_input(label, value=current, help=hint, key=f"q_{'.'.join(map(str, path))}")
            if new != current:
                try:
                    set_path(edited, path, yaml.safe_load(new) if new.strip().startswith(("{", "[")) else new)
                except yaml.YAMLError:
                    st.error(f"Could not read {label!r}")
        if has_path(data, ("plant", "scaleup_rule")) or "plant" in data:
            rule = data.get("plant", {}).get("scaleup_rule", "constant_P_per_V")
            new_rule = st.selectbox("Scale-up rule", RULES, index=RULES.index(rule),
                                    format_func=lambda r: r.replace("_", " ").replace("P per V", "P/V"))
            edited.setdefault("plant", {})["scaleup_rule"] = new_rule
        if has_path(data, ("recipe",)):
            system = data["recipe"].get("system", "open")
            edited["recipe"]["system"] = st.selectbox("Vessel", ["open", "closed"], index=["open", "closed"].index(system),
                                                      help="open: boils/refluxes at MTT. closed: no cap, pressure rises.")
        if has_path(data, ("plant", "vessel", "impeller")):
            imp = data["plant"]["vessel"]["impeller"]
            edited["plant"]["vessel"]["impeller"]["type"] = st.selectbox(
                "Plant impeller", IMPELLERS, index=IMPELLERS.index(imp.get("type", "pitched_blade")),
                format_func=lambda s: s.replace("_", " "))
            c_h = st.text_input("Plant jacket heat-transfer constant C (blank = library value)",
                                value="" if imp.get("C_h") is None else str(imp["C_h"]),
                                help="Most uncertain input in the model: published values span ~0.35-1.0.")
            if c_h.strip():
                try:
                    edited["plant"]["vessel"]["impeller"]["C_h"] = float(c_h)
                except ValueError:
                    st.error("C must be a number")
            else:
                edited["plant"]["vessel"]["impeller"].pop("C_h", None)
        st.form_submit_button("Run screen", type="primary", use_container_width=True)

    with st.sidebar.expander("Full study file (YAML)"):
        text = yaml.safe_dump(edited, sort_keys=False, allow_unicode=True)
        st.code(text, language="yaml")
        st.download_button("Download this study", text, file_name="study.yaml", mime="text/yaml")
    return yaml.safe_dump(edited, sort_keys=False, allow_unicode=True)


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #


def overview(scan: ScanResult) -> None:
    study = scan.study
    plant = sorted(study.plant.scales)
    V_max = plant[-1]
    cols = st.columns(len(scan.modes))
    for col, mode in zip(cols, scan.modes):
        r = scan.at(mode.id, V_max)
        c = scan.critical[mode.id]
        value = {"lab": "Lab scale", "none": "No failure"}.get(c.status) or format_volume(c.V)
        col.metric(f"{mode.id} · {mode.title}", value,
                   help=f"Smallest vessel at which this failure mode first appears ({critical_text(scan, mode.id)})")
        col.markdown(f"{VERDICT_ICON[r.verdict]} **{r.verdict}** at {format_volume(V_max)}")
    st.plotly_chart(charts.verdict_map(scan), use_container_width=True, theme="streamlit")

    V_pick = st.select_slider("Explain the verdicts at", options=sorted(study.plant.scales),
                              value=V_max, format_func=format_volume)
    for mode in scan.modes:
        r = scan.at(mode.id, V_pick)
        st.markdown(f"{VERDICT_ICON[r.verdict]} **{mode.id} {mode.title}**: {r.explanation}")
    warnings = list(dict.fromkeys(w for series in scan.results.values() for r in series for w in r.warnings))
    if warnings:
        with st.expander(f"⚠️ {len(warnings)} model warning(s): results rest on extrapolated correlations"):
            for w in warnings:
                st.markdown(f"- {w}")


def simulator(scan: ScanResult) -> None:
    study = scan.study
    options = [study.lab.V_working, *sorted(study.plant.scales)]
    left, right = st.columns([3, 2])
    with left:
        V = st.radio("Vessel", options, index=len(options) - 1, horizontal=True,
                     format_func=lambda v: f"{format_volume(v)} {'(lab)' if v == study.lab.V_working else ''}")
    V = next(v for v in scan.volumes if abs(v - V) <= 1e-6 * V)
    ctx = scan.contexts[V]
    with right:
        verdict = worst_verdict(scan, V)
        st.markdown(f"### {VERDICT_ICON[verdict]} Worst verdict: {verdict}")
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        components.html(vessel_html(animation_frames(ctx)), height=600, scrolling=False)
    with c2:
        sim, a = ctx.sim, ctx.agitation
        m1, m2 = st.columns(2)
        m1.metric("Peak temperature", f"{to_celsius(sim.T.max()):.1f} °C",
                  delta=f"+{sim.dT_max:.1f} K over setpoint" if sim.dT_max > 0.05 else "held at setpoint",
                  delta_color="inverse")
        m2.metric("MTSR", f"{to_celsius(sim.MTSR):.0f} °C")
        m1.metric("Agitator", f"{a.N * 60:.0f} rpm", help=f"tip speed {a.tip_speed:.2f} m/s")
        m2.metric("Blend time", f"{a.blend_time:.1f} s")
        m1.metric("Power per volume", f"{a.P_per_V:.0f} W/m³")
        m2.metric("U (overall)", f"{ctx.U:.0f} W/m²K")
        m1.metric("Peak accumulation", f"{sim.X_ac_max:.0%}")
        sel = ctx.selectivity()
        m2.metric("Selectivity", "-" if sel is None else f"{sel:.3f}")
        if sim.boiled:
            st.error(f"The batch boils: up to {sim.Q_evap_peak / 1e3:.3g} kW of vapour load on the condenser.")
        for mode in scan.modes:
            r = scan.at(mode.id, V)
            st.markdown(f"{VERDICT_ICON[r.verdict]} **{mode.id}** {mode.title}")
    st.plotly_chart(charts.batch_chart(ctx), use_container_width=True, theme="streamlit")


def scaleup(scan: ScanResult) -> None:
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.heat_chart(scan), use_container_width=True, theme="streamlit")
    c2.plotly_chart(charts.mixing_chart(scan), use_container_width=True, theme="streamlit")
    acc = charts.accumulation_chart(scan)
    if acc is not None:
        c1.plotly_chart(acc, use_container_width=True, theme="streamlit")
    st.plotly_chart(charts.process_chart(scan), use_container_width=True, theme="streamlit")


def thermal(scan: ScanResult) -> None:
    st.plotly_chart(charts.safety_chart(scan), use_container_width=True, theme="streamlit")
    st.caption(
        "Stoessel criticality: classes 1–2 are low risk; class 3 relies on evaporative cooling at MTT; "
        "classes 4–5 can trigger decomposition. Source: Stoessel, Thermal Safety of Chemical Processes (2020), §3.3."
    )
    rows = []
    for V in [scan.study.lab.V_working, *sorted(scan.study.plant.scales)]:
        r = scan.at("F2", V)
        rows.append({"Vessel": format_volume(V), "Class": int(r.quantities["class"]),
                     "MTSR (°C)": round(to_celsius(r.quantities["MTSR_K"]), 1),
                     "Headroom to T_D24 (K)": round(r.quantities["td24_headroom_K"], 1),
                     "Verdict": f"{VERDICT_ICON[r.verdict]} {r.verdict}"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def data_page(scan: ScanResult, text: str) -> None:
    df = pd.DataFrame(scale_rows(scan))
    st.subheader("Every scanned vessel size")
    st.dataframe(df.drop(columns=["V_m3"]), hide_index=True, use_container_width=True)
    st.download_button("Download table (CSV)", df.to_csv(index=False), file_name="ullage_scan.csv", mime="text/csv")
    st.subheader("Correlations and how far they are verified")
    reg = pd.DataFrame([{"Correlation": c.name, "Status": c.status, "Source": c.source,
                         "Valid range": "; ".join(f"{k} {v}" for k, v in c.valid.items()) or "per impeller / -"}
                        for c in registry()])
    st.dataframe(reg, hide_index=True, use_container_width=True)
    st.caption("Status: verified = checked against the primary source; cross-checked = two open sources agree; "
               "TODO-verify = not yet confirmed. Details: docs/verification.md.")
    st.subheader("Study file used for this run")
    st.code(text, language="yaml")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #


def main() -> None:
    text = sidebar()
    if text is None:
        st.title("Ullage")
        st.write("Choose an example or upload a study file in the sidebar.")
        return
    try:
        with st.spinner("Simulating every vessel size from lab to plant…"):
            scan = run_cached(text)
    except ValidationError as exc:
        st.error("The study file has a problem:")
        st.code(str(exc))
        return
    except (ValueError, RuntimeError) as exc:
        st.error(f"Could not run this study: {exc}")
        return

    study = scan.study
    st.title(study.name)
    if study.description:
        st.caption(study.description.strip())
    st.warning("Ullage v0.1 is in development and not yet validated. Do not use it for real safety decisions.",
               icon="⚠️")
    tabs = st.tabs(["Overview", "Reactor simulator", "Scale-up charts", "Thermal safety", "Data & sources"])
    with tabs[0]:
        overview(scan)
    with tabs[1]:
        simulator(scan)
    with tabs[2]:
        scaleup(scan)
    with tabs[3]:
        thermal(scan)
    with tabs[4]:
        data_page(scan, text)


main()
