"""Everything computed for one vessel size: geometry, agitation, heat transfer, simulation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from ullage.correlations import collect_warnings, suppress_warnings
from ullage.correlations.blending import blend_time
from ullage.correlations.heat_transfer import inside_film_coefficient, overall_U
from ullage.correlations.mixing import circulation_time, engulfment_rate
from ullage.correlations.power import power, power_number, reynolds
from ullage.geometry import Geometry, actual_geometry, vessel_geometry
from ullage.kinetics import KineticModel, SimResult, simulate
from ullage.micromixing import feed_zone_selectivity, selectivity_from_amounts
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
        self._family_zone: PchipInterpolator | None | bool = False  # built on first use

    # -- feed-zone mixing (F4, F5) ----------------------------------------- #

    @cached_property
    def fed_species(self) -> list[str]:
        feed = self.recipe.feed
        return [] if feed is None else [s for s, c in feed.concentrations.items() if c > 0]

    @cached_property
    def competing_feed(self) -> bool:
        """A fed reagent is consumed by two or more reactions (parallel or consecutive competition)."""
        return any(sum(1 for rx in self.recipe.reactions if rx.stoich.get(s, 0) < 0) >= 2
                   for s in self.fed_species)

    @cached_property
    def feed_reaction_time(self) -> float:
        """1/(pseudo-first-order rate constant) of the fastest reaction of a fed reagent with the
        initial charge, at T_process (Jasińska 2015, Eq. 3). inf if a fed reagent meets nothing to react with."""
        k = self.model.rate_constants(self.recipe.T_process)
        fastest = 0.0
        for j, rx in enumerate(self.recipe.reactions):
            for s in self.fed_species:
                if rx.stoich.get(s, 0) >= 0:
                    continue
                rate = k[j]
                for other, order in rx.rate_orders().items():
                    if other != s:
                        rate *= self.recipe.initial.get(other, 0.0) ** order
                fastest = max(fastest, rate)
        return math.inf if fastest <= 0 else 1.0 / fastest

    @cached_property
    def mixing_sensitive(self) -> bool:
        """F4/F5 apply: semibatch, a competing fed reagent, and a reaction faster than circulation in the
        largest vessel, so the feed reacts in a zone near the feed point (Verschuren 2001, ch. 7 Eq. 1)."""
        if self.recipe.feed is None or not self.competing_feed:
            return False
        largest = ScaleContext(self, max(self.study.plant.scales))
        # Gate on the nominal circulation time, so a Monte Carlo sample of the circulation factor
        # cannot switch F4/F5 on or off.
        t_c = max(largest.t_circulation, self.lab.t_circulation) * self.study.uncertainty.circulation_factor.nominal
        return self.feed_reaction_time < t_c

    @cached_property
    def ideal_selectivity(self) -> float | None:
        """Selectivity with perfect mixing (isothermal run)."""
        return selectivity_from_amounts(self.recipe, self.model, self.iso.n[:, -1], 1.0)

    def family_feed_zone(self, V: float) -> float | None:
        """Feed-zone selectivity for the geometrically similar family, interpolated (PCHIP in log V)
        between FAMILY_ANCHORS sizes from just above the lab to the largest plant scale."""
        if self._family_zone is False:
            lo, hi = self.study.lab.V_working * 1.001, max(self.study.plant.scales)
            Vs = np.geomspace(lo, hi, FAMILY_ANCHORS)
            S = [ScaleContext(self, float(v)).feed_zone_direct() for v in Vs]
            self._family_zone = None if any(s is None for s in S) else PchipInterpolator(np.log(Vs), S)
        if self._family_zone is None:
            return None
        lo, hi = self._family_zone.x[0], self._family_zone.x[-1]
        return float(self._family_zone(min(max(math.log(V), lo), hi)))


FAMILY_ANCHORS = 8  # E-model runs per study for the similar family (interpolated between them)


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
                H_over_T=self.geom.H_over_T, impeller=impeller, jacket=vessel.jacket or base.jacket,
                feed_point=base.feed_point,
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

    # -- feed-zone mixing (F4, F5) ----------------------------------------- #

    @property
    def eps_mean(self) -> float:
        """Mean energy dissipation rate, W/kg."""
        return self.agitation.P_per_V / self.study.recipe.properties.rho

    @cached_property
    def t_circulation(self) -> float:
        imp = self.design.impeller
        with suppress_warnings():
            t_c = circulation_time(self.geom.V_working, self.agitation.N, self.geom.D, imp.type, imp.Nc)
        return t_c / self.study.uncertainty.circulation_factor.nominal  # factor multiplies the circulating flow

    @cached_property
    def feed_E_path(self) -> list[tuple[float, float]]:
        """Engulfment rate along the fed element's path: (E in 1/s, end time in s) pairs."""
        p = self.study.recipe.properties
        nu = p.mu / p.rho
        fp = self.design.feed_point
        segments = fp.path if fp.path is not None else [(fp.eps_ratio, 1.0)]
        path, t = [], 0.0
        for ratio, duration in segments:
            t += duration * self.t_circulation
            E = engulfment_rate(ratio * self.eps_mean, nu) * self.study.uncertainty.engulfment_factor.nominal
            path.append((E, t))
        return path

    def feed_zone_direct(self) -> float | None:
        """Feed-zone (E-model) selectivity computed for this vessel."""
        return feed_zone_selectivity(
            self.study.recipe, self.analysis.model, self.study.recipe.T_process, self.V,
            self.feed_E_path, self.t_circulation,
        ).selectivity

    @cached_property
    def feed_zone(self) -> float | None:
        """Feed-zone selectivity: computed for the lab and actual vessels, interpolated for the family."""
        if self.is_lab or self.vessel is not None:
            return self.feed_zone_direct()
        return self.analysis.family_feed_zone(self.V)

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
