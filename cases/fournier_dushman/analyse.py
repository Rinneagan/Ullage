"""Validation of the F5 micromixing model (and the F4 feed-time limit) against a second, independent data
set. Run from the repository root:

    .venv/Scripts/python cases/fournier_dushman/analyse.py

Iodide-iodate test reaction (sulphuric acid fed into a borate buffer with iodide and iodate), measured by
Fournier, Falk & Villermaux (1996) in two geometrically similar Rushton-stirred tanks of 1 and 20 L,
feeding in the impeller discharge (feed point <2>). The segregation index X_S (iodine formed relative to
its value under total segregation) was read from the paper's figures by locating the marker centres in
the page images (SOURCE.md); reading error about ±0.005, and up to ±0.01 between two plots of the same
experiments.

Prints:
  1. Predicted vs measured X_S for every run with stated concentrations (Figs. 8-12).
  2. The 1 L -> 20 L comparison (same chemistry: run 1 vs run 9; dilute acid, run 7 vs run 10).
  3. The critical feed times (Figs. 3, 4) against F4's limit of 80 circulation times.
  4. Sensitivity of the predictions to the assumed inputs.
  5. The scale-up scenario in study.yaml.
"""

from __future__ import annotations

import copy
import math
import sys
from concurrent.futures import Executor, ProcessPoolExecutor
from pathlib import Path

import yaml

from ullage.context import Analysis
from ullage.correlations.mixing import circulation_time
from ullage.engine import run_study
from ullage.micromixing import feed_zone_selectivity
from ullage.report import text_report
from ullage.schema import Study

HERE = Path(__file__).resolve().parent

# Tanks [F96 Table 6, Fig. 2]: charge (L), T, D, H (m). Rushton turbine, D = T/3, clearance Z = D, 4 baffles.
TANKS = {"1 L": (0.88, 0.110, 0.037, 0.092), "20 L": (16.0, 0.288, 0.096, 0.245)}
NP = 5.5          # measured, turbulent [F96 p.5058]
PHI = {1: 1.6, 2: 4.0, 3: 2.5}   # local/mean dissipation at the feed points, from Nagata (1975) [F96 p.5060]

# Runs [F96 Tables 4, 5]: tank, C_I-, C_IO3-, C_H2BO3- (mol/L) in the charge; acid C_H+ (mol/L) and volume (mL).
RUNS = {
    "run 1": ("1 L", 1.16e-2, 2.33e-3, 8.9e-2, 4.0, 1.0),
    "run 2": ("1 L", 1.16e-1, 2.33e-2, 8.9e-2, 4.0, 1.0),
    "run 3": ("1 L", 2.33e-1, 2.33e-3, 8.9e-2, 4.0, 1.0),
    "run 4": ("1 L", 1.5e-2, 3e-3, 6.8e-2, 2.0, 1.0),
    "run 5": ("1 L", 1.16e-1, 2.33e-2, 5.6e-2, 8e-2, 5.0),
    "run 6": ("1 L", 1.16e-1, 2.33e-2, 5.6e-2, 4e-2, 10.0),
    "run 7": ("1 L", 1.16e-1, 2.33e-2, 5.6e-2, 2e-2, 20.0),
    "run 8": ("1 L", 1.5e-2, 3e-3, 4.5e-2, 4e-1, 1.0),
    "run 9": ("20 L", 1.16e-2, 2.33e-3, 8.9e-2, 4.0, 18.0),
    "run 10": ("20 L", 1.16e-1, 2.33e-2, 5.6e-2, 2e-2, 36.0),
}

# Measured X_S at feed point <2>, (N rev/s, X_S), read from the figures (SOURCE.md gives the calibration).
# Run 1 appears twice with different values: Fig. 8 (filled circles) and Fig. 11 (crosses); see SOURCE.md.
DATA = [
    ("run 1", "Fig. 8", [(4.24, 0.257), (6.14, 0.250), (8.97, 0.231), (12.86, 0.205), (14.19, 0.198),
                         (20.36, 0.177), (28.19, 0.165)]),
    ("run 1", "Fig. 11", [(2.49, 0.255), (4.08, 0.219), (6.55, 0.174), (7.52, 0.169), (9.50, 0.152),
                          (12.35, 0.134), (19.11, 0.125), (24.85, 0.117), (25.58, 0.105), (28.97, 0.104)]),
    ("run 2", "Fig. 8", [(2.49, 0.643), (6.15, 0.630), (7.56, 0.616), (13.63, 0.601), (18.23, 0.590),
                         (28.70, 0.575)]),
    ("run 3", "Fig. 11", [(4.27, 0.981), (8.84, 0.807), (20.76, 0.628)]),
    ("run 4", "Fig. 9", [(4.13, 0.300), (5.50, 0.268), (8.05, 0.225), (9.71, 0.201), (10.17, 0.210),
                         (12.38, 0.189), (16.00, 0.180)]),
    ("run 5", "Fig. 10", [(3.39, 0.511), (6.62, 0.411), (9.95, 0.348), (12.91, 0.320), (15.42, 0.306)]),
    ("run 6", "Fig. 10", [(4.03, 0.285), (5.55, 0.231), (6.33, 0.222), (7.23, 0.175), (8.57, 0.166),
                          (11.29, 0.135), (13.29, 0.135), (13.72, 0.126)]),
    ("run 7", "Fig. 10", [(2.26, 0.169), (4.23, 0.089), (5.86, 0.062), (7.82, 0.043), (12.17, 0.034)]),
    ("run 8", "Fig. 9", [(5.10, 0.204), (17.16, 0.175), (29.58, 0.167), (47.38, 0.139), (50.42, 0.133),
                         (54.02, 0.135)]),
    ("run 9", "Fig. 12", [(0.76, 0.326), (1.44, 0.259), (2.10, 0.211), (2.64, 0.191), (3.40, 0.178),
                          (4.09, 0.171)]),
    ("run 10", "Fig. 12", [(1.32, 0.0368), (1.99, 0.0149), (2.75, 0.0049), (3.96, 0.0044), (5.64, 0.0039)]),
]
# Feed-time series at feed point <2> (concentrations not stated for these figures).
FIG3_1L = {8: [(2.73, 0.282), (4.74, 0.239), (8.00, 0.194), (15.10, 0.144)],          # t_feed = 8 s
           35: [(2.49, 0.257), (3.98, 0.217), (6.37, 0.176), (7.60, 0.170), (9.14, 0.161), (9.93, 0.151),
                (12.28, 0.139), (19.07, 0.128), (24.83, 0.123), (25.59, 0.115), (29.00, 0.110)],
           216: [(3.12, 0.242), (3.85, 0.210), (9.19, 0.154)]}
FIG4_20L = {0.76: [(35.6, 0.305), (58.1, 0.301), (127.1, 0.285), (166.9, 0.277), (248.2, 0.275)],
            4.64: [(40.3, 0.158), (69.6, 0.153), (110.2, 0.145), (158.0, 0.143), (240.3, 0.145)]}

T_FEED = {"1 L": 216.0, "20 L": 250.0}   # ASSUMED feed times: above the critical feed time in each tank
READING_ERROR = 0.01                       # largest difference between two plots of the same experiments


def ionic_strength(C_I: float, C_IO3: float, C_B: float) -> float:
    """Bulk ionic strength (mol/L) of the charge: K+ with I- and IO3-, Na+ with H2BO3- (all monovalent)."""
    return C_I + C_IO3 + C_B


def zone_ionic_strength(run: str) -> float:
    """Ionic strength (mol/L) of the feed/bulk mixture in which the acid just neutralises the borate, before
    reaction: a fraction C_B / (C_H + C_B) of acid (H2SO4 counted as 2 H+ + SO4^2-, I = 1.5 C_H) in the charge.
    Not part of the case; a check on using the bulk value (SOURCE.md)."""
    _, C_I, C_IO3, C_B, C_H, _ = RUNS[run]
    f = C_B / (C_H + C_B)
    return f * 1.5 * C_H + (1 - f) * ionic_strength(C_I, C_IO3, C_B)


PKA_HSO4 = 1.99  # second dissociation of H2SO4, ideal solution [B18 p.5, quoting Skoog et al. 1996]


def free_proton_fraction(C_H: float) -> float:
    """Fraction of the acid's protons free in the feed solution: H2SO4 at C_H/2 mol/L, first proton fully
    dissociated, HSO4- <-> H+ + SO4^2- at equilibrium [B18 Eq. A5]. Used for a bound in which the bound
    proton never reaches the Dushman reaction (SOURCE.md)."""
    c, Ka = C_H / 2, 10.0**-PKA_HSO4
    x = (-(c + Ka) + math.sqrt((c + Ka) ** 2 + 4 * Ka * c)) / 2
    return (c + x) / C_H


def dushman_k(I: float) -> float:
    """Dushman rate constant in L^4/mol^4/s [F96 Eqs. 8-9]."""
    logk = 9.28 - 3.66 * math.sqrt(I) if I < 0.16 else 8.38 - 1.51 * math.sqrt(I) + 0.23 * I
    return 10.0**logk


def y_total_segregation(C_IO3: float, C_B: float) -> float:
    """Iodine yield under total segregation, Y_ST = 6 C_IO3 / (6 C_IO3 + C_H2BO3) [F96 Eq. 15]."""
    return 6 * C_IO3 / (6 * C_IO3 + C_B)


def study_for(base: dict, run: str, N: float, *, t_feed: float | None = None, phi: float = PHI[2],
              k_factor: float = 1.0, k1: float | None = None, zone_I: bool = False,
              hso4: bool = False) -> Study:
    tank, C_I, C_IO3, C_B, C_H, V_acid = RUNS[run]
    V0, T, D, H = TANKS[tank]
    V = (V0 + V_acid / 1000) / 1000  # m³
    d = copy.deepcopy(base)
    r = d["recipe"]
    r["initial"] = {"H2BO3-": f"{C_B * 1000} mol/m3", "I-": f"{C_I * 1000} mol/m3", "IO3-": f"{C_IO3 * 1000} mol/m3"}
    C_free = C_H * free_proton_fraction(C_H) if hso4 else C_H
    r["feed"]["concentrations"] = {"H+": f"{C_free * 1000} mol/m3"}
    r["feed"]["volume_fraction"] = (V_acid / 1000) / (V0 + V_acid / 1000)
    r["feed"]["dosing_time"] = f"{t_feed if t_feed is not None else T_FEED[tank]} s"
    I = zone_ionic_strength(run) if zone_I else ionic_strength(C_I, C_IO3, C_B)
    r["reactions"][1]["k_ref"] = f"{dushman_k(I) * k_factor:.6g} L**4/mol**4/s"
    if k1 is not None:
        r["reactions"][0]["k_ref"] = f"{k1} m3/mol/s"
    d["lab"].update(V_working=f"{V} m3", N=f"{N * 60} rpm", H_over_T=H / T,
                    impeller={"type": "rushton", "D_over_T": D / T, "Np": NP}, feed_point={"eps_ratio": phi})
    d["plant"] = {"scales": [f"{2 * V} m3"]}
    return Study.model_validate(d)


def predict(base: dict, run: str, N: float, groups: int = 8, **kw) -> float:
    """Segregation index X_S predicted by Ullage's feed-zone E-model. With hso4=True only the free protons are
    fed; Y = 2 n_I2 / n_H+,total is then the free fraction times (1 - S)."""
    _, _, C_IO3, C_B, C_H, _ = RUNS[run]
    scale = free_proton_fraction(C_H) if kw.get("hso4") else 1.0
    a = Analysis(study_for(base, run, N, **kw))
    lab, recipe = a.lab, a.study.recipe
    S = feed_zone_selectivity(recipe, a.model, recipe.T_process, lab.V, lab.feed_E_path, lab.t_circulation,
                              groups).selectivity
    return scale * (1.0 - S) / y_total_segregation(C_IO3, C_B)


def mean_eps(tank: str, N: float) -> float:
    V0, T, D, H = TANKS[tank]
    return NP * N**3 * D**5 / (V0 / 1000)  # W/kg [F96 Eq. 26]


def interp_logN(points: list[tuple[float, float]], N: float) -> float | None:
    """Measured X_S at speed N, interpolated linearly in log N between neighbouring points (no extrapolation)."""
    pts = sorted(points)
    for (n0, x0), (n1, x1) in zip(pts, pts[1:]):
        if n0 <= N <= n1:
            return x0 + (x1 - x0) * math.log(N / n0) / math.log(n1 / n0) if n1 > n0 else x0
    return None


def rms(e: list[float]) -> float:
    return math.sqrt(sum(x * x for x in e) / len(e))


def _predict_job(job: tuple[dict, str, float, dict]) -> float:
    base, run, N, kw = job
    return predict(base, run, N, **kw)


def compare(base: dict, pool: Executor | None = None, **kw) -> dict[str, list[tuple[float, float, float]]]:
    """(N, measured, predicted) for every series in DATA; the points are spread over `pool` if given."""
    jobs = [(base, run, N, kw) for run, _, pts in DATA for N, _ in pts]
    preds = iter(pool.map(_predict_job, jobs) if pool else map(_predict_job, jobs))
    return {f"{run} ({fig})": [(N, X, next(preds)) for N, X in pts] for run, fig, pts in DATA}


def summary(res: dict[str, list[tuple[float, float, float]]], skip: str | None = None) -> tuple[int, float, float]:
    e = [p - x for k, pts in res.items() if k != skip for _, x, p in pts]
    return len(e), sum(e) / len(e), rms(e)


def tc(tank: str, N: float) -> float:
    V0, T, D, H = TANKS[tank]
    return circulation_time(V0 / 1000, N, D, "rushton")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with ProcessPoolExecutor() as pool:
        report(pool)


def report(pool: Executor) -> None:
    base = yaml.safe_load((HERE / "study.yaml").read_text(encoding="utf-8"))
    I1 = ionic_strength(*RUNS["run 1"][1:4])
    assert abs(float(base["recipe"]["reactions"][1]["k_ref"].split()[0]) / dushman_k(I1) - 1) < 1e-3, \
        "study.yaml Dushman k_ref out of date with dushman_k(run 1)"
    fmt = lambda v: "  -  " if v is None else f"{v:.3f}"  # noqa: E731

    print("1. Predicted vs measured segregation index X_S, feed point <2> (phi = 4), k at the bulk ionic strength")
    print(f"   {'run':7s} {'tank':5s} {'figure':8s} {'I mol/L':>7s} {'Y_ST':>6s}  N rev/s: measured / predicted")
    res = compare(base, pool)
    for run, fig, _ in DATA:
        tank, C_I, C_IO3, C_B, *_ = RUNS[run]
        pts = res[f"{run} ({fig})"]
        e = [p - x for _, x, p in pts]
        print(f"   {run:7s} {tank:5s} {fig:8s} {ionic_strength(C_I, C_IO3, C_B):7.3f} "
              f"{y_total_segregation(C_IO3, C_B):6.3f}  mean error {sum(e) / len(e):+.3f}, RMS {rms(e):.3f}")
        print("      " + "; ".join(f"{N:g}: {x:.3f}/{p:.3f}" for N, x, p in pts))
    n, me, r = summary(res)
    within = sum(abs(p - x) <= READING_ERROR for pts in res.values() for _, x, p in pts)
    print(f"   All {n} points: mean error {me:+.3f}, RMS {r:.3f}; {within} within ±{READING_ERROR} (reading error). "
          f"Run 1 from Fig. 11 only: RMS {summary(res, 'run 1 (Fig. 8)')[2]:.3f}; "
          f"from Fig. 8 only: RMS {summary(res, 'run 1 (Fig. 11)')[2]:.3f}")
    slopes = []
    for key, pts in res.items():
        (N0, x0, p0), (N1, x1, p1) = pts[0], pts[-1]
        slopes.append(f"{key} {x1 - x0:+.3f}/{p1 - p0:+.3f}")
    print("   Change in X_S from the lowest to the highest speed, measured/predicted:")
    print("      " + "; ".join(slopes))

    print("\n2. 1 L -> 20 L, same chemistry (run 1 in 1 L, run 9 in 20 L)")
    ratio = (TANKS["1 L"][2] / TANKS["20 L"][2]) ** (2 / 3)   # geometric similarity: N_20 = N_1 (D_1/D_20)^(2/3)
    tip = TANKS["1 L"][2] / TANKS["20 L"][2]                   # equal tip speed: N_20 = N_1 D_1/D_20
    run1 = {fig: pts for run, fig, pts in DATA if run == "run 1"}
    run9 = next(pts for run, fig, pts in DATA if run == "run 9")
    for label, r_ in (("equal mean dissipation (constant P/V), N_20 = %.3f N_1" % ratio, ratio),
                      ("equal tip speed, N_20 = %.3f N_1" % tip, tip)):
        print(f"   {label}:")
        for N20, X20 in run9:
            N1 = N20 / r_
            m11, m8 = interp_logN(run1["Fig. 11"], N1), interp_logN(run1["Fig. 8"], N1)
            if m11 is None and m8 is None:
                continue
            p1, p20 = predict(base, "run 1", N1), predict(base, "run 9", N20)
            d = lambda m: "  -   " if m is None else f"{X20 - m:+.3f}"  # noqa: E731
            print(f"     20 L {N20:g} rev/s / 1 L {N1:.2f} rev/s: X_S 20 L - 1 L measured {d(m11)} (Fig. 11), "
                  f"{d(m8)} (Fig. 8); predicted {p20 - p1:+.3f} (20 L {p20:.3f}, 1 L {p1:.3f})")
    print(f"   Selectivity S = 1 - Y_ST X_S, Y_ST = {y_total_segregation(*RUNS['run 1'][2:4]):.3f}: "
          "a change of 0.1 in X_S is a change of 1.4 points in S")
    print("   Dilute acid, same chemistry (run 7 in 1 L, run 10 in 20 L), equal mean dissipation:")
    run7 = next(pts for run, fig, pts in DATA if run == "run 7")
    run10 = next(pts for run, fig, pts in DATA if run == "run 10")
    for N20, X20 in run10:
        N1 = N20 / ratio
        m7 = interp_logN(run7, N1)
        if m7 is None:
            continue
        p1, p20 = predict(base, "run 7", N1), predict(base, "run 10", N20)
        print(f"     20 L {N20:g} rev/s / 1 L {N1:.2f} rev/s: measured 20 L {X20:.3f}, 1 L {m7:.3f} ({X20 - m7:+.3f}); "
              f"predicted 20 L {p20:.3f}, 1 L {p1:.3f} ({p20 - p1:+.3f})")
    print("   Acid volume fed, % of the charge [F96 Tables 4-6]: " + "; ".join(
        f"{r} {RUNS[r][5] / 10 / TANKS[RUNS[r][0]][0]:.2f}" for r in RUNS))

    print("\n3. Critical feed time against F4 (FAIL below 80, WARN below 160 circulation times; t_c = V / (2.1 N D^3))")
    print("   1 L (Fig. 3): X_S with an 8 s feed minus X_S with a 35 s feed at the same speed")
    for N, X8 in FIG3_1L[8]:
        X35 = interp_logN(FIG3_1L[35], N)
        print(f"     {N:5.2f} rev/s: t_c {tc('1 L', N):.2f} s; 8 s = {8 / tc('1 L', N):4.1f} t_c, "
              f"35 s = {35 / tc('1 L', N):4.1f} t_c; difference {X8 - X35:+.3f}; F4 limit {80 * tc('1 L', N):.0f} s")
    print("   216 s and 35 s agree within reading error over 3-9 rev/s: "
          + ", ".join(f"{N:g}: {X - interp_logN(FIG3_1L[35], N):+.3f}" for N, X in FIG3_1L[216]))
    print("   20 L (Fig. 4): X_S against feed time")
    for N, pts in FIG4_20L.items():
        print(f"     {N:g} rev/s: t_c {tc('20 L', N):.2f} s, F4 limit {80 * tc('20 L', N):.0f} s; "
              + ", ".join(f"{t:.0f} s ({t / tc('20 L', N):.0f} t_c) {x:.3f}" for t, x in pts))

    print("\n4. Sensitivity of predicted X_S to the assumed inputs")
    cases = [("run 1", 8.0), ("run 9", 2.1), ("run 7", 5.86)]
    variants = [
        ("as in the case", {}),
        ("Dushman k x 3", {"k_factor": 3.0}),
        ("Dushman k / 3", {"k_factor": 1 / 3}),
        ("neutralisation k / 10 (1e7 m3/mol/s)", {"k1": 1e7}),
        ("feed time 35 s (1 L) / 180 s (20 L)", {"t_feed": "short"}),
        ("phi = 1.7 ([F96] Table 7)", {"phi": 1.7}),
        ("phi = 5.3 ([F96] Table 7)", {"phi": 5.3}),
        ("phi = 8.7 ([F96] Table 7, unbaffled tank)", {"phi": 8.7}),
        ("16 element groups instead of 8", {"groups": 16}),
        ("k at the reaction-zone ionic strength", {"zone_I": True}),
        ("H2SO4: bound proton never reaches Dushman", {"hso4": True}),
    ]
    print("   " + " " * 47 + "  ".join(f"{r} at {N:g}" for r, N in cases))
    jobs = []
    for _, kw in variants:
        for run, N in cases:
            k = dict(kw)
            if k.get("t_feed") == "short":
                k["t_feed"] = 35.0 if RUNS[run][0] == "1 L" else 180.0
            jobs.append((base, run, N, k))
    table = iter(pool.map(_predict_job, jobs))
    for label, _ in variants:
        print(f"   {label:47s}" + "  ".join(f"{next(table):12.3f}" for _ in cases))
    print("   Reaction-zone ionic strength (mol/L), bulk -> zone, and k ratio: " + "; ".join(
        f"{r} {ionic_strength(*RUNS[r][1:4]):.3f} -> {zone_ionic_strength(r):.3f} "
        f"(x{dushman_k(zone_ionic_strength(r)) / dushman_k(ionic_strength(*RUNS[r][1:4])):.2f})"
        for r in RUNS if r not in ("run 0",)))
    resz = compare(base, pool, zone_I=True)
    n, me, r = summary(resz)
    print(f"   All points with k at the reaction-zone ionic strength: mean error {me:+.3f}, RMS {r:.3f}")
    print("      " + "; ".join(f"{k} {sum(p - x for _, x, p in v) / len(v):+.3f}" for k, v in resz.items()))
    print("   Free protons in the feed (H2SO4, pKa2 = %.2f): " % PKA_HSO4 + "; ".join(
        f"{r} {RUNS[r][4]:g} mol/L {free_proton_fraction(RUNS[r][4]):.2f}" for r in RUNS))
    resh = compare(base, pool, hso4=True)
    n, me, r = summary(resh)
    print(f"   All points with the bound proton inert: mean error {me:+.3f}, RMS {r:.3f}")
    print("      " + "; ".join(f"{k} {sum(p - x for _, x, p in v) / len(v):+.3f}" for k, v in resh.items()))
    print("   Measured X_S between the two acid assumptions (bound proton inert <= measured <= all protons free):")
    print("      " + "; ".join(
        f"{k} {sum(min(p, q) - READING_ERROR <= x <= max(p, q) + READING_ERROR for (_, x, p), (_, _, q) in zip(v, resh[k]))}"
        f"/{len(v)}" for k, v in res.items()))

    print("\n5. Scale-up scenario (study.yaml)")
    print(text_report(run_study(Study.model_validate(base))))


if __name__ == "__main__":
    main()
