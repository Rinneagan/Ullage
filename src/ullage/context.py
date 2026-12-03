"""Everything computed for one vessel size: geometry, agitation, heat transfer, simulation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

from scipy.optimize import brentq

from ullage.correlations import collect_warnings, suppress_warnings
from ullage.correlations.blending import blend_time
from ullage.correlations.heat_transfer import inside_film_coefficient, overall_U
from ullage.correlations.power import power, power_number, reynolds
from ullage.geometry import Geometry, actual_geometry, vessel_geometry
from ullage.kinetics import KineticModel, SimResult, simulate
from ullage.safety import td24
from ullage.schema import PlantVessel, Study, VesselDesign


class Analysis:
    """Scale-independent results shared by every scale (kinetics, isothermal run, T_D24)."""

    def __init__(self, study: Study):
        self.study = study
        self.recipe = study.recipe
        self.model = KineticModel(study.recipe)
        # Isothermal, perfectly mixed batch per 1 m³ of final volume. Amounts and heat
        # scale linearly with volume; timescales and fractions are scale-independent.
        self.iso = simulate(study.recipe, self.model, V_final=1.0, mode="isothermal")
        self.T_D24 = td24(study.recipe.decomposition, study.recipe.properties.cp)
        self.lab = ScaleContext(self, study.lab.V_working)


@dataclass(frozen=True)
class Agitation:
    N: float  # rev/s
    Re: float
    Np: float
    P: float  # W
    P_per_V: float  # W/m³
    tip_speed: float  # m/s
    blend_time: float  # s, 95 %
    note: str = ""


def _agitation(N: float, geom: Geometry, design: VesselDesign, study: Study, note: str = "") -> Agitation:
    p = study.recipe.properties
    imp = design.impeller
    u = study.uncertainty  # model-uncertainty factors (median 1; sampled in Monte Carlo runs)
    Re = reynolds(p.rho, N, geom.D, p.mu)
    Np = power_number(Re, imp.type, imp.Np) * u.power_number_factor.nominal
    P = power(Np, p.rho, N, geom.D)
    theta = blend_time(N, Np, Re, geom.D, geom.T, geom.H_over_T) * u.blend_time_factor.nominal
    return Agitation(N, Re, Np, P, P / geom.V_working, math.pi * geom.D * N, theta, note)


def _solve_speed(f, target: float) -> float:
    """Find N (rev/s) with f(N) = target, f monotonic in N."""
    g = lambda lnN: math.log(f(math.exp(lnN)) / target)  # noqa: E731
    lo, hi = math.log(1e-4), math.log(1e3)
    if g(lo) * g(hi) > 0:
        raise ValueError("Could not find an agitator speed meeting the scale-up rule")
    return math.exp(brentq(g, lo, hi, xtol=1e-10))


class ScaleContext:
    """One vessel: a member of the geometrically similar family at volume ``V``, or, with
    ``vessel``, an actual plant vessel holding ``vessel.V``."""

    def __init__(self, analysis: Analysis, V: float, vessel: PlantVessel | None = None):
        study = analysis.study
        self.analysis = analysis
        self.study = study
        self.vessel = vessel
        if vessel is not None:
            V = vessel.V
        self.V = V
        self.is_lab = vessel is None and V <= study.lab.V_working * (1 + 1e-9)
        if vessel is not None:
            base = study.plant_design
            impeller = vessel.impeller or base.impeller
            self.geom = actual_geometry(vessel, impeller.D_over_T)
            self.design: VesselDesign = VesselDesign(
                H_over_T=self.geom.H_over_T, impeller=impeller, jacket=vessel.jacket or base.jacket
            )
        else:
            self.design = study.lab if self.is_lab else study.plant_design
            self.geom = vessel_geometry(V, self.design)
        props = study.recipe.properties

        with collect_warnings() as warnings:
            if self.is_lab:
                N, note = study.lab.N, ""
            elif vessel is not None and vessel.N is not None:
                N, note = vessel.N, "fixed agitator speed"
            else:
                N, note = self._plant_speed()
            self.agitation = _agitation(N, self.geom, self.design, study, note)
            Pr = props.cp * props.mu / props.k
            jacket = self.design.jacket
            self.h_inside = inside_film_coefficient(
                self.agitation.Re, Pr, props.k, self.geom.T, self.design.impeller.type, self.design.impeller.C_h
            ) * study.uncertainty.heat_transfer_factor.nominal
            if jacket.U is not None:  # known overall coefficient overrides the correlations
                self.U = jacket.U
            else:
                self.U = overall_U(
                    self.h_inside, jacket.h_jacket.nominal, jacket.wall_thickness, jacket.wall_k, jacket.fouling
                )
        self.warnings = list(dict.fromkeys(warnings))

    # -- agitation scale-up ------------------------------------------------- #

    def _plant_speed(self) -> tuple[float, str]:
        study, geom, design = self.study, self.geom, self.design
        plant = study.plant
        lab = self.analysis.lab.agitation
        with suppress_warnings():
            agit = lambda N: _agitation(N, geom, design, study)  # noqa: E731
            rule = plant.scaleup_rule
            if rule == "constant_N":
                N = lab.N
            elif rule == "constant_tip_speed":
                N = lab.tip_speed / (math.pi * geom.D)
            elif rule == "constant_P_per_V":
                N = _solve_speed(lambda n: agit(n).P_per_V, lab.P_per_V)
            elif rule == "constant_blend_time":
                N = _solve_speed(lambda n: 1.0 / agit(n).blend_time, 1.0 / lab.blend_time)
            else:  # pragma: no cover - guarded by the schema
                raise ValueError(rule)
            notes = []
            if plant.max_tip_speed is not None and math.pi * geom.D * N > plant.max_tip_speed:
                N = plant.max_tip_speed / (math.pi * geom.D)
                notes.append("agitation capped by max tip speed")
            if plant.max_P_per_V is not None and agit(N).P_per_V > plant.max_P_per_V:
                N = _solve_speed(lambda n: agit(n).P_per_V, plant.max_P_per_V)
                notes.append("agitation capped by max P/V")
        return N, "; ".join(notes)

    # -- heat transfer ------------------------------------------------------ #

    @property
    def T_coolant_min(self) -> float:
        return self.design.jacket.T_coolant_min

    @property
    def T_coolant_max(self) -> float | None:
        return self.design.jacket.T_coolant_max

    def UA(self, V_liquid: float) -> float:
        """Jacket UA (W/K) at liquid volume V_liquid in this vessel."""
        lab_UA = self.study.lab.UA
        if self.is_lab and lab_UA is not None:
            return lab_UA * self.geom.wetted_area(V_liquid) / self.geom.wetted_area(self.V)
        return self.U * self.geom.wetted_area(V_liquid)

    # -- simulations -------------------------------------------------------- #

    @cached_property
    def sim(self) -> SimResult:
        """Batch with the real (capacity-limited) jacket at this scale."""
        recipe = self.study.recipe
        return simulate(
            recipe, self.analysis.model, V_final=self.V, mode="cooling_limited",
            UA=self.UA, T_jacket_min=self.T_coolant_min, T_jacket_max=self.T_coolant_max,
            gain=self.study.criteria.controller_gain,
            T_boil=recipe.MTT if recipe.system == "open" else None,
        )

    def selectivity(self) -> float | None:
        """Moles of main-reaction product / moles of key reactant converted (cooling-limited run)."""
        main = self.study.recipe.reactions[0]
        products = [s for s, v in main.stoich.items() if v > 0]
        if not products:
            return None
        sim = self.sim
        product = products[0]
        k, p = sim.species.index(sim.key), sim.species.index(product)
        feed = self.study.recipe.feed
        fed_key = feed.concentrations.get(sim.key, 0.0) * feed.volume_fraction * self.V if feed else 0.0
        converted = float(sim.n[k, 0]) + fed_key - float(sim.n[k, -1])
        if converted <= 0:
            return None
        formed = float(sim.n[p, -1] - sim.n[p, 0])
        nu_p, nu_k = main.stoich[product], -main.stoich[sim.key]
        return formed * nu_k / nu_p / converted
