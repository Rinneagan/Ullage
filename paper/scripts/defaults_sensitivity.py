"""How the critical scales move with the project-default limits (paper section 3.5).

The limits that are project choices rather than literature values (``Criteria`` in schema.py):
the F4 factor on circulation times (50-80 in Verschuren 2001; default 80), the F5 limits on the fall in
selectivity from the lab (default warn 1 point, fail 3 points), the F1 warning level on the heat ratio
(default 0.8; the fail level 1.0 is physical) and the F8 accumulation limits (default warn 25 %, fail 50 %).

None of these limits changes a simulation; each is a threshold on a quantity the screen already computes
at every scanned size. So each case is scanned once, and the scale at which the quantity crosses a given
threshold is found by interpolating linearly in log V between scanned sizes. At the default limits this
reproduces the engine's critical scale (found by root-finding) to within a few per cent; the script prints
both as a check.

    python paper/scripts/defaults_sensitivity.py      # writes paper/results/defaults_sensitivity.json
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from ullage.engine import run_study
from ullage.schema import Study

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "paper" / "results"

# case -> list of (mode, quantity, direction, thresholds, default, label)
# direction "above": the check fails where the quantity exceeds the threshold; "below": where it falls under.
SWEEPS = {
    "verschuren_bourne3": [
        ("F4", "feed_over_circulation", "below", [50, 60, 70, 80], 80, "F4 factor (circulation times)"),
        ("F4", "feed_over_circulation", "below", [100, 120, 140, 160], 160, "F4 warning (2 x factor)"),
        ("F5", "drop", "above", [0.02, 0.03, 0.04, 0.05], 0.03, "F5 fail limit (fall in selectivity)"),
        ("F5", "drop", "above", [0.005, 0.01, 0.015, 0.02], 0.01, "F5 warning limit"),
    ],
    "t2_mcmt": [
        ("F1", "heat_ratio", "above", [0.6, 0.7, 0.8, 0.9], 0.8, "F1 warning level (heat ratio)"),
        ("F1", "heat_ratio", "above", [1.0], 1.0, "F1 fail level (physical)"),
    ],
    "morton_y96": [
        ("F1", "heat_ratio", "above", [0.6, 0.7, 0.8, 0.9], 0.8, "F1 warning level (heat ratio)"),
        ("F1", "heat_ratio", "above", [1.0], 1.0, "F1 fail level (physical)"),
    ],
    # Hovione: no F1 sweep. The jacket is at the process temperature (25 °C), so above the lab the heat
    # ratio is infinite at every size and no threshold moves the F1 verdict.
    "hovione_ac2o": [
        ("F8", "X_ac_max", "above", [0.15, 0.2, 0.25, 0.3], 0.25, "F8 warning limit (accumulation)"),
        ("F8", "X_ac_max", "above", [0.4, 0.5, 0.6], 0.5, "F8 fail limit (accumulation)"),
    ],
}


def quantity(result, name: str) -> float:
    q = result.quantities
    if name == "drop":
        return q["selectivity_lab"] - q["selectivity"]
    return q[name]


def crossing(volumes, values, threshold: float, direction: str) -> float:
    """First volume where the quantity is past the threshold, interpolated in log V.
    0 = already past at the lab size, inf = never within the scanned range."""
    past = [(v > threshold) if direction == "above" else (v < threshold) for v in values]
    if past[0]:
        return 0.0
    for i in range(1, len(values)):
        if past[i]:
            y0, y1 = values[i - 1], values[i]
            lo, hi = math.log10(volumes[i - 1]), math.log10(volumes[i])
            if not (math.isfinite(y0) and math.isfinite(y1)) or y0 == y1:
                return volumes[i]
            return 10 ** (lo + (hi - lo) * (threshold - y0) / (y1 - y0))
    return math.inf


def clean(x):
    """JSON has no infinity: 'never fails within the scanned range' is written as the string "inf"."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [clean(v) for v in x]
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return x


def fmt(V: float) -> str:
    if V == 0:
        return "lab"
    if math.isinf(V):
        return "none"
    return f"{V * 1e3:.3g} L" if V < 1 else f"{V:.3g} m³"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    out: dict = {}
    for case, sweeps in SWEEPS.items():
        study = Study.from_yaml(ROOT / "cases" / case / "study.yaml")
        scan = run_study(study)
        V_max = max(study.plant.scales)
        print(f"\n{case} (lab {fmt(study.lab.V_working)}, scanned to {fmt(V_max)})")
        out[case] = {"lab_V": study.lab.V_working, "V_max": V_max, "engine_critical": {}, "sweeps": []}
        for mode, cs in scan.critical.items():
            V = 0.0 if cs.status == "lab" else (math.inf if cs.status == "none" else cs.V)
            out[case]["engine_critical"][mode] = V
        for mode, qname, direction, thresholds, default, label in sweeps:
            series = scan.results[mode]
            values = [quantity(r, qname) for r in series]
            rows = [{"threshold": t, "V": crossing(scan.volumes, values, t, direction)} for t in thresholds]
            out[case]["sweeps"].append({"mode": mode, "quantity": qname, "direction": direction,
                                        "default": default, "label": label, "rows": rows})
            cells = ", ".join(f"{r['threshold']:g}: {fmt(r['V'])}" for r in rows)
            print(f"  {label:40} {cells}")
            if label.endswith("(physical)") or "fail limit" in label or label.startswith("F4 factor"):
                at_default = next(r["V"] for r in rows if r["threshold"] == default)
                eng = out[case]["engine_critical"][mode]
                print(f"    check: interpolated {fmt(at_default)} vs engine critical scale {fmt(eng)}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / "defaults_sensitivity.json"
    path.write_text(json.dumps(clean(out), indent=1), encoding="utf-8")
    print(f"\nWritten {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
