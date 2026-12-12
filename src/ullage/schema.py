"""Input models: the study file a user writes, validated with pydantic.

A *study* is a lab recipe (scale-independent), the lab vessel it was run in,
and the plant scales to screen. Amounts are given as concentrations and volume
fractions, so the same recipe applies at every scale.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import (AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator,
                      model_validator)

from ullage.units import parse

# --------------------------------------------------------------------------- #
# Quantity field types
# --------------------------------------------------------------------------- #


def _fixed(si_unit: str, bare_unit: str | None = None):
    return Annotated[float, BeforeValidator(lambda v: parse(v, si_unit, bare_unit))]


_DIST_PARAMS = {
    "normal": ("mean", "sd"),
    "lognormal": ("median", "gsd"),
    "uniform": ("low", "high"),
    "triangular": ("low", "mode", "high"),
}


class Uncertain(BaseModel):
    """A value that may carry an uncertainty distribution.

    v0.1 uses only ``nominal``; the distribution is stored for Monte Carlo (v0.3).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    nominal: float
    dist: Literal["fixed", "normal", "lognormal", "uniform", "triangular"] = "fixed"
    params: dict[str, float] = Field(default_factory=dict)

    def __float__(self) -> float:
        return self.nominal


def _to_uncertain(si_unit: str, bare_unit: str | None):
    def convert(value: object) -> object:
        if isinstance(value, Uncertain):
            return value
        if isinstance(value, dict) and "dist" in value:
            dist = value["dist"]
            if dist not in _DIST_PARAMS:
                raise ValueError(f"Unknown distribution {dist!r}; use one of {sorted(_DIST_PARAMS)}")
            keys = _DIST_PARAMS[dist]
            unknown = set(value) - {"dist", *keys}
            missing = [k for k in keys if k not in value]
            if missing or unknown:
                raise ValueError(f"A {dist} distribution needs exactly {keys}")
            params = {
                k: float(value[k]) if k == "gsd" else parse(value[k], si_unit, bare_unit)
                for k in keys
            }
            if dist == "normal" and params["sd"] <= 0:
                raise ValueError("sd must be positive")
            if dist == "lognormal" and params["gsd"] <= 1:
                raise ValueError("gsd (geometric standard deviation) must be greater than 1")
            if dist in ("uniform", "triangular") and not params["low"] < params["high"]:
                raise ValueError("low must be less than high")
            nominal = {
                "normal": lambda p: p["mean"],
                "lognormal": lambda p: p["median"],
                "uniform": lambda p: 0.5 * (p["low"] + p["high"]),
                "triangular": lambda p: p["mode"],
            }[dist](params)
            return Uncertain(nominal=nominal, dist=dist, params=params)
        return Uncertain(nominal=parse(value, si_unit, bare_unit))

    return convert


def _uncertain(si_unit: str, bare_unit: str | None = None):
    return Annotated[Uncertain, BeforeValidator(_to_uncertain(si_unit, bare_unit))]


def _absolute(v: float) -> float:
    if v <= 0:
        raise ValueError("is at or below absolute zero (-273.15 °C)")
    return v


# Absolute temperature: a negative kelvin value is a typo, and the solvers fail on it far from the input.
Temperature = Annotated[float, BeforeValidator(lambda v: parse(v, "K", "degC")), AfterValidator(_absolute)]
Volume = _fixed("m**3")
Concentration = _fixed("mol/m**3")
Time = _fixed("s")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- #
# Recipe (scale-independent)
# --------------------------------------------------------------------------- #


class Properties(_Model):
    """Liquid properties of the reaction mixture (assumed constant)."""

    rho: _fixed("kg/m**3")
    cp: _fixed("J/kg/K")
    mu: _fixed("Pa*s")
    k: _fixed("W/m/K")


class Reaction(_Model):
    """Power-law reaction ``r = k(T) * prod(C_i ** order_i)`` in mol/m³/s.

    ``dH`` is per mole of reaction extent (negative = exothermic).
    """

    name: str = ""
    stoich: dict[str, float]
    orders: dict[str, float] | None = None
    k_ref: _uncertain("base")
    T_ref: Temperature
    Ea: _uncertain("J/mol")
    dH: _uncertain("J/mol")

    @field_validator("k_ref")
    @classmethod
    def _check_k(cls, v: Uncertain) -> Uncertain:
        if v.nominal <= 0:
            raise ValueError("must be greater than zero")
        return v

    @model_validator(mode="after")
    def _check(self) -> "Reaction":
        if not any(v < 0 for v in self.stoich.values()):
            raise ValueError(f"Reaction {self.name!r} has no reactants (negative coefficients)")
        if self.orders is not None:
            extra = set(self.orders) - set(self.stoich)
            if extra:
                raise ValueError(f"Reaction {self.name!r}: orders given for species not in stoich: {extra}")
        return self

    def rate_orders(self) -> dict[str, float]:
        """Explicit orders, or elementary orders from the stoichiometry."""
        if self.orders is not None:
            return dict(self.orders)
        return {s: -v for s, v in self.stoich.items() if v < 0}


class Feed(_Model):
    """A dosed feed (semibatch). Volume fraction = feed volume / final working volume."""

    concentrations: dict[str, Concentration]
    volume_fraction: float = Field(gt=0, lt=1)
    dosing_time: _uncertain("s")
    T_feed: Temperature | None = None

    @field_validator("dosing_time")
    @classmethod
    def _check_dosing(cls, v: Uncertain) -> Uncertain:
        if v.nominal <= 0:
            raise ValueError("must be longer than zero")
        return v


class Decomposition(_Model):
    """Thermal stability of the reaction mass: give T_D24 directly, or an
    Arrhenius heat-release rate (from DSC/ARC) to compute it."""

    T_D24: Temperature | None = None
    q_ref: _fixed("W/kg") | None = None
    T_ref: Temperature | None = None
    Ea: _fixed("J/mol") | None = None

    @model_validator(mode="after")
    def _check(self) -> "Decomposition":
        arrhenius = (self.q_ref, self.T_ref, self.Ea)
        if self.T_D24 is None and any(v is None for v in arrhenius):
            raise ValueError("decomposition needs T_D24, or all of q_ref, T_ref and Ea")
        return self


class Gas(_Model):
    """A reactant supplied from a gas phase (F6), such as hydrogen or oxygen.

    In the kinetic runs its dissolved concentration is held at saturation, as if the lab had no
    mass-transfer limitation; F6 then checks whether each vessel can transfer gas that fast.
    Leave the species out of ``initial`` and ``feed``."""

    species: str = Field(min_length=1)
    C_sat: Concentration = Field(gt=0, description="Saturation concentration at process conditions")
    superficial_velocity: _fixed("m/s") = Field(gt=0, description="Gas flow / vessel cross-section, at the lab")
    coalescing: bool = Field(default=True, description="Water-like (true) or electrolyte, non-coalescing (false)")
    scaleup: Literal["constant_superficial_velocity", "constant_vvm"] = "constant_superficial_velocity"


class Solids(_Model):
    """Suspended solid particles (F7), denser than the liquid."""

    d_p: _fixed("m") = Field(gt=0, description="Particle diameter")
    rho_s: _fixed("kg/m**3") = Field(gt=0, description="Particle density")
    loading: float = Field(gt=0, description="kg solid per 100 kg liquid (Zwietering's X)")


class HeatUp(_Model):
    """Bringing the initial charge from its charging temperature to T_process (F9)."""

    T_start: Temperature
    T_medium: Temperature = Field(description="Heating (or cooling) medium temperature in the jacket")
    max_time: Time = Field(gt=0, description="Longest acceptable heat-up time")


class Recipe(_Model):
    T_process: Temperature
    MTT: Temperature
    # open: MTT is the boiling point and the batch cannot exceed it (it refluxes).
    # closed: MTT is the temperature at the pressure limit; nothing caps the temperature.
    system: Literal["open", "closed"] = "open"
    properties: Properties
    reactions: list[Reaction] = Field(min_length=1)
    initial: dict[str, Concentration]
    feed: Feed | None = None
    # The batch ends when the limiting reactant of the main reaction reaches `completion`
    # conversion, or after `hold_time` past the end of dosing, whichever comes first.
    completion: float = Field(default=0.99, gt=0, lt=1)
    hold_time: Time = Field(default=8 * 3600.0, gt=0, description="Maximum hold after dosing")
    decomposition: Decomposition | None = None
    gas: Gas | None = None
    solids: Solids | None = None
    heat_up: HeatUp | None = None

    @model_validator(mode="after")
    def _check_gas(self) -> "Recipe":
        if self.gas is None:
            return self
        g = self.gas.species
        if not any(rx.stoich.get(g, 0) < 0 for rx in self.reactions):
            raise ValueError(f"gas species {g!r} is not a reactant of any reaction")
        if g in self.initial or (self.feed is not None and g in self.feed.concentrations):
            raise ValueError(f"gas species {g!r} is supplied from the gas: leave it out of initial and feed")
        return self

    @property
    def mode(self) -> Literal["batch", "semibatch"]:
        return "semibatch" if self.feed is not None else "batch"

    @property
    def species(self) -> list[str]:
        names: list[str] = []
        for rx in self.reactions:
            names.extend(rx.stoich)
        names.extend(self.initial)
        if self.feed:
            names.extend(self.feed.concentrations)
        return list(dict.fromkeys(names))


# --------------------------------------------------------------------------- #
# Vessels
# --------------------------------------------------------------------------- #

ImpellerType = Literal["rushton", "pitched_blade", "hydrofoil", "retreat_curve"]


class Impeller(_Model):
    type: ImpellerType
    D_over_T: float = Field(gt=0, lt=1)
    Np: float | None = Field(default=None, gt=0, description="Override turbulent power number")
    C_h: float | None = Field(default=None, gt=0, description="Override heat-transfer constant")
    Nc: float | None = Field(
        default=None, gt=0, description="Override circulation number: circulating flow = Nc·N·D³"
    )
    S_js: float | None = Field(
        default=None, gt=0, description="Zwietering constant S for this impeller and geometry (needed for solids, F7)"
    )


class Jacket(_Model):
    T_coolant_min: Temperature
    T_coolant_max: Temperature | None = None
    h_jacket: _uncertain("W/m**2/K") = Uncertain(nominal=1000.0)
    wall_thickness: _fixed("m") = 0.010
    wall_k: _fixed("W/m/K") = 16.0
    fouling: _fixed("m**2*K/W") = 2.0e-4
    # Known overall coefficient (measured, vendor or published). When set it replaces the
    # film-coefficient correlations and the wall/fouling/jacket-side terms above.
    U: _fixed("W/m**2/K") | None = Field(default=None, gt=0)


class FeedPoint(_Model):
    """Where the feed enters, described by the turbulence a fed fluid element meets (F4, F5).

    ``eps_ratio`` is the local energy dissipation rate at the feed point over the vessel mean
    (P/(ρV)). The default, 1, suits impellers with a fairly even dissipation, such as a
    retreat curve in a baffled glass-lined vessel (Verschuren 2001). Near a Rushton turbine
    it is several times higher, in the bulk far from it much lower.

    ``path`` optionally gives the regions the fed element passes through, as
    ``[eps_ratio, duration]`` pairs with the duration in circulation times; the last region
    lasts until the element has reacted. Durations in circulation times stay the same across
    a geometrically similar family. When given, it replaces ``eps_ratio``.
    """

    eps_ratio: float = Field(default=1.0, gt=0)
    path: list[tuple[float, float]] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _check(self) -> "FeedPoint":
        if self.path is not None and any(r <= 0 or d < 0 for r, d in self.path):
            raise ValueError("feed_point.path needs positive eps ratios and non-negative durations")
        return self


class VesselDesign(_Model):
    """A vessel family; geometry follows from working volume at fixed ratios."""

    H_over_T: float = Field(default=1.0, gt=0)
    impeller: Impeller
    jacket: Jacket
    feed_point: FeedPoint = FeedPoint()


class Lab(VesselDesign):
    V_working: Volume = Field(gt=0)
    N: _fixed("revolution/second", "rpm") = Field(gt=0)
    UA: _fixed("W/K") | None = Field(default=None, gt=0, description="Measured lab UA at full volume")


ScaleUpRule = Literal["constant_P_per_V", "constant_tip_speed", "constant_N", "constant_blend_time"]
Length = _fixed("m")


class PlantVessel(_Model):
    """An actual vessel, screened with its own geometry instead of the geometrically similar family.

    Real plants use the vessels they have, often part-filled; the area per volume then differs
    from the similar family. Unset fields fall back to ``plant.vessel`` (or the lab design).
    Flat-base approximation, as for the family.
    """

    name: str = Field(min_length=1)
    V: Volume = Field(gt=0, description="Batch (liquid) volume in this vessel")
    T: Length = Field(gt=0, description="Inside diameter")
    jacket_height: Length | None = Field(
        default=None, gt=0, description="Jacketed wall height above the base; default: the whole wetted wall"
    )
    N: _fixed("revolution/second", "rpm") | None = Field(
        default=None, gt=0, description="Fixed agitator speed; default: the plant scale-up rule"
    )
    impeller: Impeller | None = None
    jacket: Jacket | None = None


class Plant(_Model):
    scales: list[Volume] = Field(min_length=1)
    vessel: VesselDesign | None = None
    vessels: list[PlantVessel] = Field(default_factory=list)
    scaleup_rule: ScaleUpRule = "constant_P_per_V"
    max_tip_speed: _fixed("m/s") | None = Field(default=None, gt=0)
    max_P_per_V: _fixed("W/m**3") | None = None


class Criteria(_Model):
    """Thresholds. Values marked 'project default' are screening choices, not literature."""

    heat_ratio_warn: float = 0.8  # project default
    heat_ratio_fail: float = 1.0  # physical limit
    stoessel_max_class: int = Field(default=2, ge=1, le=5)
    td24_margin_warn: float = Field(default=10.0, ge=0)  # K, MTSR this close to T_D24 -> WARN (project default)
    macromixing_factor: float = 8.0  # t_half >= 8 * blend time (The Chemical Engineer, Rules of Thumb)
    accumulation_warn: float = 0.25  # project default
    accumulation_fail: float = 0.5  # project default
    # F4: product distribution stops depending on the feed time beyond 50-80 circulation times
    # (Verschuren 2001, third Bourne reaction); 80 is the conservative end.
    mesomixing_factor: float = Field(default=80.0, gt=0)
    # F5: fall in selectivity from the lab value, as a fraction of the fed reagent (project defaults)
    selectivity_drop_warn: float = Field(default=0.01, ge=0)
    selectivity_drop_fail: float = Field(default=0.03, gt=0)
    controller_gain: float = Field(default=5.0, gt=0)
    # F6: peak gas demand over the largest transfer rate kLa·C_sat. For a reaction first order in the
    # dissolved gas, the rate falls to 1/(1 + ratio) of its saturated value (project defaults).
    gas_ratio_warn: float = Field(default=0.1, gt=0)
    gas_ratio_fail: float = Field(default=0.5, gt=0)
    # F7: agitator speed over the just-suspended speed; below 1 solids settle (Zwietering's definition)
    suspension_ratio_warn: float = Field(default=1.2, ge=1)  # project default
    # F9: heat-up time over the acceptable time (warning level, project default)
    heat_up_warn: float = Field(default=0.8, gt=0, le=1)


def _factor(gsd: float) -> Uncertain:
    return Uncertain(nominal=1.0, dist="lognormal", params={"median": 1.0, "gsd": gsd})


class UncertaintySettings(_Model):
    """Monte Carlo settings and model (correlation) uncertainty.

    The three factors multiply the library correlations. Their median is 1, so a normal
    (deterministic) run is unchanged. Default spreads are project defaults based on the
    verification log (docs/verification.md):
      * heat transfer: published jacket constants differ up to ~3x  -> gsd 1.35 (95 %: x/÷ 1.8)
      * power number: turbulent values 5.0-5.5 for a Rushton turbine -> gsd 1.08 (95 %: x/÷ 1.16)
      * blend time: Grenville fit reported within ~10 %            -> gsd 1.10 (95 %: x/÷ 1.2)
      * engulfment rate (F5): the local dissipation at the feed is known to about a factor 2
        (Verschuren 2001 flow maps), and E goes as its square root     -> gsd 1.20 (95 %: x/÷ 1.43)
      * circulating flow (F4, F5): circulation ratio 2-4 around 3, one source -> gsd 1.20
    The last two apply only to studies where F4/F5 run (a fast, competing semibatch feed).
    """

    samples: int = Field(default=200, ge=10, le=5000)
    seed: int = 1
    n_points: int = Field(default=15, ge=5, le=60, description="Vessel sizes per sample")
    heat_transfer_factor: _uncertain("dimensionless") = _factor(1.35)
    power_number_factor: _uncertain("dimensionless") = _factor(1.08)
    blend_time_factor: _uncertain("dimensionless") = _factor(1.10)
    engulfment_factor: _uncertain("dimensionless") = _factor(1.20)
    circulation_factor: _uncertain("dimensionless") = _factor(1.20)


class Study(_Model):
    name: str = "study"
    description: str = ""
    recipe: Recipe
    lab: Lab
    plant: Plant
    criteria: Criteria = Criteria()
    uncertainty: UncertaintySettings = UncertaintySettings()
    n_points: int = Field(default=25, ge=3, le=200)

    @model_validator(mode="after")
    def _check(self) -> "Study":
        too_small = [V for V in self.plant.scales if V <= self.lab.V_working]
        too_small += [v.V for v in self.plant.vessels if v.V <= self.lab.V_working]
        if too_small:
            raise ValueError("every plant scale and vessel must be larger than the lab working volume")
        names = [v.name for v in self.plant.vessels]
        if len(set(names)) != len(names):
            raise ValueError("plant vessel names must be unique")
        if self.recipe.solids is not None:
            impellers = [("lab", self.lab.impeller), ("plant.vessel", self.plant_design.impeller)]
            impellers += [(f"plant vessel {v.name}", v.impeller) for v in self.plant.vessels if v.impeller]
            missing = [where for where, imp in impellers if imp.S_js is None]
            if missing:
                raise ValueError("recipe.solids needs the Zwietering constant impeller.S_js for: " + ", ".join(missing))
        return self

    @property
    def plant_design(self) -> VesselDesign:
        return self.plant.vessel or self.lab

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Study":
        with open(path, encoding="utf-8") as fh:
            return cls.model_validate(yaml.safe_load(fh))
