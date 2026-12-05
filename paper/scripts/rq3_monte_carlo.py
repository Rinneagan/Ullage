"""Monte Carlo runs behind paper section 3.3 (RQ3).

Runs the Monte Carlo screen for each case and saves the raw sample arrays to
``paper/results/mc_<case>.npz``, so the summary (``rq3_summary.py``) and the figures
(``figures.py``) can be regenerated without rerunning the samples.

    python paper/scripts/rq3_monte_carlo.py                 # all cases, 500 samples, seed 1
    python paper/scripts/rq3_monte_carlo.py --case bourne --samples 100
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from ullage.schema import Study
from ullage.uncertainty import run_monte_carlo

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "paper" / "results"

CASES = {
    "bourne": ROOT / "cases" / "verschuren_bourne3" / "study.yaml",
    "morton": ROOT / "cases" / "morton_y96" / "study.yaml",
    "t2": ROOT / "cases" / "t2_mcmt" / "study.yaml",
    "t2_open": ROOT / "cases" / "t2_mcmt" / "study_open_data.yaml",
}


def run_case(name: str, samples: int, seed: int) -> None:
    study = Study.from_yaml(CASES[name])
    t0 = time.perf_counter()
    last = [0.0]

    def progress(done: int, total: int) -> None:
        now = time.perf_counter()
        if now - last[0] > 60 or done == total:
            last[0] = now
            print(f"  {name}: {done}/{total} samples, {now - t0:.0f} s", flush=True)

    mc = run_monte_carlo(study, samples=samples, seed=seed, progress=progress)
    elapsed = time.perf_counter() - t0
    RESULTS.mkdir(parents=True, exist_ok=True)
    meta = {
        "case": name, "study": str(CASES[name].relative_to(ROOT)).replace("\\", "/"),
        "samples_requested": samples, "samples_ok": mc.n, "seed": seed, "seconds": round(elapsed, 1),
        "failed_samples": mc.failed_samples, "inputs": [i.label for i in mc.inputs],
        "mode_ids": mc.mode_ids, "vessel_names": mc.vessel_names,
    }
    np.savez_compressed(
        RESULTS / f"mc_{name}.npz",
        X=mc.X, volumes=np.array(mc.volumes), margins=mc.margins, verdicts=mc.verdicts,
        critical=mc.critical, vessel_margins=mc.vessel_margins, vessel_verdicts=mc.vessel_verdicts,
        meta=np.array(json.dumps(meta)),
    )
    print(f"{name}: {mc.n}/{samples} samples ok in {elapsed:.0f} s -> mc_{name}.npz", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", choices=[*CASES, "all"], default="all")
    ap.add_argument("--samples", type=int, default=500)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    for name in (CASES if args.case == "all" else [args.case]):
        run_case(name, args.samples, args.seed)


if __name__ == "__main__":
    main()
