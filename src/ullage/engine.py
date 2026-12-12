"""Scale scan: evaluate every failure mode from lab to plant and find critical scales."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Literal

import numpy as np
from scipy.optimize import brentq

from ullage.context import Analysis, ScaleContext
from ullage.evaluators import MODES, FailureMode, FailureResult, evaluate
from ullage.schema import Study


@dataclass(frozen=True)
class CriticalScale:
    """Where a failure mode's margin first drops below zero.

    status: "lab"  -> already failing at lab scale
            "at"   -> first fails at volume V (between two scanned sizes, refined)
            "none" -> no failure up to the largest plant scale
    """

    status: Literal["lab", "at", "none"]
    V: float | None = None


@dataclass
class ScanResult:
    study: Study
    analysis: Analysis
    volumes: list[float]
    contexts: dict[float, ScaleContext]
    modes: list[FailureMode]
    results: dict[str, list[FailureResult]]
    critical: dict[str, CriticalScale]
    # Actual plant vessels (plant.vessels), screened with their own geometry. The critical
    # scale above refers to the geometrically similar family; these are verdicts per vessel.
    vessel_contexts: dict[str, ScaleContext] = field(default_factory=dict)
    vessel_results: dict[str, dict[str, FailureResult]] = field(default_factory=dict)

    def vessel(self, mode_id: str, name: str) -> FailureResult:
        """Result for the actual vessel ``name`` (from ``plant.vessels``)."""
        return self.vessel_results[name][mode_id]

    def at(self, mode_id: str, V: float) -> FailureResult:
        """Result at scanned volume V (matched to 1e-6 relative, so 0.1 finds "100 L")."""
        for i, v in enumerate(self.volumes):
            if math.isclose(v, V, rel_tol=1e-6):
                return self.results[mode_id][i]
        raise KeyError(f"{V} m³ was not scanned; scanned volumes are in .volumes")


def _scale_series(study: Study) -> list[float]:
    V_lab = study.lab.V_working
    V_max = max(study.plant.scales)
    grid = np.geomspace(V_lab, V_max, study.n_points)
    return sorted({float(v) for v in grid} | {V_lab, *map(float, study.plant.scales)})


def run_study(study: Study, progress: Callable[[int, int], None] | None = None) -> ScanResult:
    """Every failure mode at every vessel size. ``progress(done, total)`` is called after each
    (mode, size) check, for a progress bar."""
    analysis = Analysis(study)
    volumes = _scale_series(study)
    cache: dict[float, ScaleContext] = {study.lab.V_working: analysis.lab}

    def context(V: float) -> ScaleContext:
        if V not in cache:
            cache[V] = ScaleContext(analysis, V)
        return cache[V]

    modes = [m for m in MODES if m.applies(analysis)]
    results: dict[str, list[FailureResult]] = {}
    critical: dict[str, CriticalScale] = {}
    total, done = len(modes) * len(volumes), 0
    for mode in modes:
        series = []
        for V in volumes:
            series.append(evaluate(mode, context(V)))
            done += 1
            if progress is not None:
                progress(done, total)
        results[mode.id] = series
        critical[mode.id] = _critical_scale(mode, series, context)

    vessel_contexts = {v.name: ScaleContext(analysis, v.V, v) for v in study.plant.vessels}
    vessel_results = {name: {m.id: evaluate(m, ctx) for m in modes} for name, ctx in vessel_contexts.items()}
    return ScanResult(study, analysis, volumes, {V: context(V) for V in volumes}, modes, results, critical,
                      vessel_contexts, vessel_results)


def _critical_scale(mode: FailureMode, series: list[FailureResult], context) -> CriticalScale:
    if series[0].margin < 0:
        return CriticalScale("lab")
    for prev, cur in zip(series, series[1:]):
        if prev.margin >= 0 > cur.margin:
            def g(logV: float) -> float:
                m = mode.evaluate(context(10.0**logV)).margin
                return m if math.isfinite(m) else math.copysign(1e9, m)

            lo, hi = math.log10(prev.V), math.log10(cur.V)
            try:
                logV = brentq(g, lo, hi, xtol=0.002)  # ~0.5 % in volume
            except ValueError:
                logV = hi
            return CriticalScale("at", 10.0**logV)
    return CriticalScale("none")
