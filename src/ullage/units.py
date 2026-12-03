"""Reading quantities with units from input files.

Inputs may be written as strings with units ("25 °C", "2 h", "45 kJ/mol",
"1.2 L/mol/s") or as bare numbers. Bare numbers are read in the field's
*bare unit*: degrees Celsius for temperatures, rpm for agitator speed, and SI
for everything else. Internally everything is SI (temperatures in kelvin).
"""

from __future__ import annotations

import re

import pint

ureg = pint.UnitRegistry()
Q_ = ureg.Quantity

_NUMBER_THEN_UNIT = re.compile(
    r"^\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*(.*?)\s*$"
)
# "m3" -> "m**3", "W/m2/K" -> "W/m**2/K"
_TRAILING_POWER = re.compile(r"(?<=[A-Za-z])([23])(?![\d.])")


def _normalise_unit(unit: str) -> str:
    unit = (
        unit.replace("°C", "degC")
        .replace("°F", "degF")
        .replace("³", "3")
        .replace("²", "2")
    )
    return _TRAILING_POWER.sub(r"**\1", unit)


def parse(value: object, si_unit: str, bare_unit: str | None = None) -> float:
    """Convert ``value`` to a float in ``si_unit``.

    ``si_unit="base"`` converts to pint base units, for quantities whose
    dimensions vary (such as rate constants of different reaction orders).

    Raises ValueError for anything unreadable (never TypeError): pydantic turns a ValueError
    into a readable validation error, but lets a TypeError escape as a crash.
    """
    if isinstance(value, bool):
        raise ValueError(f"Expected a quantity, got {value!r}")
    if isinstance(value, (int, float)):
        if bare_unit is None or si_unit == "base" or bare_unit == si_unit:
            return float(value)
        return float(Q_(float(value), bare_unit).to(si_unit).magnitude)
    if isinstance(value, str):
        match = _NUMBER_THEN_UNIT.match(value)
        if not match:
            raise ValueError(f"Cannot read quantity {value!r}: expected a number then a unit")
        number, unit = float(match.group(1)), _normalise_unit(match.group(2))
        if not unit:
            return parse(number, si_unit, bare_unit)
        try:
            quantity = Q_(number, unit)
            if si_unit == "base":
                return float(quantity.to_base_units().magnitude)
            return float(quantity.to(si_unit).magnitude)
        except pint.errors.DimensionalityError as exc:
            raise ValueError(f"{value!r} has the wrong kind of unit (expected {si_unit})") from exc
        except pint.errors.UndefinedUnitError as exc:
            raise ValueError(f"Unknown unit in {value!r}") from exc
    raise ValueError(f"Expected a number or a string with units, got {value!r}")


def format_volume(V: float) -> str:
    """Human-friendly volume: litres below 1 m³, cubic metres above."""
    if V < 1.0:
        litres = V * 1000.0
        return f"{litres:.3g} L"
    return f"{V:.3g} m³"


def to_celsius(T: float) -> float:
    return T - 273.15
