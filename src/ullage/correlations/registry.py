"""Correlation registry with citations and validity ranges.

Every engineering correlation is registered with its source and the range of
inputs it was fitted on. Calling one outside that range records a warning, so
results built on extrapolation are never silent. ``registry()`` lists every
correlation, which feeds the methods table in the paper.
"""

from __future__ import annotations

import inspect
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from typing import Callable, Iterator, Literal

# TODO-verify:   not yet confirmed by an independent source
# cross-checked: agrees with two or more independent open sources (see docs/verification.md)
# verified:      checked by the author against the primary source (book/paper page)
Status = Literal["verified", "cross-checked", "TODO-verify"]


@dataclass(frozen=True)
class CorrelationInfo:
    name: str
    source: str
    valid: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    status: Status = "TODO-verify"
    notes: str = ""


_REGISTRY: dict[str, CorrelationInfo] = {}
_WARNINGS: ContextVar[list[str] | None] = ContextVar("ullage_warnings", default=None)


def _record(message: str) -> None:
    sink = _WARNINGS.get()
    if sink is not None:
        sink.append(message)


def record_warning(message: str) -> None:
    """Record a validity warning from inside a correlation (e.g. a range that depends on an option)."""
    _record(message)


@contextmanager
def collect_warnings() -> Iterator[list[str]]:
    """Collect validity warnings raised by correlations inside the block."""
    sink: list[str] = []
    token = _WARNINGS.set(sink)
    try:
        yield sink
    finally:
        _WARNINGS.reset(token)


@contextmanager
def suppress_warnings() -> Iterator[None]:
    """Ignore validity warnings (used inside numerical solvers)."""
    token = _WARNINGS.set(None)
    try:
        yield
    finally:
        _WARNINGS.reset(token)


def _fmt_range(lo: float | None, hi: float | None) -> str:
    lo_s = "-inf" if lo is None else f"{lo:g}"
    hi_s = "inf" if hi is None else f"{hi:g}"
    return f"[{lo_s}, {hi_s}]"


def correlation(
    name: str,
    source: str,
    valid: dict[str, tuple[float | None, float | None]] | None = None,
    status: Status = "TODO-verify",
    notes: str = "",
) -> Callable[[Callable], Callable]:
    """Register ``fn`` as a correlation. ``valid`` maps argument names to (low, high)."""
    info = CorrelationInfo(name, source, dict(valid or {}), status, notes)
    if name in _REGISTRY:
        raise ValueError(f"Correlation {name!r} registered twice")
    _REGISTRY[name] = info

    def decorate(fn: Callable) -> Callable:
        signature = inspect.signature(fn)
        for arg in info.valid:
            if arg not in signature.parameters:
                raise ValueError(f"{name}: validity range given for unknown argument {arg!r}")

        @wraps(fn)
        def wrapper(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            for arg, (lo, hi) in info.valid.items():
                x = bound.arguments.get(arg)
                if x is None:
                    continue
                if (lo is not None and x < lo) or (hi is not None and x > hi):
                    _record(
                        f"{name}: {arg} = {x:.3g} is outside the fitted range "
                        f"{_fmt_range(lo, hi)} (extrapolated)"
                    )
            return fn(*args, **kwargs)

        wrapper.info = info  # type: ignore[attr-defined]
        return wrapper

    return decorate


def registry() -> list[CorrelationInfo]:
    return sorted(_REGISTRY.values(), key=lambda c: c.name)


def registry_markdown() -> str:
    lines = [
        "| Correlation | Source | Valid range | Status |",
        "|---|---|---|---|",
    ]
    for c in registry():
        ranges = "; ".join(f"{k} in {_fmt_range(*v)}" for k, v in c.valid.items()) or "-"
        lines.append(f"| `{c.name}` | {c.source} | {ranges} | {c.status} |")
    return "\n".join(lines)
