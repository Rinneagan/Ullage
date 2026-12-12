"""Plain-Python helpers that turn a scan into tables and animation frames for the web UI.

Kept free of Streamlit so they can be unit-tested directly.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import yaml

from ullage.context import ScaleContext
from ullage.engine import ScanResult, run_study
from ullage.schema import Study
from ullage.units import format_volume, to_celsius

VERDICT_RANK = {"OK": 0, "WARN": 1, "FAIL": 2}


def scan_from_text(text: str, progress=None) -> ScanResult:
    return run_study(Study.model_validate(yaml.safe_load(text)), progress=progress)


def get_path(data: dict, path: tuple) -> Any:
    node: Any = data
    for key in path:
        node = node[key]
    return node


def set_path(data: dict, path: tuple, value: Any) -> None:
    node: Any = data
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value


def has_path(data: dict, path: tuple) -> bool:
    try:
        get_path(data, path)
        return True
    except (KeyError, IndexError, TypeError):
        return False


def to_inline_yaml(value: Any) -> str:
    """One-line YAML for showing a value in a text box (keeps units and distributions)."""
    if isinstance(value, str):
        return value
    return yaml.safe_dump(value, default_flow_style=True, allow_unicode=True).strip().removesuffix("...").strip()


def scale_rows(scan: ScanResult) -> list[dict[str, Any]]:
    """One row per scanned volume with the main engineering numbers and verdicts."""
    rows = []
    for V in scan.volumes:
        ctx = scan.contexts[V]
        a = ctx.agitation
        sim = ctx.sim
        row: dict[str, Any] = {
            "V_m3": V,
            "Volume": format_volume(V),
            "Vessel": "lab" if ctx.is_lab else "plant",
            "Diameter_m": ctx.geom.T,
            "Impeller_D_m": ctx.geom.D,
            "rpm": a.N * 60,
            "Re": a.Re,
            "P_per_V_W_m3": a.P_per_V,
            "Tip_speed_m_s": a.tip_speed,
            "Blend_time_s": a.blend_time,
            "U_W_m2K": ctx.U,
            "UA_per_V_W_m3K": ctx.UA(V) / V,
            "Overheat_K": sim.dT_max,
            "Boiled": sim.boiled,
            "MTSR_C": to_celsius(sim.MTSR),
            "X_ac_max": sim.X_ac_max,
            "Selectivity": ctx.selectivity(),
        }
        for mode in scan.modes:
            r = scan.results[mode.id][scan.volumes.index(V)]
            row[mode.id] = r.verdict
        rows.append(row)
    return rows


def critical_text(scan: ScanResult, mode_id: str) -> str:
    c = scan.critical[mode_id]
    if c.status == "lab":
        return "fails at lab scale"
    if c.status == "none":
        return f"none up to {format_volume(max(scan.study.plant.scales))}"
    return format_volume(c.V)


def worst_verdict(scan: ScanResult, V: float) -> str:
    verdicts = [scan.at(m.id, V).verdict for m in scan.modes]
    return max(verdicts, key=VERDICT_RANK.__getitem__)


def _finite_or_none(x: float) -> float | None:
    return None if x is None or not math.isfinite(x) else float(x)


def animation_frames(ctx: ScaleContext, n_frames: int = 240) -> dict[str, Any]:
    """Downsampled batch history plus vessel geometry, for the animated reactor drawing."""
    sim = ctx.sim
    study = ctx.study
    recipe = study.recipe
    idx = np.unique(np.linspace(0, sim.t.size - 1, min(n_frames, sim.t.size)).astype(int))
    t_dose = recipe.feed.dosing_time.nominal if recipe.feed else 0.0
    design = ctx.design
    T_j = np.where(np.isnan(sim.T_jacket), sim.T_process, sim.T_jacket)
    return {
        "t_h": (sim.t[idx] / 3600).round(4).tolist(),
        "T_C": (sim.T[idx] - 273.15).round(2).tolist(),
        "Tj_C": (T_j[idx] - 273.15).round(2).tolist(),
        "level": (sim.V[idx] / ctx.V).round(4).tolist(),
        "Qrx_kW": (sim.Q_rx[idx] / 1e3).round(4).tolist(),
        "Qcool_kW": (sim.Q_cool[idx] / 1e3).round(4).tolist(),
        "Qevap_kW": (sim.Q_evap[idx] / 1e3).round(4).tolist(),
        "Xac": sim.X_ac[idx].round(4).tolist(),
        "MTSR_C": (sim.MTSR_t[idx] - 273.15).round(2).tolist(),
        "conv": sim.conversion[idx].round(4).tolist(),
        "dosing": [bool(t <= t_dose and recipe.feed is not None) for t in sim.t[idx]],
        "meta": {
            "volume": format_volume(ctx.V),
            "is_lab": ctx.is_lab,
            "T_m": ctx.geom.T,
            "H_m": ctx.geom.T * ctx.geom.H_over_T,
            "D_m": ctx.geom.D,
            "impeller": design.impeller.type,
            "rpm": ctx.agitation.N * 60,
            "T_process_C": to_celsius(recipe.T_process),
            "MTT_C": to_celsius(recipe.MTT),
            "T_D24_C": _finite_or_none(to_celsius(ctx.analysis.T_D24)),
            "T_coolant_min_C": to_celsius(ctx.T_coolant_min),
            "t_dose_h": t_dose / 3600,
            "t_end_h": float(sim.t[-1] / 3600),
            "system": recipe.system,
            "key": sim.key,
            "limiting": sim.limiting,
            "target": sim.target_conversion,
            "end_reason": sim.end_reason,
            "status": sim.status,
            "cooling_capacity_kW": ctx.UA(ctx.V) * (recipe.T_process - ctx.T_coolant_min) / 1e3,
        },
    }
