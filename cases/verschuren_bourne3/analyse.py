"""Validation of the F5 micromixing model against measured selectivities. Run from the repository root:

    .venv/Scripts/python cases/verschuren_bourne3/analyse.py

Third Bourne reaction (NaOH fed into HCl + ethyl chloroacetate), measured by Verschuren (2001) in
  * geometrically similar Rushton-stirred vessels of 6, 19 and 44 L, and
  * a 6 L glass-lined vessel with a Pfaudler retreat-curve impeller and a beavertail baffle.
Measured ethanol yields X_EtOH (ethanol / initial ECA = 1 - selectivity) were read from the thesis
figures by locating the marker centres in the images (SOURCE.md); reading error about ±0.005.

Prints:
  1. The Rushton flow-map path (regions and their durations in circulation times).
  2. Predicted vs measured X_EtOH for every experiment: Ullage with the feed path through flow map 3
     and flow map 2, and with the vessel-mean dissipation everywhere (flow map 1); the 6 -> 44 L
     pairs at constant P/V; the Pfaudler vessel.
  3. The scale-up scenario in study.yaml (6 L lab at 4 Hz, constant P/V to 10 m³).
"""

from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import yaml

from ullage.context import Analysis
from ullage.engine import run_study
from ullage.report import text_report
from ullage.schema import Study

HERE = Path(__file__).resolve().parent

# Verschuren (2001) ch. 2: Rushton turbine, D = T/3 at half height, H = T, four baffles.
NQ, RC = 0.7, 3.0            # flow number, circulation ratio [V01 p.18]
EPS_BULK, EPS_STIRRER, EPS_WALL = 0.13, 7.3, 0.63   # flow map 2, x mean dissipation [V01 Eqs. 15-17]
FEED_DEPTH = 0.2             # feed pipe outlet 0.2T below the liquid surface [V01 Fig. 1]
U_CIRC = 0.15                # mean velocity from feed point to impeller region, x tip speed [V01 p.23]
STIRRER_R, STIRRER_H = 0.325, 0.2   # impeller region: radius 0.65T/2, height 0.2T [V01 Fig. 3, Eq. 20]

# (vessel volume m³, T m, feed pipe radius R/T, feed pipe diameter m)
RUSHTON = {"6 L": (math.pi / 4 * 0.2**3, 0.2, 0.2, 0.005),
           "19 L": (math.pi / 4 * 0.288**3, 0.288, 0.3, 0.008),
           "44 L": (math.pi / 4 * 0.382**3, 0.382, 0.2, 0.010)}

# Measured X_EtOH, read from the figures. Rushton: feed velocity = local circulation velocity
# (0.15 v_tip) except 19 L, where the feed time is given. Pfaudler: values independent of feed time.
DATA = [
    # vessel, N (Hz), t_feed (s) or None (feed at circulation velocity), X_EtOH, figure
    ("6 L", 1.5, None, 0.190, "V01 Fig. 2-5"), ("6 L", 1.5, None, 0.178, "V01 Fig. 2-5"),
    ("6 L", 2.5, None, 0.138, "V01 Fig. 2-5"), ("6 L", 4.0, None, 0.111, "V01 Fig. 2-5"),
    ("6 L", 6.0, None, 0.102, "V01 Fig. 2-5"), ("6 L", 8.0, None, 0.096, "V01 Fig. 2-5"),
    ("6 L", 9.0, None, 0.089, "V01 Fig. 2-5"),
    ("19 L", 1.5, 157.0, 0.268, "V01 Fig. 2-7"), ("19 L", 1.5, 248.0, 0.232, "V01 Fig. 2-7"),
    ("19 L", 4.0, 151.0, 0.180, "V01 Fig. 2-7"), ("19 L", 4.0, 247.0, 0.162, "V01 Fig. 2-7"),
    ("44 L", 1.14, None, 0.190, "V01 Fig. 2-8"), ("44 L", 1.5, None, 0.176, "V01 Fig. 2-8"),
    ("44 L", 3.0, None, 0.156, "V01 Fig. 2-8"), ("44 L", 4.5, None, 0.150, "V01 Fig. 2-8"),
    ("44 L", 6.0, None, 0.132, "V01 Fig. 2-8"),
]
# Pfaudler, 6 L [V01 ch. 6]: T = H = 0.2 m, D = 0.12 m, 5.74 L + 1/20 feed, Po 0.64, Nc 0.4.
PFAUDLER_DATA = [(1.12, 0.219), (1.12, 0.230), (2.97, 0.139), (2.97, 0.151), (6.67, 0.071)]
PFAUDLER_THESIS_MODEL = {1.12: 0.27, 2.97: 0.152, 6.67: 0.071}  # Verschuren's own E-model curve, read
YAML_PIECES = 4  # radial steps of the impeller region in study.yaml (12 in the validation below)
EXPERIMENTAL_ERROR = 0.03  # mass balance closes within 2-4 % of the initial ester [J15 p.179]


def stirrer_eps_ratio(x: float) -> float:
    """Flow map 3: dissipation in the impeller region / mean, at radius r = x·T [V01 Eq. 18]."""
    return 1.0 / (0.414 - 3.462 * x + 8.233 * x**2)


def rushton_path(R_over_T: float, flow_map: int = 3, pieces: int = 12) -> list[list[float]]:
    """Fed element's path through Verschuren's flow map 2 or 3, durations in circulation times.

    Flow map 2 gives the impeller region one dissipation (7.3 x mean); flow map 3 the radial
    profile of Eq. 18, split here into ``pieces`` radial steps. Each step gets the ratio whose
    square root is the time-average of sqrt(ratio), since the engulfment rate goes as sqrt(eps).
    Under geometric similarity every duration scales as 1/N, like the circulation time, so the
    path in circulation times is the same at every size."""
    T, N = 1.0, 1.0
    D = T / 3
    V = math.pi / 4 * T**3
    Qc = RC * NQ * N * D**3                                   # circulating flow [V01 Eqs. 11-12]
    t_c = V / Qc
    dz = (1 - FEED_DEPTH - 0.5 - STIRRER_H / 2) * T           # feed point to top of impeller region
    t_bulk = dz / (U_CIRC * math.pi * N * D)
    # radial flow through the impeller region, v = Qc / (0.2T·2πr), from r = R to 0.325T [V01 Eqs. 19-20]
    def t_stirrer(r1: float, r2: float) -> float:
        return STIRRER_H * T * 2 * math.pi / Qc * ((r2 * T) ** 2 - (r1 * T) ** 2) / 2

    path = [[EPS_BULK, round(t_bulk / t_c, 5)]]
    if flow_map == 2:
        path.append([EPS_STIRRER, round(t_stirrer(R_over_T, STIRRER_R) / t_c, 5)])
    else:
        edges = [R_over_T + (STIRRER_R - R_over_T) * i / pieces for i in range(pieces + 1)]
        for r1, r2 in zip(edges, edges[1:]):
            xs = [r1 + (r2 - r1) * (j + 0.5) / 50 for j in range(50)]  # time weight ∝ r dr
            root = sum(x * math.sqrt(stirrer_eps_ratio(x)) for x in xs) / sum(xs)
            path.append([round(root**2, 3), round(t_stirrer(r1, r2) / t_c, 5)])
    path.append([EPS_WALL, 1.0])
    return path


def experiment(base: dict, V: float, N: float, t_feed: float, path, impeller: dict, H_over_T: float,
               volume_fraction: float) -> float:
    """X_EtOH for one experiment, run as the lab vessel of a one-off study."""
    d = copy.deepcopy(base)
    d["recipe"]["feed"]["dosing_time"] = f"{t_feed} s"
    d["recipe"]["feed"]["volume_fraction"] = volume_fraction
    d["lab"].update(V_working=f"{V} m3", N=f"{N * 60} rpm", impeller=impeller, H_over_T=H_over_T,
                    feed_point={"path": path} if path else {})
    d["plant"] = {"scales": [f"{2 * V} m3"]}
    study = Study.model_validate(d)
    return 1.0 - Analysis(study).lab.feed_zone_direct()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    base = yaml.safe_load((HERE / "study.yaml").read_text(encoding="utf-8"))
    rushton = {"type": "rushton", "D_over_T": 1 / 3, "Np": 5.3}

    print("1. Rushton feed path, durations in circulation times (R = feed pipe radius)")
    for r in (0.2, 0.3):
        p3 = rushton_path(r)
        t3 = sum(d for _, d in p3[1:-1])
        print(f"   R = {r}T: bulk 0.13 x eps for {p3[0][1]:.4f} t_c; impeller region {t3:.4f} t_c at "
              f"{p3[-2][0]:.1f}-{max(e for e, _ in p3[1:-1]):.1f} x eps (flow map 3; flow map 2: 7.3 x); "
              "then wall region 0.63 x eps")
    assert base["lab"]["feed_point"]["path"] == rushton_path(0.2, pieces=YAML_PIECES), \
        "study.yaml path out of date: paste rushton_path(0.2, pieces=YAML_PIECES)"

    print("\n2. Predicted vs measured ethanol yield X_EtOH")
    print(f"   {'vessel':6s} {'N Hz':>5s} {'t_feed s':>8s} {'t_f/t_c':>7s} {'measured':>8s} "
          f"{'map 3':>6s} {'err':>6s} {'map 2':>6s} {'err':>6s} {'mean':>6s} {'err':>6s}")
    errs = {"flow map 3": [], "flow map 2": [], "mean eps": []}
    pred: dict[tuple[str, float], float] = {}
    pred_mean: dict[tuple[str, float], float] = {}
    for vessel, N, t_feed, X, _fig in DATA:
        V, T, R, d_pipe = RUSHTON[vessel]
        D = T / 3
        if t_feed is None:  # feed velocity equal to the local circulation velocity 0.15 v_tip [V01 Fig. 2-5]
            t_feed = (V / 20) / (U_CIRC * math.pi * N * D * math.pi * d_pipe**2 / 4)
        t_c = V / (RC * NQ * N * D**3)
        xs = [experiment(base, V, N, t_feed, p, rushton, 1.0, 1 / 21)
              for p in (rushton_path(R), rushton_path(R, flow_map=2), None)]
        pred[(vessel, N)], pred_mean[(vessel, N)] = xs[0], xs[2]
        for name, x in zip(errs, xs):
            errs[name].append(x - X)
        print(f"   {vessel:6s} {N:5.2f} {t_feed:8.0f} {t_feed / t_c:7.0f} {X:8.3f} "
              + " ".join(f"{x:6.3f} {x - X:+6.3f}" for x in xs))
    rms = lambda e: math.sqrt(sum(x * x for x in e) / len(e))  # noqa: E731
    for name, e in errs.items():
        within = sum(abs(x) <= EXPERIMENTAL_ERROR for x in e)
        print(f"   Rushton, {name:10s}: RMS error {rms(e):.3f}, mean error {sum(e) / len(e):+.3f}, "
              f"{within}/{len(e)} within ±{EXPERIMENTAL_ERROR}")

    print("\n   Scale-up at constant P/V, 6 L -> 44 L (same feed position R = 0.2T): N_44 = N_6 (T_6/T_44)^(2/3)")
    meas44 = sorted((n, x) for v, n, _, x, _ in DATA if v == "44 L")
    for N6 in (1.5, 4.0, 6.0):
        N44 = N6 * (0.2 / 0.382) ** (2 / 3)
        x6 = sum(x for v, n, _, x, _ in DATA if v == "6 L" and n == N6) / sum(
            1 for v, n, *_ in DATA if v == "6 L" and n == N6)
        lo = max((p for p in meas44 if p[0] <= N44), default=None)
        hi = min((p for p in meas44 if p[0] >= N44), default=None)
        if lo is None or hi is None:
            continue
        x44 = lo[1] + (hi[1] - lo[1]) * (N44 - lo[0]) / (hi[0] - lo[0]) if hi[0] > lo[0] else lo[1]
        V44, T44, R44, d44 = RUSHTON["44 L"]
        tf = (V44 / 20) / (U_CIRC * math.pi * N44 * T44 / 3 * math.pi * d44**2 / 4)
        p44 = experiment(base, V44, N44, tf, rushton_path(R44), rushton, 1.0, 1 / 21)
        m6 = pred_mean[("6 L", N6)]
        m44 = experiment(base, V44, N44, tf, None, rushton, 1.0, 1 / 21)
        print(f"   6 L at {N6:g} Hz -> 44 L at {N44:.2f} Hz: measured X_EtOH {x6:.3f} -> {x44:.3f} "
              f"(rise {x44 - x6:+.3f}); Ullage, flow map 3 {pred[('6 L', N6)]:.3f} -> {p44:.3f} "
              f"(rise {p44 - pred[('6 L', N6)]:+.3f}); mean eps {m6:.3f} -> {m44:.3f} (rise {m44 - m6:+.3f})")

    pfaudler = {"type": "retreat_curve", "D_over_T": 0.6, "Np": 0.64, "Nc": 0.4}
    V_pf = 5.74e-3 * 21 / 20
    H_over_T = V_pf / (math.pi / 4 * 0.2**3)
    print("\n   Pfaudler 6 L (mean dissipation; feed-time independent values)")
    errs = []
    for N in sorted({n for n, _ in PFAUDLER_DATA}):
        x = experiment(base, V_pf, N, 600.0, None, pfaudler, H_over_T, 1 / 21)
        meas = [m for n, m in PFAUDLER_DATA if n == N]
        errs += [x - m for m in meas]
        print(f"   N {N:5.2f} Hz: Ullage {x:.3f}, Verschuren's E-model {PFAUDLER_THESIS_MODEL[N]:.3f}, "
              f"measured {', '.join(f'{m:.3f}' for m in meas)}")
    within = sum(abs(e) <= EXPERIMENTAL_ERROR for e in errs)
    print(f"   Pfaudler: RMS error {rms(errs):.3f}, {within}/{len(errs)} within ±{EXPERIMENTAL_ERROR}")

    print("\n3. Scale-up scenario (study.yaml)")
    print(text_report(run_study(Study.model_validate(base))))


if __name__ == "__main__":
    main()
