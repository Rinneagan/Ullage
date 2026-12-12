"""Monte Carlo uncertainty analysis.

Every ``Uncertain`` input with a distribution (kinetics, enthalpies, dosing time, jacket
coefficients, and the model-uncertainty factors on the correlations) is sampled by Latin
hypercube. Each sample is screened on a grid of vessel sizes; the results give, per
failure mode:

* the probability of failure at each vessel size,
* the distribution of the critical scale (median and 5-95 % range),
* which inputs drive the result: Spearman rank correlation (direction) and a first-order
  variance index S1 estimated from the same sample by binning (no extra runs needed).
"""

from __future__ import annotations

import math
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from pydantic import BaseModel
from scipy import stats
from scipy.stats import qmc

from ullage.context import Analysis, ScaleContext
from ullage.evaluators import MODES, evaluate
from ullage.schema import Study, Uncertain

VERDICT_CODE = {"OK": 0, "WARN": 1, "FAIL": 2}


# --------------------------------------------------------------------------- #
# Finding and sampling the uncertain inputs
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class UncertainInput:
    path: tuple
    label: str
    value: Uncertain

    @property
    def dist(self) -> str:
        return self.value.dist


def _walk(node: Any, path: tuple) -> list[tuple[tuple, Uncertain]]:
    if isinstance(node, Uncertain):
        return [(path, node)]
    out: list[tuple[tuple, Uncertain]] = []
    if isinstance(node, BaseModel):
        for name in type(node).model_fields:
            out += _walk(getattr(node, name), path + (name,))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            out += _walk(item, path + (i,))
    elif isinstance(node, dict):
        for key, item in node.items():
            out += _walk(item, path + (key,))
    return out


_FACTOR_LABELS = {
    "heat_transfer_factor": "heat-transfer correlation (C)",
    "power_number_factor": "power number (Np)",
    "blend_time_factor": "blend-time correlation",
    "engulfment_factor": "engulfment rate (E)",
    "circulation_factor": "circulating flow (Nc)",
}


_MIXING_FACTORS = ("engulfment_factor", "circulation_factor")


def _label(study: Study, path: tuple) -> str:
    if path[0] == "uncertainty":
        return _FACTOR_LABELS.get(path[-1], path[-1])
    if path[:2] == ("recipe", "reactions"):
        rx = study.recipe.reactions[path[2]]
        name = rx.name or f"reaction {path[2] + 1}"
        return f"{path[-1]} ({name})"
    if path[:2] == ("recipe", "feed"):
        return path[-1].replace("_", " ")
    if path[-2:] == ("jacket", "h_jacket"):
        if path[:2] == ("plant", "vessels"):
            return f"jacket h ({study.plant.vessels[path[2]].name})"
        return f"{'lab' if path[0] == 'lab' else 'plant'} jacket h"
    return ".".join(map(str, path))


def uncertain_inputs(study: Study) -> list[UncertainInput]:
    """All inputs that carry a distribution, with readable, unique labels."""
    found = [(p, u) for p, u in _walk(study, ()) if u.dist != "fixed"]
    if any(p[-1] in _MIXING_FACTORS for p, _ in found) and not Analysis(study).mixing_sensitive:
        # These factors act only on F4/F5; sampling them elsewhere would add inputs that do nothing.
        found = [(p, u) for p, u in found if not (p[0] == "uncertainty" and p[-1] in _MIXING_FACTORS)]
    labels = [_label(study, p) for p, _ in found]
    # Two inputs must never share a label (e.g. two reactions with the same name): the
    # sensitivity table would show rows that cannot be told apart. Fall back to the path.
    labels = [lab if labels.count(lab) == 1 else f"{lab} [{'.'.join(map(str, p))}]"
              for lab, (p, _) in zip(labels, found)]
    return [UncertainInput(p, lab, u) for lab, (p, u) in zip(labels, found)]


def _ppf(u: Uncertain, q: np.ndarray) -> np.ndarray:
    p = u.params
    if u.dist == "normal":
        return stats.norm.ppf(q, loc=p["mean"], scale=p["sd"])
    if u.dist == "lognormal":
        return stats.lognorm.ppf(q, s=math.log(p["gsd"]), scale=p["median"])
    if u.dist == "uniform":
        return stats.uniform.ppf(q, loc=p["low"], scale=p["high"] - p["low"])
    if u.dist == "triangular":
        width = p["high"] - p["low"]
        return stats.triang.ppf(q, c=(p["mode"] - p["low"]) / width, loc=p["low"], scale=width)
    raise ValueError(f"Cannot sample distribution {u.dist!r}")


def sample_matrix(inputs: list[UncertainInput], n: int, seed: int) -> np.ndarray:
    """Latin-hypercube sample, shape (n, len(inputs)), in each input's SI units."""
    if not inputs:
        return np.zeros((n, 0))
    q = qmc.LatinHypercube(d=len(inputs), seed=seed).random(n)
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return np.column_stack([_ppf(inp.value, q[:, j]) for j, inp in enumerate(inputs)])


def apply_sample(study: Study, inputs: list[UncertainInput], row: np.ndarray) -> Study:
    """A copy of ``study`` with each uncertain input fixed at this sample's value."""
    s = study.model_copy(deep=True)
    for inp, value in zip(inputs, row):
        parent: Any = s
        for key in inp.path[:-1]:
            parent = parent[key] if isinstance(parent, (list, dict)) else getattr(parent, key)
        new = Uncertain(nominal=float(value))
        if isinstance(parent, (list, dict)):
            parent[inp.path[-1]] = new
        else:
            setattr(parent, inp.path[-1], new)
    return s


# --------------------------------------------------------------------------- #
# Evaluating one sample (runs in a worker process)
# --------------------------------------------------------------------------- #


def scan_volumes(study: Study) -> list[float]:
    V_lab, V_max = study.lab.V_working, max(study.plant.scales)
    grid = np.geomspace(V_lab, V_max, study.uncertainty.n_points)
    return sorted({float(v) for v in grid} | {V_lab, *map(float, study.plant.scales)})


def critical_from_margins(volumes: list[float], margins: np.ndarray) -> float:
    """First volume where margin < 0, interpolated in log V. 0 = fails at lab, inf = never."""
    if margins[0] < 0:
        return 0.0
    for i in range(1, len(volumes)):
        m0, m1 = margins[i - 1], margins[i]
        if m0 >= 0 > m1:
            lo, hi = math.log10(volumes[i - 1]), math.log10(volumes[i])
            if not (math.isfinite(m0) and math.isfinite(m1)) or m0 == m1:
                return volumes[i]
            return 10 ** (lo + (hi - lo) * m0 / (m0 - m1))
    return math.inf


def evaluate_sample(study: Study, volumes: list[float]) -> dict[str, Any]:
    """Screen one sampled study on the volume grid (no refinement; fast)."""
    analysis = Analysis(study)
    modes = [m for m in MODES if m.applies(analysis)]
    margins = np.empty((len(modes), len(volumes)))
    verdicts = np.empty((len(modes), len(volumes)), dtype=int)
    for j, V in enumerate(volumes):
        ctx = analysis.lab if abs(V - study.lab.V_working) <= 1e-9 * V else ScaleContext(analysis, V)
        for i, mode in enumerate(modes):
            r = evaluate(mode, ctx)
            margins[i, j] = r.margin
            verdicts[i, j] = VERDICT_CODE[r.verdict]
    crit = np.array([critical_from_margins(volumes, margins[i]) for i in range(len(modes))])
    vessels = study.plant.vessels
    v_margins = np.empty((len(modes), len(vessels)))
    v_verdicts = np.empty((len(modes), len(vessels)), dtype=int)
    for j, vessel in enumerate(vessels):
        ctx = ScaleContext(analysis, vessel.V, vessel)
        for i, mode in enumerate(modes):
            r = evaluate(mode, ctx)
            v_margins[i, j] = r.margin
            v_verdicts[i, j] = VERDICT_CODE[r.verdict]
    return {"modes": [m.id for m in modes], "margins": margins, "verdicts": verdicts, "critical": crit,
            "vessel_margins": v_margins, "vessel_verdicts": v_verdicts}


def _worker(args: tuple[int, Study, list[float]]) -> tuple[int, dict[str, Any] | str]:
    index, study, volumes = args
    try:
        return index, evaluate_sample(study, volumes)
    except Exception as exc:  # a sample outside the model's range must not kill the whole run
        return index, f"{type(exc).__name__}: {exc}"


# --------------------------------------------------------------------------- #
# Results and statistics
# --------------------------------------------------------------------------- #


@dataclass
class Sensitivity:
    label: str
    spearman: float  # rank correlation with the output (sign = direction)
    s1: float  # first-order variance share (0-1)


@dataclass
class MonteCarloResult:
    study: Study
    inputs: list[UncertainInput]
    X: np.ndarray  # (n_ok, d) sampled inputs
    volumes: list[float]
    mode_ids: list[str]
    mode_titles: dict[str, str]
    margins: np.ndarray  # (n_ok, modes, volumes)
    verdicts: np.ndarray  # (n_ok, modes, volumes)
    critical: np.ndarray  # (n_ok, modes); 0 = lab, inf = never
    failed_samples: list[str] = field(default_factory=list)
    vessel_names: list[str] = field(default_factory=list)  # actual plant vessels (plant.vessels)
    vessel_margins: np.ndarray | None = None  # (n_ok, modes, vessels)
    vessel_verdicts: np.ndarray | None = None  # (n_ok, modes, vessels)
    seed: int | None = None  # the seed actually used (``run_monte_carlo`` may override the study's)

    def p_interval(self, p: float) -> tuple[float, float]:
        """95 % Wilson interval of a probability estimated from this run's samples."""
        return wilson_interval(p, self.n)

    def p_text(self, p: float) -> str:
        """A probability with its sampling uncertainty, e.g. "68 % (95 % CI 61-74 %)"."""
        lo, hi = self.p_interval(p)
        return f"{p:.0%} (95 % CI {lo:.0%}–{hi:.0%})"

    @property
    def p_half_width(self) -> float:
        """Widest 95 % half-interval of any probability from this run (at p = 0.5)."""
        lo, hi = wilson_interval(0.5, self.n)
        return (hi - lo) / 2

    def p_fail_vessel(self, mode_id: str, name: str) -> float:
        """Probability of FAIL in the actual vessel ``name``."""
        j = self.vessel_names.index(name)
        return float((self.vessel_verdicts[:, self._m(mode_id), j] == VERDICT_CODE["FAIL"]).mean())

    @property
    def n(self) -> int:
        return self.X.shape[0]

    def _m(self, mode_id: str) -> int:
        return self.mode_ids.index(mode_id)

    def p_fail(self, mode_id: str) -> np.ndarray:
        """Probability of FAIL at each scanned volume."""
        return (self.verdicts[:, self._m(mode_id), :] == VERDICT_CODE["FAIL"]).mean(axis=0)

    def p_fail_at(self, mode_id: str, V: float) -> float:
        j = int(np.argmin([abs(math.log(v / V)) for v in self.volumes]))
        return float(self.p_fail(mode_id)[j])

    def critical_quantiles(self, mode_id: str, qs=(0.05, 0.5, 0.95)) -> list[float]:
        """Percentiles of the critical scale (0 = fails at lab, inf = no failure up to the largest vessel).
        Uses sample values directly (no interpolation), so 'never fails' stays inf instead of nan."""
        c = self.critical[:, self._m(mode_id)]
        return [float(np.quantile(c, q, method="inverted_cdf")) for q in qs]

    def p_ever_fails(self, mode_id: str) -> float:
        """Probability that the mode fails at some size up to the largest plant scale."""
        return float(np.isfinite(self.critical[:, self._m(mode_id)]).mean())

    def sensitivity(self, mode_id: str) -> tuple[str, list[Sensitivity]]:
        """Which inputs drive the result. Uses log critical scale when it is defined for most
        samples, otherwise the failure margin at the largest plant vessel."""
        m = self._m(mode_id)
        c = self.critical[:, m]
        finite = np.isfinite(c) & (c > 0)
        if finite.mean() >= 0.8:
            V_lab, V_max = self.study.lab.V_working, max(self.study.plant.scales)
            y = np.log10(np.clip(c, V_lab, V_max * 10))
            y[~np.isfinite(c)] = math.log10(V_max * 10)
            target = "critical scale"
        else:
            y = self.margins[:, m, -1].copy()
            y[~np.isfinite(y)] = np.nanmin(y[np.isfinite(y)]) if np.isfinite(y).any() else 0.0
            target = f"margin at {self.volumes[-1]:.3g} m³"
        out = []
        for j, inp in enumerate(self.inputs):
            x = self.X[:, j]
            rho = float(stats.spearmanr(x, y).statistic) if np.ptp(x) > 0 and np.ptp(y) > 0 else 0.0
            out.append(Sensitivity(inp.label, 0.0 if math.isnan(rho) else rho, first_order_index(x, y)))
        out.sort(key=lambda s: s.s1, reverse=True)
        return target, out


def wilson_interval(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion ``p`` estimated from ``n`` samples. Unlike p ± z·se it
    stays inside [0, 1] and does not collapse to zero width when no sample (or every sample) fails.
    Treats the samples as independent; Latin hypercube sampling is usually no less precise."""
    if n <= 0:
        return 0.0, 1.0
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def first_order_index(x: np.ndarray, y: np.ndarray, bins: int | None = None) -> float:
    """First-order Sobol index Var(E[y|x]) / Var(y), estimated from given data by binning x.

    The raw binned estimate is biased upwards by about (bins - 1) / (n - 1) even for an input
    with no effect; that bias is subtracted so irrelevant inputs read close to 0.
    """
    n = len(x)
    var = float(np.var(y))
    if n < 10 or var <= 0 or np.ptp(x) == 0:
        return 0.0
    bins = bins or max(5, min(20, n // 10))
    order = np.argsort(x)
    groups = np.array_split(y[order], bins)
    means = np.array([g.mean() for g in groups])
    sizes = np.array([len(g) for g in groups])
    raw = float(np.sum(sizes * (means - y.mean()) ** 2) / n / var)
    bias = (bins - 1) / (n - 1)
    s1 = (raw - bias) / (1.0 - bias)
    return max(0.0, min(1.0, s1))


def default_workers(n: int) -> int:
    """Worker processes: one per physical core (approx. half the logical CPUs), at least 4 samples each."""
    cores = max(1, (os.cpu_count() or 2) // 2)
    return max(1, min(cores, n // 4))


def run_monte_carlo(
    study: Study,
    samples: int | None = None,
    seed: int | None = None,
    workers: int | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> MonteCarloResult:
    """Run the Monte Carlo screen. ``progress(done, total)`` is called as samples finish."""
    n = samples or study.uncertainty.samples
    seed = study.uncertainty.seed if seed is None else seed
    inputs = uncertain_inputs(study)
    X = sample_matrix(inputs, n, seed)
    volumes = scan_volumes(study)
    jobs = [(i, apply_sample(study, inputs, X[i]), volumes) for i in range(n)]

    results: dict[int, dict[str, Any] | str] = {}
    workers = workers if workers is not None else default_workers(n)
    if workers > 1:
        # One numerical thread per worker process; otherwise BLAS/OpenMP pools oversubscribe the CPU.
        for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ.setdefault(var, "1")
    if workers <= 1:
        for k, job in enumerate(jobs, start=1):
            i, res = _worker(job)
            results[i] = res
            if progress:
                progress(k, n)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_worker, job) for job in jobs]
            for k, fut in enumerate(as_completed(futures), start=1):
                i, res = fut.result()
                results[i] = res
                if progress:
                    progress(k, n)

    ok = [i for i in range(n) if isinstance(results[i], dict)]
    failed = [f"sample {i}: {results[i]}" for i in range(n) if not isinstance(results[i], dict)]
    if not ok:
        raise RuntimeError("Every Monte Carlo sample failed:\n" + "\n".join(failed[:5]))
    first = results[ok[0]]
    mode_ids = first["modes"]  # type: ignore[index]
    titles = {m.id: m.title for m in MODES}
    return MonteCarloResult(
        study=study, inputs=inputs, X=X[ok], volumes=volumes, mode_ids=mode_ids,
        mode_titles={m: titles[m] for m in mode_ids},
        margins=np.stack([results[i]["margins"] for i in ok]),  # type: ignore[index]
        verdicts=np.stack([results[i]["verdicts"] for i in ok]),  # type: ignore[index]
        critical=np.stack([results[i]["critical"] for i in ok]),  # type: ignore[index]
        failed_samples=failed,
        vessel_names=[v.name for v in study.plant.vessels],
        vessel_margins=np.stack([results[i]["vessel_margins"] for i in ok]),  # type: ignore[index]
        vessel_verdicts=np.stack([results[i]["vessel_verdicts"] for i in ok]),  # type: ignore[index]
        seed=seed,
    )
