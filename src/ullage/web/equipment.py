"""3-D model of the reactor at one scale: shell and heads, jacket, baffles, agitator, drive, feed.

The model is built from the same geometry the screen computes (tank diameter T, liquid height H,
impeller diameter D and type, jacket height, wall thickness), as triangle meshes in metres with
z up and z = 0 on the bottom tangent line. It is kept free of Streamlit and Plotly so it can be
tested and exported (OBJ with named parts, binary STL; both in millimetres, so the file opens in
Fusion, SolidWorks or any CAD or mesh viewer at the right size). ``model_payload`` packs the
meshes for the 3-D reactor simulator (``vessel.py``), which draws them with WebGL.

What is the screen's and what is drawn for appearance:

- **From the model:** T, D, impeller type, the batch volume, the jacket height (actual vessels),
  the wall thickness (``jacket.wall_thickness``), whether there is a dosed feed, and the feed
  point's dissipation ratio.
- **Drawn, not modelled:** 2:1 elliptical heads (the model uses a flat base; the liquid level is
  set so the drawn liquid volume equals the batch volume), a straight side 1.25 times the
  flat-base liquid height, impeller clearance T/3 from the bottom (retreat curve: following the
  bottom head), standard impeller proportions, four baffles of width T/10 (one beaver-tail baffle
  for the glass-lined retreat-curve vessel), the jacket annulus, drive, nozzles and legs.
"""

from __future__ import annotations

import io
import math
import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable

import numpy as np

from ullage.units import format_volume

if TYPE_CHECKING:
    from ullage.context import ScaleContext

FULL = 2 * math.pi
SECTION = 1.5 * math.pi  # section view: the quadrant -90°..0° is cut away (it faces the default camera)

COLORS = {
    "Shell": "#b4bec8",
    "Jacket": "#7f8b98",
    "Liquid": "#3f9be0",
    "Agitator": "#dfe4e9",
    "Baffles": "#a3aeb9",
    "Drive": "#3b6ea8",
    "Feed": "#e0a526",
    "Nozzles": "#9aa6b2",
    "Supports": "#6b7785",
    "Person (1.75 m)": "#c08a5a",
    "Floor": "#7f8c99",
}


# --------------------------------------------------------------------------- #
# Mesh primitives
# --------------------------------------------------------------------------- #


@dataclass
class Mesh:
    vertices: np.ndarray  # (n, 3) float, metres
    faces: np.ndarray  # (m, 3) int

    @staticmethod
    def empty() -> "Mesh":
        return Mesh(np.zeros((0, 3)), np.zeros((0, 3), dtype=int))

    def __add__(self, other: "Mesh") -> "Mesh":
        return Mesh(np.vstack([self.vertices, other.vertices]),
                    np.vstack([self.faces, other.faces + len(self.vertices)]))

    def signed_volume(self) -> float:
        """Enclosed volume (divergence theorem); positive when the faces point outwards."""
        if not len(self.faces):
            return 0.0
        a, b, c = (self.vertices[self.faces[:, i]] for i in range(3))
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)

    def oriented(self) -> "Mesh":
        """The same closed mesh with its faces turned outwards."""
        if self.signed_volume() < 0:
            return Mesh(self.vertices, self.faces[:, ::-1].copy())
        return self

    def triangle_normals(self) -> np.ndarray:
        a, b, c = (self.vertices[self.faces[:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        length = np.linalg.norm(n, axis=1, keepdims=True)
        return n / np.where(length > 0, length, 1.0)


def merge(meshes: Iterable[Mesh]) -> Mesh:
    out = Mesh.empty()
    for m in meshes:
        out = out + m
    return out


def _signed_area(poly: np.ndarray) -> float:
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def triangulate(poly: np.ndarray) -> np.ndarray:
    """Ear-clipping triangulation of a simple polygon (n, 2); returns (n-2, 3) vertex indices."""
    pts = np.asarray(poly, dtype=float)
    idx = list(range(len(pts)))
    if _signed_area(pts) < 0:
        idx.reverse()
    size = float(np.ptp(pts, axis=0).max()) or 1.0
    eps = 1e-12 * size * size
    tris: list[tuple[int, int, int]] = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def strictly_inside(p, a, b, c):
        return cross(a, b, p) > eps and cross(b, c, p) > eps and cross(c, a, p) > eps

    while len(idx) > 3:
        n = len(idx)
        for k in range(n):  # drop straight or doubled corners first: they make no triangle
            i0, i1, i2 = idx[(k - 1) % n], idx[k], idx[(k + 1) % n]
            if abs(cross(pts[i0], pts[i1], pts[i2])) <= eps:
                del idx[k]
                break
        else:
            for k in range(n):
                i0, i1, i2 = idx[(k - 1) % n], idx[k], idx[(k + 1) % n]
                a, b, c = pts[i0], pts[i1], pts[i2]
                if cross(a, b, c) <= eps:  # reflex corner
                    continue
                if any(strictly_inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                    continue
                tris.append((i0, i1, i2))
                del idx[k]
                break
            else:  # no ear (should not happen for a simple polygon): fan the rest
                break
    for k in range(1, len(idx) - 1):
        tris.append((idx[0], idx[k], idx[k + 1]))
    return np.array(tris, dtype=int).reshape(-1, 3)


def revolve(profile: Iterable[tuple[float, float]], theta0: float = 0.0, theta1: float = FULL,
            segments: int = 96) -> Mesh:
    """Revolve a closed (r, z) profile about the z axis, as a CAD revolve feature.

    A partial revolve (theta1 - theta0 < 2π) is closed with the profile on both end planes, so the
    result is always a closed solid. Points on the axis (r = 0) are shared, not repeated.
    """
    prof = np.asarray(list(profile), dtype=float)
    if np.allclose(prof[0], prof[-1]):
        prof = prof[:-1]
    full = math.isclose(theta1 - theta0, FULL)
    n_seg = max(3, int(round(segments * (theta1 - theta0) / FULL)))
    thetas = np.linspace(theta0, theta1, n_seg + (0 if full else 1), endpoint=not full)
    n_t, n_p = len(thetas), len(prof)
    on_axis = prof[:, 0] <= 1e-12
    verts = []
    index = np.empty((n_p, n_t), dtype=int)
    for i, (r, z) in enumerate(prof):
        if on_axis[i]:
            index[i, :] = len(verts)
            verts.append((0.0, 0.0, z))
        else:
            for j, t in enumerate(thetas):
                index[i, j] = len(verts)
                verts.append((r * math.cos(t), r * math.sin(t), z))
    faces = []
    j_range = range(n_t) if full else range(n_t - 1)
    for i in range(n_p):
        i2 = (i + 1) % n_p
        for j in j_range:
            j2 = (j + 1) % n_t
            a, b, c, d = index[i, j], index[i2, j], index[i2, j2], index[i, j2]
            for tri in ((a, b, c), (a, c, d)):
                if len(set(tri)) == 3:
                    faces.append(tri)
    if not full:
        tris = triangulate(prof)
        for j, flip in ((0, False), (n_t - 1, True)):
            for t in tris:
                tri = tuple(index[k, j] for k in t)
                if len(set(tri)) == 3:
                    faces.append(tri[::-1] if flip else tri)
    return Mesh(np.array(verts), np.array(faces, dtype=int)).oriented()


def sweep(sections: list[np.ndarray]) -> Mesh:
    """Loft a closed solid through a list of cross-sections, each (k, 3) with the same k (convex)."""
    secs = [np.asarray(s, dtype=float) for s in sections]
    k = len(secs[0])
    verts = np.vstack(secs)
    faces = []
    for s in range(len(secs) - 1):
        for i in range(k):
            a, b = s * k + i, s * k + (i + 1) % k
            c, d = (s + 1) * k + (i + 1) % k, (s + 1) * k + i
            faces += [(a, b, c), (a, c, d)]
    last = (len(secs) - 1) * k
    for i in range(1, k - 1):
        faces.append((0, i + 1, i))
        faces.append((last, last + i, last + i + 1))
    return Mesh(verts, np.array(faces, dtype=int)).oriented()


def box(center, half: tuple[float, float, float], axes: np.ndarray | None = None) -> Mesh:
    """A box with half-sizes along three orthonormal axes (rows of ``axes``; default x, y, z)."""
    ax = np.eye(3) if axes is None else np.asarray(axes, dtype=float)
    c = np.asarray(center, dtype=float)
    u, v, w = (ax[i] * half[i] for i in range(3))
    bottom = np.array([c - u - v - w, c + u - v - w, c + u + v - w, c - u + v - w])
    return sweep([bottom, bottom + 2 * w])


def cylinder(p0, p1, radius: float, segments: int = 24) -> Mesh:
    """A closed cylinder between two points."""
    p0, p1 = np.asarray(p0, dtype=float), np.asarray(p1, dtype=float)
    axis = p1 - p0
    length = float(np.linalg.norm(axis))
    if length <= 0:
        return Mesh.empty()
    a = axis / length
    ref = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(a, ref)
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    ring = np.array([radius * (math.cos(t) * u + math.sin(t) * v)
                     for t in np.linspace(0, FULL, segments, endpoint=False)])
    return sweep([p0 + ring, p1 + ring])


def tube(points: list, radius: float, segments: int = 20) -> Mesh:
    """A pipe along a polyline: one cylinder per segment, with a sphere-like joint at each bend."""
    pts = [np.asarray(p, dtype=float) for p in points]
    parts = [cylinder(a, b, radius, segments) for a, b in zip(pts, pts[1:])]
    parts += [sphere(p, radius * 1.02, 10) for p in pts[1:-1]]
    return merge(parts)


def sphere(center, radius: float, segments: int = 16) -> Mesh:
    phis = np.linspace(-math.pi / 2, math.pi / 2, segments + 1)
    profile = [(radius * math.cos(p), radius * math.sin(p)) for p in phis]
    profile[0], profile[-1] = (0.0, -radius), (0.0, radius)
    m = revolve(profile, segments=2 * segments)
    return Mesh(m.vertices + np.asarray(center, dtype=float), m.faces)


# --------------------------------------------------------------------------- #
# The equipment
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class EquipmentSpec:
    """Everything the 3-D model needs, in metres."""

    T: float  # inside diameter
    H: float  # liquid height at the batch volume, flat-base (the model's definition)
    D: float  # impeller diameter
    impeller: str  # rushton | pitched_blade | hydrofoil | retreat_curve
    wall: float = 0.010  # shell wall thickness (jacket.wall_thickness)
    jacket_height: float | None = None  # above the bottom tangent line; None: just above the liquid
    feed: bool = False
    feed_eps_ratio: float = 1.0
    rpm: float = 0.0
    label: str = ""
    lab: bool = False

    @property
    def V(self) -> float:
        """Batch (liquid) volume, m³."""
        return math.pi * self.T**2 / 4 * self.H

    @property
    def head_depth(self) -> float:
        """Inside depth of a 2:1 elliptical head."""
        return self.T / 4

    @property
    def straight_side(self) -> float:
        return max(1.25 * self.H, self.level + 0.15 * self.T, 0.5 * self.T)

    @property
    def level(self) -> float:
        """Drawn liquid level above the bottom tangent line, set so that the drawn liquid (bottom
        head plus cylinder) holds the batch volume. Negative when the batch sits in the head."""
        return self.level_at(self.V)

    def level_at(self, volume: float) -> float:
        """Drawn level of ``volume`` m³ of liquid in this vessel (bottom head, then the cylinder)."""
        a, h = self.T / 2, self.head_depth
        volume = max(0.0, volume)
        head = 2 / 3 * math.pi * a * a * h
        if volume >= head:
            return (volume - head) / (math.pi * a * a)
        # liquid only in the head: cap volume π a² y² (3h - y) / (3h²) = V, solve for y by bisection
        lo, hi = 0.0, h
        for _ in range(60):
            y = (lo + hi) / 2
            if math.pi * a * a * y * y * (3 * h - y) / (3 * h * h) < volume:
                lo = y
            else:
                hi = y
        return (lo + hi) / 2 - h

    @property
    def clearance(self) -> float:
        """Impeller height above the vessel bottom (lowest point of the head)."""
        return self.T / 3

    @property
    def z_impeller(self) -> float:
        if self.impeller == "retreat_curve":
            return -self.head_depth + self._head_gap + self._blade_height / 2
        return -self.head_depth + self.clearance

    @property
    def _blade_height(self) -> float:
        return {"rushton": self.D / 5, "pitched_blade": self.D / 5, "hydrofoil": 0.2 * self.D,
                "retreat_curve": 0.12 * self.D}.get(self.impeller, self.D / 5)

    @property
    def _head_gap(self) -> float:
        return 0.025 * self.T

    @property
    def shaft_radius(self) -> float:
        return (0.07 * self.D + 0.004) / 2

    @property
    def jacket_gap(self) -> float:
        return min(0.08 * self.T, 0.075)

    @property
    def jacket_top(self) -> float:
        top = self.jacket_height if self.jacket_height is not None else max(self.level, 0.0) + 0.05 * self.T
        return min(max(top, 0.02 * self.T), self.straight_side - 0.05 * self.T)

    @property
    def floor(self) -> float:
        return -self.head_depth - self.wall - 0.45 * self.T


def spec_from_context(ctx: "ScaleContext", label: str | None = None) -> EquipmentSpec:
    """The equipment of one scanned (or actual) vessel."""
    design = ctx.design
    study = ctx.study
    return EquipmentSpec(
        T=ctx.geom.T,
        H=ctx.geom.T * ctx.geom.H_over_T,
        D=ctx.geom.D,
        impeller=design.impeller.type,
        wall=design.jacket.wall_thickness,
        jacket_height=ctx.geom.jacket_height,
        feed=study.recipe.feed is not None,
        feed_eps_ratio=design.feed_point.eps_ratio,
        rpm=ctx.agitation.N * 60,
        label=label or format_volume(ctx.V),
        lab=ctx.is_lab,
    )


def _ellipse(a: float, b: float, z0: float, r_from: float, r_to: float, n: int, sign: int) -> list:
    """Points (r, z) on the quarter ellipse z = z0 + sign·b·sqrt(1 - (r/a)²), r from r_from to r_to."""
    # parametrise by angle for even spacing near the knuckle
    t0, t1 = math.acos(min(1.0, r_from / a)), math.acos(min(1.0, r_to / a))
    return [(a * math.cos(t), z0 + sign * b * math.sin(t)) for t in np.linspace(t0, t1, n)]


def _shell_profile(s: EquipmentSpec) -> list:
    a, h, S, t = s.T / 2, s.head_depth, s.straight_side, s.wall
    inner = _ellipse(a, h, 0.0, 0.0, a, 24, -1) + _ellipse(a, h, S, a, 0.0, 24, +1)
    outer = _ellipse(a + t, h + t, S, 0.0, a + t, 24, +1) + _ellipse(a + t, h + t, 0.0, a + t, 0.0, 24, -1)
    return inner + outer


def _jacket_profile(s: EquipmentSpec) -> list:
    a, h, t, g = s.T / 2, s.head_depth, s.wall, s.jacket_gap
    ztop = s.jacket_top
    ri, hi = a + t + g, h + t + g  # inner surface of the jacket wall
    ro, ho = ri + t, hi + t
    r_cut = 0.14 * a  # the jacket stops short of the bottom outlet
    inner = [(a + t, ztop), (ri, ztop)] + _ellipse(ri, hi, 0.0, ri, r_cut, 24, -1)
    outer = _ellipse(ro, ho, 0.0, r_cut, ro, 24, -1) + [(ro, ztop + t), (a + t, ztop + t)]
    return inner + outer


def _liquid_profile(s: EquipmentSpec) -> list | None:
    a, h = s.T / 2 * 0.998, s.head_depth * 0.998
    zl = s.level
    if zl <= -h:
        return None
    if zl >= 0:
        return [(0.0, -h)] + _ellipse(a, h, 0.0, 0.0, a, 24, -1)[1:] + [(a, zl), (0.0, zl)]
    r_l = a * math.sqrt(max(0.0, 1 - (zl / h) ** 2))
    return [(0.0, -h)] + _ellipse(a, h, 0.0, 0.0, r_l, 24, -1)[1:] + [(0.0, zl)]


def _blade(s: EquipmentSpec, theta: float, r0: float, r1: float, chord, angle, thickness: float,
           z_of_r=None, sweep_of_r=None, n: int = 8) -> Mesh:
    """A plate blade from radius r0 to r1 at azimuth theta. ``chord(r)`` and ``angle(r)`` (from the
    horizontal, degrees) set the section; ``sweep_of_r`` turns the blade backwards (radians)."""
    sections = []
    for r in np.linspace(r0, r1, n):
        th = theta + (sweep_of_r(r) if sweep_of_r else 0.0)
        radial = np.array([math.cos(th), math.sin(th), 0.0])
        tang = np.array([-math.sin(th), math.cos(th), 0.0])
        al = math.radians(angle(r) if callable(angle) else angle)
        u = math.sin(al) * np.array([0, 0, 1.0]) + math.cos(al) * tang  # along the chord
        w = math.cos(al) * np.array([0, 0, 1.0]) - math.sin(al) * tang  # through the thickness
        c = chord(r) if callable(chord) else chord
        z = z_of_r(r) if z_of_r else s.z_impeller
        centre = r * radial + np.array([0, 0, z])
        sections.append(np.array([centre - u * c / 2 - w * thickness / 2, centre + u * c / 2 - w * thickness / 2,
                                  centre + u * c / 2 + w * thickness / 2, centre - u * c / 2 + w * thickness / 2]))
    return sweep(sections)


def _agitator(s: EquipmentSpec) -> Mesh:
    R, z = s.D / 2, s.z_impeller
    th = max(0.012 * s.D, 0.0008)
    rs = s.shaft_radius
    parts: list[Mesh] = []
    kind = s.impeller
    if kind == "rushton":  # disc 3D/4, six vertical blades D/4 long and D/5 high
        parts.append(revolve([(0, z - th / 2), (0.375 * s.D, z - th / 2), (0.375 * s.D, z + th / 2), (0, z + th / 2)]))
        parts += [_blade(s, 2 * math.pi * i / 6, 0.25 * s.D, R, s.D / 5, 90, th) for i in range(6)]
        hub_h = s.D / 5
    elif kind == "pitched_blade":  # four blades at 45°, width D/5
        parts += [_blade(s, 2 * math.pi * i / 4, 1.6 * rs, R, s.D / 5, 45, th) for i in range(4)]
        hub_h = s.D / 5 * 0.8
    elif kind == "hydrofoil":  # three tapered, twisted blades
        def chord(r):
            return 0.26 * s.D - 0.14 * s.D * (r - 1.6 * rs) / (R - 1.6 * rs)

        def angle(r):
            return 42 - 20 * (r - 1.6 * rs) / (R - 1.6 * rs)

        parts += [_blade(s, 2 * math.pi * i / 3, 1.6 * rs, R, chord, angle, th) for i in range(3)]
        hub_h = 0.16 * s.D
    else:  # retreat curve: three blades curved backwards, following the bottom head
        a, h = s.T / 2, s.head_depth
        bh = s._blade_height

        def z_of_r(r):
            return -h * math.sqrt(max(0.0, 1 - (r / a) ** 2)) + s._head_gap + bh / 2

        def back(r):
            return -0.75 * ((r - 1.6 * rs) / (R - 1.6 * rs)) ** 1.5

        parts += [_blade(s, 2 * math.pi * i / 3, 1.6 * rs, R, bh, 90, 1.8 * th, z_of_r, back, n=14)
                  for i in range(3)]
        hub_h = bh * 1.4
        z = z_of_r(0.0)
    parts.append(revolve([(0, z - hub_h / 2), (1.9 * rs, z - hub_h / 2), (1.9 * rs, z + hub_h / 2),
                          (0, z + hub_h / 2)], segments=32))
    top = s.straight_side + s.head_depth + s.wall + 0.12 * s.T
    parts.append(revolve([(0, z), (rs, z), (rs, top), (0, top)], segments=24))
    return merge(parts)


def _drive(s: EquipmentSpec) -> Mesh:
    """Lantern, gearbox and motor on the top head (proportions only)."""
    z0 = s.straight_side + s.head_depth + s.wall
    k = max(s.T, 0.12)
    lantern = revolve([(0, z0), (0.10 * k, z0), (0.10 * k, z0 + 0.03 * k), (0.07 * k, z0 + 0.03 * k),
                       (0.07 * k, z0 + 0.16 * k), (0.10 * k, z0 + 0.16 * k), (0.10 * k, z0 + 0.19 * k),
                       (0, z0 + 0.19 * k)], segments=48)
    gear = box((0, 0, z0 + 0.27 * k), (0.11 * k, 0.09 * k, 0.08 * k))
    motor = cylinder((0, 0, z0 + 0.35 * k), (0, 0, z0 + 0.62 * k), 0.075 * k, 40)
    fan = cylinder((0, 0, z0 + 0.62 * k), (0, 0, z0 + 0.66 * k), 0.065 * k, 40)
    return merge([lantern, gear, motor, fan])


def _baffles(s: EquipmentSpec, theta_max: float) -> Mesh:
    a = s.T / 2
    parts = []
    if s.impeller == "retreat_curve":  # one beaver-tail baffle hanging from the top head
        th = math.radians(100)
        r = 0.78 * a
        top = s.straight_side + s.head_depth * 0.5
        bottom = 0.25 * s.T
        p0 = (r * math.cos(th), r * math.sin(th), top)
        p1 = (r * math.cos(th), r * math.sin(th), bottom)
        parts.append(cylinder(p0, p1, 0.035 * s.T, 24))
        parts.append(sphere(p1, 0.035 * s.T, 12))
        return merge(parts)
    w, t = s.T / 10, max(0.008 * s.T, 0.0015)
    gap = s.T / 60
    for k in range(4):
        th = math.radians(45 + 90 * k)
        if th > theta_max + 1e-9:
            continue
        r_mid = a - gap - w / 2
        radial = np.array([math.cos(th), math.sin(th), 0.0])
        tang = np.array([-math.sin(th), math.cos(th), 0.0])
        z0, z1 = 0.02 * s.T, s.straight_side
        parts.append(box(r_mid * radial + np.array([0, 0, (z0 + z1) / 2]), (w / 2, t / 2, (z1 - z0) / 2),
                         np.array([radial, tang, [0, 0, 1.0]])))
    return merge(parts)


def _top_point(s: EquipmentSpec, r: float) -> float:
    """Outer surface of the top head at radius r."""
    a, h = s.T / 2 + s.wall, s.head_depth + s.wall
    return s.straight_side + h * math.sqrt(max(0.0, 1 - (r / a) ** 2))


def _feed_path(s: EquipmentSpec) -> tuple[list, float, float, str]:
    """Centre line of the feed pipe (outside to the open end), the nozzle radius and top, and where
    the feed enters."""
    th = math.radians(60)
    a = s.T / 2
    pr = 0.012 * s.T + 0.002
    radial = np.array([math.cos(th), math.sin(th), 0.0])
    if s.feed_eps_ratio > 1.5:  # near the impeller: a dip pipe to the discharge
        r = min(s.D / 2 + 0.08 * s.T, 0.8 * a)
        zt = _top_point(s, r)
        end = r * radial + np.array([0, 0, s.z_impeller])
        pts = [r * radial + np.array([0, 0, zt + 0.25 * s.T]) + 0.35 * s.T * radial,
               r * radial + np.array([0, 0, zt + 0.25 * s.T]), end]
        where = "dip pipe ending beside the impeller discharge (feed-point dissipation ratio > 1.5)"
    else:  # surface addition
        r = 0.55 * a
        zt = _top_point(s, r)
        end = r * radial + np.array([0, 0, s.straight_side + 0.2 * s.head_depth])
        pts = [r * radial + np.array([0, 0, zt + 0.25 * s.T]) + 0.35 * s.T * radial,
               r * radial + np.array([0, 0, zt + 0.25 * s.T]), end]
        where = "nozzle on the top head, feed falling onto the liquid surface (dissipation ratio ≤ 1.5)"
    return pts, r, zt, where


def _feed(s: EquipmentSpec) -> tuple[Mesh, str]:
    pts, r, zt, where = _feed_path(s)
    pr = 0.012 * s.T + 0.002
    radial = np.array([math.cos(math.radians(60)), math.sin(math.radians(60)), 0.0])
    nozzle = cylinder(r * radial + np.array([0, 0, zt - 0.02 * s.T]), r * radial + np.array([0, 0, zt + 0.06 * s.T]),
                      2.2 * pr, 24)
    return merge([tube(pts, pr), nozzle]), where


def _supports(s: EquipmentSpec) -> Mesh:
    a = s.T / 2
    r_leg = a + s.wall + s.jacket_gap + s.wall + 0.02 * s.T
    leg_r = 0.025 * s.T + 0.004
    parts = []
    for k in range(0 if s.lab else 4):  # a lab reactor stands in a frame, not on legs
        th = math.radians(45 + 90 * k)
        p = np.array([r_leg * math.cos(th), r_leg * math.sin(th), 0.0])
        parts.append(cylinder(p + [0, 0, 0.3 * s.straight_side], p + [0, 0, s.floor], leg_r, 16))
        parts.append(box(p + [0, 0, s.floor + 0.004], (2.2 * leg_r, 2.2 * leg_r, 0.004)))
    # bottom outlet nozzle and valve body
    z_b = -s.head_depth - s.wall
    parts.append(cylinder((0, 0, z_b + 0.01 * s.T), (0, 0, z_b - 0.18 * s.T), 0.045 * s.T, 24))
    parts.append(box((0, 0, z_b - 0.24 * s.T), (0.07 * s.T, 0.05 * s.T, 0.05 * s.T)))
    return merge(parts)


def _person_distance(s: EquipmentSpec) -> float:
    return s.T / 2 + 2 * s.wall + s.jacket_gap + 0.9


def _person(s: EquipmentSpec) -> Mesh:
    """A simple 1.75 m figure standing to the front left of the vessel in the default view."""
    d = _person_distance(s) / math.sqrt(2)
    x0, y0, f = -d, -d, s.floor
    side = np.array([0.7071, -0.7071, 0.0])  # across the body, so the figure faces the camera
    c = np.array([x0, y0, 0.0])
    legs = [cylinder(c + k * 0.1 * side + [0, 0, f], c + k * 0.1 * side + [0, 0, f + 0.85], 0.07, 14) for k in (-1, 1)]
    body = cylinder(c + [0, 0, f + 0.85], c + [0, 0, f + 1.45], 0.18, 20)
    arms = [cylinder(c + k * 0.25 * side + [0, 0, f + 0.8], c + k * 0.25 * side + [0, 0, f + 1.42], 0.05, 12)
            for k in (-1, 1)]
    head = sphere(c + [0, 0, f + 1.62], 0.12, 14)
    return merge(legs + arms + [body, head])


@dataclass
class Part:
    name: str
    mesh: Mesh
    info: str
    opacity: float = 1.0
    flat: bool = False
    export: bool = True


def build_equipment(s: EquipmentSpec, view: str = "section", person: bool | None = None,
                    segments: int = 96) -> list[Part]:
    """All parts of the reactor. ``view``: "section" (quarter cut away), "full" or "transparent"."""
    theta1 = SECTION if view == "section" else FULL
    seg = segments
    shell_op = 0.22 if view == "transparent" else 1.0
    jacket_op = 0.18 if view == "transparent" else 1.0
    a = s.T / 2
    parts = [
        Part("Shell", revolve(_shell_profile(s), 0.0, theta1, seg),
             f"Vessel shell with 2:1 elliptical heads<br>inside Ø {s.T:.3g} m, straight side {s.straight_side:.3g} m, "
             f"wall {1000 * s.wall:.0f} mm", opacity=shell_op),
        Part("Jacket", revolve(_jacket_profile(s), 0.0, theta1, seg),
             f"Cooling jacket to {s.jacket_top:.3g} m above the bottom tangent line<br>"
             f"annulus {1000 * s.jacket_gap:.0f} mm (drawn)", opacity=jacket_op),
    ]
    liquid = _liquid_profile(s)
    if liquid is not None:
        parts.append(Part("Liquid", revolve(liquid, 0.0, theta1, seg),
                          f"Batch {format_volume(s.V)}, level {s.level:.3g} m above the bottom tangent line<br>"
                          f"(flat-base liquid height in the model: {s.H:.3g} m)", opacity=0.38, export=False))
    names = {"rushton": "Rushton turbine (6 blades)", "pitched_blade": "Pitched-blade turbine (4 × 45°)",
             "hydrofoil": "Hydrofoil (3 blades)", "retreat_curve": "Retreat-curve impeller (3 blades)"}
    parts.append(Part("Agitator", _agitator(s),
                      f"{names.get(s.impeller, s.impeller)}<br>D = {s.D:.3g} m (D/T = {s.D / s.T:.2f}), "
                      f"{s.rpm:.0f} min⁻¹, tip speed {math.pi * s.D * s.rpm / 60:.2f} m/s", flat=True))
    baffles = _baffles(s, theta1)
    if len(baffles.faces):
        info = ("One beaver-tail baffle (typical for a glass-lined vessel)" if s.impeller == "retreat_curve"
                else f"Four baffles, width T/10 = {s.T / 10:.3g} m")
        parts.append(Part("Baffles", baffles, info, flat=True))
    parts.append(Part("Drive", _drive(s), "Drive: lantern, gearbox and motor (proportions only)"))
    if s.feed:
        mesh, where = _feed(s)
        parts.append(Part("Feed", mesh, f"Feed: {where}"))
    parts.append(Part("Supports", _supports(s), "Bottom outlet valve (drawn)" if s.lab
                      else "Legs and bottom outlet valve (drawn)"))
    if person if person is not None else (not s.lab and s.T > 0.4):
        parts.append(Part("Person (1.75 m)", _person(s), "Person 1.75 m tall, for scale", export=False))
    return parts


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #


def to_obj(parts: list[Part], name: str = "ullage_reactor") -> str:
    """Wavefront OBJ in millimetres, one named object per part (opens in Fusion, Blender, …)."""
    out = io.StringIO()
    out.write(f"# Ullage reactor model: {name}\n# Units: millimetres; z up; z = 0 on the bottom tangent line\n")
    base = 1
    for p in parts:
        if not p.export or not len(p.mesh.faces):
            continue
        out.write(f"o {p.name.replace(' ', '_')}\n")
        for v in p.mesh.vertices * 1000:
            out.write(f"v {v[0]:.3f} {v[1]:.3f} {v[2]:.3f}\n")
        for f in p.mesh.faces + base:
            out.write(f"f {f[0]} {f[1]} {f[2]}\n")
        base += len(p.mesh.vertices)
    return out.getvalue()


def to_stl(parts: list[Part], name: str = "ullage_reactor") -> bytes:
    """Binary STL in millimetres of every exported part."""
    mesh = merge(p.mesh for p in parts if p.export)
    normals = mesh.triangle_normals()
    tri = mesh.vertices[mesh.faces] * 1000
    header = f"Ullage reactor model {name}; units mm".encode("ascii", "replace")[:80].ljust(80, b" ")
    buf = bytearray(header + struct.pack("<I", len(mesh.faces)))
    for n, t in zip(normals, tri):
        buf += struct.pack("<12fH", *n, *t[0], *t[1], *t[2], 0)
    return bytes(buf)


# --------------------------------------------------------------------------- #
# For the 3-D reactor simulator
# --------------------------------------------------------------------------- #

# What each part does in the simulator: "cut" parts lose the front quadrant in the section view,
# the agitator turns, the liquid is clipped at the level of the moment.
ROLES = {"Shell": "shell", "Jacket": "jacket", "Liquid": "liquid", "Agitator": "agitator", "Baffles": "baffles",
         "Drive": "drive", "Feed": "feed", "Supports": "supports", "Person (1.75 m)": "person"}
CUT = {"Shell", "Jacket", "Liquid", "Baffles"}


def _b64(a: np.ndarray) -> str:
    import base64

    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode("ascii")


def model_payload(s: EquipmentSpec, segments: int = 72) -> dict:
    """The full (uncut) model packed for the browser: positions quantised to 16 bits over the
    model's bounding box, 16- or 32-bit triangle indices, base64. Small enough to send on every
    rerun (about 0.4 MB for a plant vessel). The liquid is built at the final batch level; the
    simulator clips it to the level of each moment."""
    parts = [p for p in build_equipment(s, "full", segments=segments) if len(p.mesh.faces)]
    allv = np.vstack([p.mesh.vertices for p in parts])
    lo, hi = allv.min(axis=0), allv.max(axis=0)
    span = np.where(hi - lo > 0, hi - lo, 1.0)
    out = []
    for p in parts:
        q = np.rint((p.mesh.vertices - lo) / span * 65535) - 32768
        big = len(p.mesh.vertices) > 65535
        out.append(dict(name=p.name, role=ROLES.get(p.name, "other"), color=COLORS.get(p.name, "#9aa6b2"),
                        cut=p.name in CUT, info=p.info.replace("<br>", "; "),
                        pos=_b64(q.astype("<i2")), idx=_b64(p.mesh.faces.astype("<u4" if big else "<u2")),
                        idx32=big))
    pts, r, zt, where = _feed_path(s) if s.feed else ([None], 0.0, 0.0, "")
    top = s.straight_side + s.head_depth + s.wall + 0.66 * max(s.T, 0.12)
    return dict(
        parts=out, lo=lo.round(6).tolist(), span=span.round(6).tolist(),
        T=s.T, D=s.D, head=s.head_depth, straight=s.straight_side, level=s.level, wall=s.wall,
        z_impeller=s.z_impeller, floor=s.floor, top=top, outer=s.T / 2 + 2 * s.wall + s.jacket_gap,
        person=any(p.name.startswith("Person") for p in parts),
        feed_end=None if not s.feed else [round(float(c), 5) for c in pts[-1]],
        feed_dip=bool(s.feed and s.feed_eps_ratio > 1.5), feed_where=where,
    )


def drawn_levels(s: EquipmentSpec, fractions) -> list[float]:
    """Drawn liquid level (m above the bottom tangent line) for each fraction of the final batch
    volume, as the simulator replays the filling."""
    return [round(s.level_at(f * s.V), 5) for f in fractions]
