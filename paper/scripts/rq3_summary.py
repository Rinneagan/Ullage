"""Summary of the saved Monte Carlo runs (paper section 3.3), with bootstrap checks on stability.

Reads ``paper/results/mc_<case>.npz`` written by ``rq3_monte_carlo.py``. For each check it prints
P(fail) at the named sizes, the median and 5-95 % range of the critical scale, the leading drivers
(first-order index S1 and rank correlation) and, to show whether the sample is large enough, a bootstrap
95 % interval on each of those percentiles and on P(fail). Writes ``paper/results/rq3_summary.json``.

    python paper/scripts/rq3_summary.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

from ullage.schema import Study
from ullage.uncertainty import VERDICT_CODE, MonteCarloResult, uncertain_inputs
from ullage.evaluators import MODES

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "paper" / "results"
GAL = 3.785411784e-3

# case -> (checks to report, named sizes in m³ for P(fail))
REPORT = {
    "bourne": (["F5", "F4", "F1"], {"43.8 L": 0.0438, "1 m³": 1.0, "10 m³": 10.0}),
    "morton": (["F1"], {"80-gal pilot": 80 * GAL, "425-gal pilot": 425 * GAL}),
    "t2": (["F1", "F2"], {"100 L": 0.1, "1 m³": 1.0, "4 m³": 4.0}),
    "t2_open": (["F1", "F2"], {"100 L": 0.1, "1 m³": 1.0, "6.5 m³": 6.5}),
}
BOOT = 2000


def load(name: str) -> MonteCarloResult:
    d = np.load(RESULTS / f"mc_{name}.npz", allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    study = Study.from_yaml(ROOT / meta["study"])
    inputs = uncertain_inputs(study)
    assert [i.label for i in inputs] == meta["inputs"], "study inputs changed since the run; rerun it"
    titles = {m.id: m.title for m in MODES}
    mc = MonteCarloResult(
        study=study, inputs=inputs, X=d["X"], volumes=list(d["volumes"]), mode_ids=meta["mode_ids"],
        mode_titles={m: titles[m] for m in meta["mode_ids"]}, margins=d["margins"], verdicts=d["verdicts"],
        critical=d["critical"], failed_samples=meta["failed_samples"], vessel_names=meta["vessel_names"],
        vessel_margins=d["vessel_margins"], vessel_verdicts=d["vessel_verdicts"],
    )
    mc.meta = meta  # type: ignore[attr-defined]
    return mc


def fmt(V: float) -> str:
    if V == 0:
        return "lab"
    if math.isinf(V):
        return "none"
    return f"{V * 1e3:.3g} L" if V < 1 else f"{V:.3g} m³"


def boot_interval(values: np.ndarray, stat, rng) -> tuple[float, float]:
    n = len(values)
    reps = [stat(values[rng.integers(0, n, n)]) for _ in range(BOOT)]
    # inverted_cdf: no interpolation, so a percentile that is "never fails" (inf) stays inf instead of nan
    return (float(np.quantile(reps, 0.025, method="inverted_cdf")),
            float(np.quantile(reps, 0.975, method="inverted_cdf")))


def pct(c: np.ndarray, q: float) -> float:
    return float(np.quantile(c, q, method="inverted_cdf"))


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return x


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rng = np.random.default_rng(0)
    out = {}
    for name, (modes, sizes) in REPORT.items():
        if not (RESULTS / f"mc_{name}.npz").exists():
            print(f"{name}: no saved run")
            continue
        mc = load(name)
        meta = mc.meta  # type: ignore[attr-defined]
        print(f"\n{name}: {mc.n} of {meta['samples_requested']} samples ok (seed {meta['seed']}, "
              f"{meta['seconds']:.0f} s)")
        out[name] = {"n": mc.n, "seconds": meta["seconds"], "failed": len(meta["failed_samples"]), "checks": {}}
        for m in modes:
            if m not in mc.mode_ids:
                continue
            i = mc._m(m)
            c = mc.critical[:, i]
            q = {p: pct(c, p) for p in (0.05, 0.5, 0.95)}
            ci = {p: boot_interval(c, lambda s, p=p: pct(s, p), rng) for p in q}
            row = {"critical": q, "critical_ci": ci, "p_ever": mc.p_ever_fails(m), "p_fail": {}}
            print(f"  {m}: critical scale median {fmt(q[0.5])} [{fmt(q[0.05])} - {fmt(q[0.95])}]; "
                  f"P(fails somewhere) {row['p_ever']:.0%}")
            print("      bootstrap 95 % of: " + "; ".join(
                f"P{int(p * 100)} {fmt(lo)}-{fmt(hi)}" for p, (lo, hi) in ci.items()))
            fails = mc.verdicts[:, i, :] == VERDICT_CODE["FAIL"]
            for label, V in sizes.items():
                j = int(np.argmin([abs(math.log(v / V)) for v in mc.volumes]))
                f = fails[:, j].astype(float)
                lo, hi = boot_interval(f, np.mean, rng)
                row["p_fail"][label] = (float(f.mean()), lo, hi)
                print(f"      P(fail) at {label:14} {f.mean():5.1%}  (bootstrap 95 %: {lo:.1%}-{hi:.1%})"
                      + ("" if math.isclose(mc.volumes[j], V, rel_tol=0.02) else f"  [nearest {fmt(mc.volumes[j])}]"))
            for vname in mc.vessel_names:
                f = (mc.vessel_verdicts[:, i, mc.vessel_names.index(vname)] == VERDICT_CODE["FAIL"]).astype(float)
                lo, hi = boot_interval(f, np.mean, rng)
                row["p_fail"][vname] = (float(f.mean()), lo, hi)
                print(f"      P(fail) in {vname:14} {f.mean():5.1%}  (bootstrap 95 %: {lo:.1%}-{hi:.1%})")
            target, sens = mc.sensitivity(m)
            row["target"] = target
            row["drivers"] = [(s.label, s.s1, s.spearman) for s in sens[:3]]
            print(f"      drivers of {target}: " + ", ".join(
                f"{s.label} S1={s.s1:.2f} rho={s.spearman:+.2f}" for s in sens[:3]))
            out[name]["checks"][m] = row
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "rq3_summary.json").write_text(json.dumps(clean(out), indent=1), encoding="utf-8")
    print("\nWritten paper/results/rq3_summary.json")


if __name__ == "__main__":
    main()
