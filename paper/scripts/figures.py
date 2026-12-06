"""Figures for the paper, regenerated from the cases and the saved Monte Carlo samples.

    python paper/scripts/figures.py            # all figures -> paper/figures/*.png and *.pdf

Figure 1  Use of each limit against vessel size (deterministic screen of every case).
Figure 2  Predicted against measured ethanol yield, and the 6 -> 44 L pairs at constant P/V (RQ1).
Figure 3  Iodide-iodate in 1 and 20 L tanks: predicted against measured X_S, and run 1 vs run 9 (RQ1).
Figure 4  P(fail) against vessel size from the Monte Carlo (needs rq3_monte_carlo.py first).
Figure 5  Critical scale against the project-default limits (needs defaults_sensitivity.py first).

Requires matplotlib (pip install -e .[paper]).
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

from ullage.engine import run_study  # noqa: E402
from ullage.schema import Study  # noqa: E402
from ullage.uncertainty import VERDICT_CODE  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "paper" / "results"
FIGURES = ROOT / "paper" / "figures"

# One colour per check, the same in every figure (categorical slots 1-4 of the reference palette).
COLOR = {"F1": "#257de0", "F4": "#f47230", "F5": "#00b894", "F8": "#f2a600"}
INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"
NAME = {"F1": "F1 heat removal", "F4": "F4 feed time", "F5": "F5 micromixing", "F8": "F8 accumulation"}

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 1.6, "legend.frameon": False,
    "legend.fontsize": 7.5, "savefig.dpi": 220, "pdf.fonttype": 42,
})


def litres(V: float) -> float:
    return V * 1e3


def log_volume_axis(ax) -> None:
    ax.set_xscale("log")
    ax.set_xlabel("Working volume (L)")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))


def save(fig, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)
    print(f"  {name}.png/.pdf")


def load_case(case: str, file: str = "study.yaml") -> Study:
    return Study.from_yaml(ROOT / "cases" / case / file)


# --------------------------------------------------------------------------- #
# Figure 1: use of each limit
# --------------------------------------------------------------------------- #


def figure_limits() -> None:
    panels = [
        ("t2_mcmt", "T2 Laboratories (published kinetics)", ["F1"]),
        ("morton_y96", "Morton Yellow 96, start at 90 °C", ["F1"]),
        ("verschuren_bourne3", "Third Bourne reaction, constant P/V", ["F4", "F5"]),
        ("hovione_ac2o", "Acetic anhydride, 30 min feed", ["F8"]),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.8), constrained_layout=True)
    for ax, (case, title, modes) in zip(axes.flat, panels):
        study = load_case(case)
        scan = run_study(study)
        crit = study.criteria
        x = [litres(v) for v in scan.volumes]
        for m in modes:
            q = [r.quantities for r in scan.results[m]]
            if m == "F1":
                y = [d["heat_ratio"] / crit.heat_ratio_fail for d in q]
            elif m == "F4":
                y = [crit.mesomixing_factor / d["feed_over_circulation"] for d in q]
            elif m == "F5":
                y = [(d["selectivity_lab"] - d["selectivity"]) / crit.selectivity_drop_fail for d in q]
            else:
                y = [d["X_ac_max"] / crit.accumulation_fail for d in q]
            ax.plot(x, y, color=COLOR[m], label=NAME[m])
            ax.annotate(NAME[m], (x[-1], y[-1]), xytext=(-2, 5), textcoords="offset points", ha="right",
                        fontsize=7, color=INK)
            cs = scan.critical[m]
            if cs.status == "at" and cs.V > study.lab.V_working * 1.01:
                ax.axvline(litres(cs.V), color=COLOR[m], lw=0.9, ls=":")
                ax.annotate(f"{litres(cs.V):.3g} L", (litres(cs.V), 0.02), xycoords=("data", "axes fraction"),
                            xytext=(3, 0), textcoords="offset points", fontsize=7, color=INK2)
        ax.axhline(1.0, color=INK2, lw=0.9, ls="--")
        ax.annotate("limit", (x[0], 1.0), xytext=(0, 3), textcoords="offset points", fontsize=7, color=INK2)
        ax.set_ylim(bottom=0)
        ax.set_title(title, loc="left")
        log_volume_axis(ax)
        ax.set_ylabel("Share of the fail limit used")
    save(fig, "fig1_limit_use")


# --------------------------------------------------------------------------- #
# Figure 2: Bourne reaction, predicted against measured
# --------------------------------------------------------------------------- #


def _bourne_module():
    path = ROOT / "cases" / "verschuren_bourne3" / "analyse.py"
    spec = importlib.util.spec_from_file_location("bourne_analyse", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def figure_bourne() -> None:
    a = _bourne_module()
    base = yaml.safe_load((ROOT / "cases" / "verschuren_bourne3" / "study.yaml").read_text(encoding="utf-8"))
    rushton = {"type": "rushton", "D_over_T": 1 / 3, "Np": 5.3}

    def feed_time(V, N, T, d_pipe):  # feed velocity equal to the local circulation velocity [V01 Fig. 2-5]
        return (V / 20) / (a.U_CIRC * math.pi * N * (T / 3) * math.pi * d_pipe**2 / 4)

    measured, path_pred, mean_pred = [], [], []
    for vessel, N, t_feed, X, _ in a.DATA:
        V, T, R, d_pipe = a.RUSHTON[vessel]
        tf = feed_time(V, N, T, d_pipe) if t_feed is None else t_feed
        measured.append(X)
        path_pred.append(a.experiment(base, V, N, tf, a.rushton_path(R), rushton, 1.0, 1 / 21))
        mean_pred.append(a.experiment(base, V, N, tf, None, rushton, 1.0, 1 / 21))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.2), constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.1, 1]})
    lim = (0.05, 0.30)
    ax1.fill_between(lim, [lim[0] - a.EXPERIMENTAL_ERROR, lim[1] - a.EXPERIMENTAL_ERROR],
                     [lim[0] + a.EXPERIMENTAL_ERROR, lim[1] + a.EXPERIMENTAL_ERROR], color="#efefef", lw=0,
                     label="±0.03 error")
    ax1.plot(lim, lim, color=INK2, lw=0.9)
    ax1.scatter(measured, mean_pred, s=22, facecolors="white", edgecolors=COLOR["F1"], linewidths=1.2,
                label="Mean dissipation", zorder=3)
    ax1.scatter(measured, path_pred, s=22, color=COLOR["F5"], edgecolors="white", linewidths=0.8,
                label="Feed path", zorder=4)
    ax1.set(xlim=lim, ylim=lim, xlabel="Measured X_EtOH", ylabel="Predicted X_EtOH")
    ax1.set_aspect("equal")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, handletextpad=0.3, columnspacing=1.0)
    ax1.set_title("(a) 16 Rushton experiments, 6-44 L", loc="left")

    # (b) constant P/V pairs: 6 L at N6 -> 44 L at N6 (T6/T44)^(2/3), measured 44 L interpolated in N
    meas44 = sorted((n, x) for v, n, _, x, _ in a.DATA if v == "44 L")
    V6, T6, R6, d6 = a.RUSHTON["6 L"]
    V44, T44, R44, d44 = a.RUSHTON["44 L"]
    for N6, style in ((4.0, "-"), (6.0, "--")):
        N44 = N6 * (T6 / T44) ** (2 / 3)
        x6 = np.mean([x for v, n, _, x, _ in a.DATA if v == "6 L" and n == N6])
        lo = max(p for p in meas44 if p[0] <= N44)
        hi = min(p for p in meas44 if p[0] >= N44)
        x44 = lo[1] + (hi[1] - lo[1]) * (N44 - lo[0]) / (hi[0] - lo[0])
        tf6, tf44 = feed_time(V6, N6, T6, d6), feed_time(V44, N44, T44, d44)
        p6 = a.experiment(base, V6, N6, tf6, a.rushton_path(R6), rushton, 1.0, 1 / 21)
        p44 = a.experiment(base, V44, N44, tf44, a.rushton_path(R44), rushton, 1.0, 1 / 21)
        m6 = a.experiment(base, V6, N6, tf6, None, rushton, 1.0, 1 / 21)
        m44 = a.experiment(base, V44, N44, tf44, None, rushton, 1.0, 1 / 21)
        xs = [litres(V6), litres(V44)]
        ax2.plot(xs, [x6, x44], style, color=INK, marker="o", ms=4.5)
        ax2.plot(xs, [p6, p44], style, color=COLOR["F5"], marker="o", ms=4.5)
        ax2.plot(xs, [m6, m44], style, color=COLOR["F1"], marker="o", ms=4.5, mfc="white")
        ax2.annotate(f"{N6:g} Hz → {N44:.2f} Hz", (xs[1], p44), xytext=(5, 0), textcoords="offset points",
                     va="center", fontsize=7, color=INK2)
        print(f"    pair {N6:g} Hz: measured {x6:.3f}->{x44:.3f}, path {p6:.3f}->{p44:.3f}, "
              f"mean {m6:.3f}->{m44:.3f}")
    handles = [matplotlib.lines.Line2D([], [], color=c, marker="o", ms=4.5, mfc=f)
               for c, f in ((INK, INK), (COLOR["F5"], COLOR["F5"]), (COLOR["F1"], "white"))]
    ax2.legend(handles, ["Measured", "Ullage, feed path", "Ullage, mean dissipation"], loc="upper left")
    ax2.set_xscale("log")
    ax2.set_xticks(xs, ["6 L", "44 L"])
    ax2.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax2.set_xlim(4.5, 110)
    ax2.set_ylim(0.08, 0.26)
    ax2.set(ylabel="X_EtOH", xlabel="Vessel (constant P/V)")
    ax2.set_title("(b) Scale-up at constant P/V (solid 4 Hz, dashed 6 Hz)", loc="left")
    save(fig, "fig2_bourne_selectivity")


# --------------------------------------------------------------------------- #
# Figure 4: P(fail) from the Monte Carlo
# --------------------------------------------------------------------------- #


def load_mc(name: str):
    path = RESULTS / f"mc_{name}.npz"
    if not path.exists():
        return None
    d = np.load(path, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    return d, meta


def figure_pfail() -> None:
    panels = [("t2", "(a) T2 Laboratories", ["F1"]), ("morton", "(b) Morton, 90 °C", ["F1"]),
              ("bourne", "(c) Third Bourne reaction", ["F1", "F4", "F5"])]
    # direct labels for the Bourne panel: (volume in L to anchor at, offset in points, alignment)
    label_at = {"F5": (40.0, (0, 6), "left"), "F4": (1500.0, (7, -6), "left"), "F1": (10000.0, (-6, 6), "right")}
    loaded = {name: load_mc(name) for name, _, _ in panels}
    if any(v is None for v in loaded.values()):
        print("  fig3 skipped: run rq3_monte_carlo.py first")
        return
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.6), constrained_layout=True, sharey=True)
    for ax, (name, title, modes) in zip(axes, panels):
        d, meta = loaded[name]
        x = litres(d["volumes"])
        for m in modes:
            i = meta["mode_ids"].index(m)
            p = (d["verdicts"][:, i, :] == VERDICT_CODE["FAIL"]).mean(axis=0)
            ax.plot(x, p, color=COLOR[m], label=NAME[m])
            if name == "morton":
                study = load_case("morton_y96")
                for j, v in enumerate(study.plant.vessels):
                    pv = (d["vessel_verdicts"][:, i, j] == VERDICT_CODE["FAIL"]).mean()
                    ax.plot(litres(v.V), pv, "s", color=COLOR[m], ms=5, mec="white", mew=0.8)
                    up = pv > 0.3  # K-7 label above the 1000-gal kettle label, both right of the squares
                    ax.annotate(v.name.replace(" (2000 gal)", ""), (litres(v.V), pv), xytext=(6, 3 if up else -5),
                                textcoords="offset points", ha="left", va="center", fontsize=6.5, color=INK2)
            if len(modes) > 1:
                V_at, off, ha = label_at[m]
                text = NAME[m].replace(" ", "\n", 1) if m == "F1" else NAME[m]  # two lines, clear of F4
                ax.annotate(text, (V_at, float(np.interp(math.log10(V_at), np.log10(x), p))), xytext=off,
                            textcoords="offset points", ha=ha, fontsize=7, color=INK)
        ax.set_title(title, loc="left")
        log_volume_axis(ax)
        if name == "morton":
            ax.set_xlim(right=60000)  # room for the kettle labels
        ax.set_ylim(-0.02, 1.02)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    axes[0].set_ylabel("P(fail), 500 samples")
    save(fig, "fig4_p_fail")


# --------------------------------------------------------------------------- #
# Figure 5: critical scale against the project-default limits
# --------------------------------------------------------------------------- #


def figure_defaults() -> None:
    path = RESULTS / "defaults_sensitivity.json"
    if not path.exists():
        print("  fig4 skipped: run defaults_sensitivity.py first")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    panels = [("verschuren_bourne3", "F4 factor (circulation times)", "F4", "F4 fail: circulation times required",
               "Critical scale"),
              ("verschuren_bourne3", "F5 fail limit (fall in selectivity)", "F5", "F5 fail: allowed fall in selectivity",
               "Critical scale"),
              ("t2_mcmt", "F1 warning level (heat ratio)", "F1", "F1 warn: heat ratio", "Scale of first warning")]
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.5), constrained_layout=True)
    for ax, (case, label, m, xlabel, ylabel) in zip(axes, panels):
        sweep = next(s for s in data[case]["sweeps"] if s["label"] == label)
        t = [r["threshold"] for r in sweep["rows"]]
        V = [litres(r["V"]) for r in sweep["rows"]]
        ax.plot(t, V, color=COLOR[m], marker="o", ms=4.5)
        k = t.index(sweep["default"])
        ax.plot(t[k], V[k], "o", ms=8, mfc="none", mec=INK, mew=1.0)
        last = k == len(t) - 1
        ax.annotate(f"default {V[k]:.3g} L", (t[k], V[k]), xytext=(-8, 8) if last else (8, -12),
                    textcoords="offset points", ha="right" if last else "left", fontsize=6.5, color=INK2)
        ax.set_yscale("log")
        litre_label = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")
        ax.yaxis.set_major_formatter(litre_label)
        ax.yaxis.set_minor_formatter(litre_label)
        ax.set(xlabel=xlabel, ylabel=f"{ylabel} (L)")
        if m == "F5":
            ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    axes[0].set_title("(a) Bourne, F4", loc="left")
    axes[1].set_title("(b) Bourne, F5", loc="left")
    axes[2].set_title("(c) T2, F1", loc="left")
    save(fig, "fig5_defaults")


# --------------------------------------------------------------------------- #
# Figure 3: iodide-iodate in 1 and 20 L tanks (Fournier et al. 1996), RQ1
# --------------------------------------------------------------------------- #


def figure_fournier() -> None:
    path = ROOT / "cases" / "fournier_dushman" / "analyse.py"
    spec = importlib.util.spec_from_file_location("fournier_analyse", path)
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
    base = yaml.safe_load((ROOT / "cases" / "fournier_dushman" / "study.yaml").read_text(encoding="utf-8"))

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(7.2, 3.1), constrained_layout=True,
                                        gridspec_kw={"width_ratios": [1, 1.05, 1.05]})
    # (a) every run, k at the bulk ionic strength. Colour: acid concentration; shape: tank.
    lim = (0.0, 1.0)
    ax1.fill_between(lim, [lim[0] - a.READING_ERROR, lim[1] - a.READING_ERROR],
                     [lim[0] + a.READING_ERROR, lim[1] + a.READING_ERROR], color="#efefef", lw=0)
    ax1.plot(lim, lim, color=INK2, lw=0.9)
    for run, fig_, pts in a.DATA:
        tank, *_, C_H, _ = a.RUNS[run]
        color = COLOR["F1"] if C_H >= 0.4 else COLOR["F4"]
        marker = "o" if tank == "1 L" else "s"
        ax1.scatter([x for _, x in pts], [a.predict(base, run, N) for N, _ in pts], s=14, color=color,
                    marker=marker, edgecolors="white", linewidths=0.6, zorder=3)
    handles = [matplotlib.lines.Line2D([], [], ls="", color=c, marker=m, ms=4.5, mec="white", mew=0.6)
               for c, m in ((COLOR["F1"], "o"), (COLOR["F4"], "o"), (INK2, "s"))]
    ax1.legend(handles, ["Acid 0.4-4 mol/L", "Acid 0.02-0.08 mol/L", "20 L tank"],
               loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=1, handletextpad=0.2)
    ax1.set(xlim=lim, ylim=lim, xlabel="Measured X_S", ylabel="Predicted X_S")
    ax1.set_aspect("equal")
    ax1.set_title("(a) 10 runs, 68 points", loc="left")

    # (b), (c): the same chemistry in both tanks against mean dissipation, measured and predicted. The two
    # predicted curves coincide where they overlap: the 20 L line is drawn wide, the 1 L one dashed on top.
    def pair(ax, run1, run20, title, ymax):
        series = {(r, f): pts for r, f, pts in a.DATA if r in (run1, run20)}
        for tank, run, color, style, lw in (("20 L", run20, COLOR["F1"], "-", 3.2),
                                            ("1 L", run1, COLOR["F5"], "--", 1.6)):
            Nm = [N for (r, _), pts in series.items() if r == run for N, _ in pts]
            Ns = np.geomspace(min(Nm), max(Nm), 7)
            ax.plot([a.mean_eps(tank, N) for N in Ns], [a.predict(base, run, N) for N in Ns], style,
                    color=color, lw=lw, label=f"Ullage, {tank}", zorder=2)
        for (r, f), pts in series.items():
            tank = a.RUNS[r][0]
            kw = dict(color=COLOR["F1"], marker="s", mec="white", mew=0.6) if tank == "20 L" else                 dict(color=COLOR["F5"], marker="o", mec="white", mew=0.6) if f != "Fig. 8" else                 dict(color=COLOR["F5"], marker="o", mfc="white")
            ax.plot([a.mean_eps(tank, N) for N, _ in pts], [x for _, x in pts], ls="", ms=4.5,
                    label=f"{tank}, {r} ({f})", zorder=3, **kw)
        ax.set_xscale("log")
        ax.set(xlabel="Mean dissipation ε̄ (W/kg)", ylabel="X_S", ylim=(0, ymax))
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=1, handlelength=1.6)
        ax.set_title(title, loc="left")

    pair(ax2, "run 1", "run 9", "(b) Acid 4 mol/L, feed 0.1 %", 0.55)
    pair(ax3, "run 7", "run 10", "(c) Acid 0.02 mol/L, feed 2.3 / 0.2 %", 0.18)
    save(fig, "fig3_fournier")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    which = set(sys.argv[1:]) or {"1", "2", "3", "4", "5"}
    for key, fn in (("1", figure_limits), ("2", figure_bourne), ("3", figure_fournier), ("4", figure_pfail),
                    ("5", figure_defaults)):
        if key in which:
            print(f"Figure {key}")
            fn()


if __name__ == "__main__":
    main()
