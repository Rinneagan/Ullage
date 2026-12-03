"""Vessel geometry: the geometrically similar family, or an actual vessel (flat-bottom approximation)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ullage.schema import PlantVessel, VesselDesign


@dataclass(frozen=True)
class Geometry:
    V_working: float  # m³
    T: float  # tank diameter, m
    D: float  # impeller diameter, m
    H_over_T: float  # liquid height / diameter at full working volume
    jacket_height: float | None = None  # m above the base; None = jacket covers the whole wetted wall

    @property
    def cross_section(self) -> float:
        return math.pi * self.T**2 / 4.0

    def liquid_height(self, V_liquid: float) -> float:
        return V_liquid / self.cross_section

    def wetted_area(self, V_liquid: float) -> float:
        """Jacketed area in contact with liquid: wall up to the liquid level (or the top of the
        jacket, if lower) plus the base.

        Flat base approximation; real dished heads add roughly 10-20 %.
        """
        V = min(V_liquid, self.V_working)
        wall = self.liquid_height(V)
        if self.jacket_height is not None:
            wall = min(wall, self.jacket_height)
        return math.pi * self.T * wall + self.cross_section


def vessel_geometry(V_working: float, design: VesselDesign) -> Geometry:
    """Member of the geometrically similar family with working volume ``V_working``."""
    T = (4.0 * V_working / (math.pi * design.H_over_T)) ** (1.0 / 3.0)
    return Geometry(V_working=V_working, T=T, D=design.impeller.D_over_T * T, H_over_T=design.H_over_T)


def actual_geometry(vessel: PlantVessel, D_over_T: float) -> Geometry:
    """An actual vessel: given diameter, filled with the batch volume ``vessel.V``."""
    T = vessel.T
    H = vessel.V / (math.pi * T**2 / 4.0)
    return Geometry(V_working=vessel.V, T=T, D=D_over_T * T, H_over_T=H / T, jacket_height=vessel.jacket_height)
