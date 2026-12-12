"""The 3-D equipment model: closed meshes, volumes, geometry taken from the screen, exports."""

import math
import struct
from collections import Counter

import numpy as np
import pytest

from ullage.engine import run_study
from ullage.schema import Study
from ullage.web.equipment import (
    SECTION,
    EquipmentSpec,
    build_equipment,
    cylinder,
    revolve,
    spec_from_context,
    sphere,
    to_obj,
    to_stl,
    triangulate,
)

from conftest import EXAMPLE

IMPELLERS = ["rushton", "pitched_blade", "hydrofoil", "retreat_curve"]


def edge_counts(mesh) -> set[int]:
    count = Counter()
    for f in mesh.faces:
        for i in range(3):
            a, b = int(f[i]), int(f[(i + 1) % 3])
            count[(min(a, b), max(a, b))] += 1
    return set(count.values())


def test_revolve_gives_a_closed_solid_of_the_right_volume():
    ring = [(0.1, 0.0), (0.2, 0.0), (0.2, 1.0), (0.1, 1.0)]
    exact = math.pi * (0.2**2 - 0.1**2)
    full = revolve(ring, segments=192)
    part = revolve(ring, 0.0, SECTION, segments=192)
    assert full.signed_volume() == pytest.approx(exact, rel=1e-3)
    assert part.signed_volume() == pytest.approx(0.75 * exact, rel=1e-3)
    assert edge_counts(full) == {2} and edge_counts(part) == {2}  # watertight, also with the cut faces


def test_primitives_volumes():
    assert cylinder((0, 0, 0), (0, 0, 2), 0.5, 256).signed_volume() == pytest.approx(math.pi * 0.25 * 2, rel=1e-3)
    assert sphere((1, 2, 3), 1.0, 64).signed_volume() == pytest.approx(4 / 3 * math.pi, rel=5e-3)


def test_triangulation_of_a_non_convex_polygon_covers_its_area():
    poly = np.array([(0, 0), (2, 0), (2, 2), (1, 0.5), (0, 2), (0, 1), (0, 0.5)])  # with a straight run on x = 0
    tris = triangulate(poly)
    def tri_area(a, b, c):
        (x1, y1), (x2, y2) = poly[b] - poly[a], poly[c] - poly[a]
        return abs(x1 * y2 - x2 * y1) / 2

    area = sum(tri_area(*t) for t in tris)
    x, y = poly[:, 0], poly[:, 1]
    assert area == pytest.approx(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)))


@pytest.mark.parametrize("impeller", IMPELLERS)
@pytest.mark.parametrize("view", ["section", "full"])
def test_every_part_is_closed_and_outward(impeller, view):
    spec = EquipmentSpec(T=1.2, H=1.2, D=0.4, impeller=impeller, feed=True, feed_eps_ratio=4.0, rpm=100)
    for part in build_equipment(spec, view):
        assert part.mesh.signed_volume() > 0, part.name
        if part.name in ("Shell", "Jacket", "Liquid"):
            assert edge_counts(part.mesh) == {2}, part.name


@pytest.mark.parametrize("H", [1.2, 0.25, 0.1])  # full, just above the head, inside the head
def test_drawn_liquid_holds_the_batch_volume(H):
    spec = EquipmentSpec(T=1.2, H=H, D=0.4, impeller="pitched_blade")
    liquid = next(p for p in build_equipment(spec, "full") if p.name == "Liquid")
    assert liquid.mesh.signed_volume() == pytest.approx(spec.V, rel=0.01)


def test_impeller_sits_inside_the_vessel_below_the_liquid():
    for impeller in IMPELLERS:
        spec = EquipmentSpec(T=0.5, H=0.5, D=0.17, impeller=impeller)
        agitator = next(p for p in build_equipment(spec, "full") if p.name == "Agitator").mesh.vertices
        blades = agitator[agitator[:, 2] < spec.level]  # the shaft continues above the liquid
        assert np.hypot(blades[:, 0], blades[:, 1]).max() <= spec.D / 2 * 1.02 + 1e-9
        a, h = spec.T / 2, spec.head_depth
        r = np.hypot(blades[:, 0], blades[:, 1])
        head = -h * np.sqrt(np.clip(1 - (r / a) ** 2, 0, None))
        assert (blades[:, 2] > head).all(), impeller  # nothing pokes through the bottom head


@pytest.fixture(scope="module")
def scan():
    return run_study(Study.from_yaml(EXAMPLE))


def test_spec_follows_the_screened_geometry(scan):
    for V, ctx in scan.contexts.items():
        spec = spec_from_context(ctx)
        assert spec.T == pytest.approx(ctx.geom.T)
        assert spec.D == pytest.approx(ctx.geom.D)
        assert spec.V == pytest.approx(ctx.geom.V_working, rel=1e-9)
        assert spec.impeller == ctx.design.impeller.type
        assert spec.rpm == pytest.approx(ctx.agitation.N * 60)


def test_exports_are_in_millimetres(scan):
    spec = spec_from_context(scan.contexts[1.0])
    parts = build_equipment(spec, "full")
    obj = to_obj(parts)
    assert "o Shell" in obj and "o Agitator" in obj and "o Liquid" not in obj
    xs = [float(line.split()[1]) for line in obj.splitlines() if line.startswith("v ")]
    assert max(xs) == pytest.approx(1000 * (spec.T / 2 + 2 * spec.wall + spec.jacket_gap), rel=0.2)
    stl = to_stl(parts)
    n = struct.unpack("<I", stl[80:84])[0]
    assert len(stl) == 84 + 50 * n
    assert n == sum(len(p.mesh.faces) for p in parts if p.export)


def test_simulator_payload_decodes_to_the_model(scan):
    """The packed meshes the 3-D simulator receives decode back to the model within 0.1 mm."""
    import base64

    from ullage.web.equipment import drawn_levels, model_payload

    spec = spec_from_context(scan.contexts[max(scan.contexts)])
    payload = model_payload(spec)
    parts = {p.name: p for p in build_equipment(spec, "full", segments=72)}
    lo, span = np.array(payload["lo"]), np.array(payload["span"])
    roles = {p["role"] for p in payload["parts"]}
    assert {"shell", "jacket", "liquid", "agitator", "drive", "baffles", "supports"} <= roles
    for p in payload["parts"]:
        q = np.frombuffer(base64.b64decode(p["pos"]), dtype="<i2").reshape(-1, 3)
        v = lo + (q.astype(float) + 32768) / 65535 * span
        idx = np.frombuffer(base64.b64decode(p["idx"]), dtype="<u4" if p["idx32"] else "<u2").reshape(-1, 3)
        ref = parts[p["name"]].mesh
        assert np.abs(v - ref.vertices).max() < 1e-4
        assert np.array_equal(idx, ref.faces)
        assert p["cut"] == (p["role"] in {"shell", "jacket", "liquid", "baffles"})
    assert payload["feed_end"] is not None and len(payload["feed_end"]) == 3
    # the level of an empty vessel is the bottom of the head; of the full batch, the drawn level
    z = drawn_levels(spec, [0.0, 0.5, 1.0])
    assert z[0] == pytest.approx(-spec.head_depth, abs=1e-5) and z[-1] == pytest.approx(spec.level, abs=1e-5)
    assert z[0] < z[1] < z[2]
    import json

    assert len(json.dumps(payload)) < 1_000_000  # sent to the browser on every rerun
