"""Vessel geometry from working volume (geometric similarity, flat-bottom approximation)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ullage.schema import VesselDesign


@dataclass(frozen=True)
class Geometry:
    V_working: float  # m³
    T: float  # tank diameter, m
    D: float  # impeller diameter, m
    H_over_T: float  # liquid height / diameter at full working volume

    @property
    def cross_section(self) -> float:
        return math.pi * self.T**2 / 4.0

    def liquid_height(self, V_liquid: float) -> float:
        return V_liquid / self.cross_section

    def wetted_area(self, V_liquid: float) -> float:
        """Jacketed area in contact with liquid: wall up to the liquid level plus the base.

        The jacket is assumed to cover the wall up to the full working level.
        Flat base approximation; real dished heads add roughly 10-20 %.
        """
        V = min(V_liquid, self.V_working)
        return math.pi * self.T * self.liquid_height(V) + self.cross_section


def vessel_geometry(V_working: float, design: VesselDesign) -> Geometry:
    T = (4.0 * V_working / (math.pi * design.H_over_T)) ** (1.0 / 3.0)
    return Geometry(V_working=V_working, T=T, D=design.impeller.D_over_T * T, H_over_T=design.H_over_T)
