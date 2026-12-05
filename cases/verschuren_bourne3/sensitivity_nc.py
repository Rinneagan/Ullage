"""Sensitivity of the RQ1 results to the Rushton circulation number Nc = circulation ratio x flow number.

Run from the repository root (takes a few minutes): .venv/Scripts/python cases/verschuren_bourne3/sensitivity_nc.py
Recorded in docs/verification.md, "Paper dependency audit".
"""
import importlib.util, math, sys, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("an", ROOT / "cases/verschuren_bourne3/analyse.py")
an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
base = yaml.safe_load((ROOT / "cases/verschuren_bourne3/study.yaml").read_text(encoding="utf-8"))
NQ0, RC0 = an.NQ, an.RC
for nq, rc in [(0.7, 3.0), (0.65, 3.0), (0.7, 2.0), (0.7, 4.0)]:
    an.NQ, an.RC = nq, rc
    imp = {"type": "rushton", "D_over_T": 1 / 3, "Np": 5.3, "Nc": nq * rc}
    errs, pred = [], {}
    for vessel, N, t_feed, X, _ in an.DATA:
        V, T, R, d = an.RUSHTON[vessel]; D = T / 3
        if t_feed is None:
            t_feed = (V / 20) / (an.U_CIRC * math.pi * N * D * math.pi * d**2 / 4)
        x = an.experiment(base, V, N, t_feed, an.rushton_path(R), imp, 1.0, 1 / 21)
        pred[(vessel, N)] = x; errs.append(x - X)
    rms = math.sqrt(sum(e * e for e in errs) / len(errs)); bias = sum(errs) / len(errs)
    within = sum(abs(e) <= 0.03 for e in errs)
    rises = []
    for N6 in (4.0, 6.0):
        N44 = N6 * (0.2 / 0.382) ** (2 / 3)
        V44, T44, R44, d44 = an.RUSHTON["44 L"]
        tf = (V44 / 20) / (an.U_CIRC * math.pi * N44 * T44 / 3 * math.pi * d44**2 / 4)
        p44 = an.experiment(base, V44, N44, tf, an.rushton_path(R44), imp, 1.0, 1 / 21)
        rises.append(p44 - pred[("6 L", N6)])
    print(f"Nq {nq} x ratio {rc} = Nc {nq*rc:.2f}: RMS {rms:.3f}, bias {bias:+.3f}, {within}/16 within; "
          f"rise 4 Hz {rises[0]:+.3f}, 6 Hz {rises[1]:+.3f} (measured +0.050, +0.050)", flush=True)
