"""Assemble in physical metres. +X forward, +Z vertical. Compensate odd permutations."""

import sys
import re
import json
import numpy as np
from batch46_source import OUT
from batch46_paint import atlas
from scipy.spatial.transform import Rotation
import trimesh

LENGTH = dict(
    AFT09=6.05,
    AFT10=7.65,
    ZBD03=5.3,
    ZBD05=9.5,
    ZBD05A=9.5,
    VN20=7.35,
    ZSL92=6.67,
    ZSL92B=6.67,
    Z92FS=6.67,
    C625=8.0,
    HQ9=12.0,
    HQ9B=12.0,
    HQ17=8.9,
    HQ17A=9.8,
    PGZ09=6.72,
    S300C=13.53,
    S400C=13.53,
    HQ12=10.1,
    CJ1K=16.85,
    CJ100=16.8,
    CH901=1.5,
    ZFPV100=0.64,
    Z19H=12.16,
    Z21H=15.95,
    KJ600=18.2,
    AG600=38.9,
    D055=180,
    D052C=154,
    D052D=157,
    D052DL=161,
    F054A=134,
    F054B=147,
    C056A=89,
)
ALIAS = dict(
    ZBD05A="ZBD05",
    ZSL92B="ZSL92",
    Z92FS="ZSL92",
    HQ9B="HQ9",
    HQ17A="HQ17",
    D052DL="D052D",
    F054A="F054B",
    Z19H="Z19E",
    Z21H="Z19E",
)
SHIPS = ("D055", "D052C", "D052D", "D052DL", "F054A", "F054B", "C056A")
TEL = ("HQ9", "HQ9B", "S300C", "S400C")
HELI = ("Z19H", "Z21H")
AIR = ("KJ600", "AG600")


def axes(v, *dirs):
    a = np.eye(3)[np.abs(dirs) - 1].T * np.sign(dirs)
    assert np.linalg.det(a) > 0
    return (v @ a).astype("f")


def weld(v):
    _, inv = np.unique(np.ascontiguousarray(v.round(5), "f").view("V12"), return_inverse=True)
    faces = inv.reshape(-1, 3)
    order = np.sort(faces, axis=1)
    _, ids = np.unique(
        np.ascontiguousarray(order).view("V24" if order.itemsize == 8 else "V12"), return_index=True
    )
    ids = ids[np.all(np.diff(order[ids], axis=1) > 0, axis=1)]
    p, q, r = v[ids].transpose(1, 0, 2)
    good = np.linalg.norm(np.cross(q - p, r - p), axis=1) > 1e-9
    return np.sort(ids[good])


def center(v):
    return (v.min((0, 1)) + v.max((0, 1))) / 2


def assemble(key):
    folder = OUT / key
    folder.mkdir(exist_ok=True)
    k = ALIAS.get(key, key)
    raw = np.load(OUT / k / "raw.npz")
    v = raw["v"]
    g = raw["g"]
    names = raw["names"]
    t = raw["t"] if "t" in raw else np.zeros((len(v), 3, 2), "f")
    m = raw["m"] if "t" in raw else np.full(len(v), -1, "i")
    nsrc = len(v)
    keep = np.ones(len(v), bool)
    nodes = {"Chassis": [None, [0.0, 0.0, 0.0]]}

    def node(name, p=(0, 0, 0), parent="Chassis"):
        nodes[name] = [parent, np.asarray(p, float).tolist()]
        return name

    def pivot(point, axis=None, i=1):
        a = node(f"Tourelle_{i:02}", point)
        b = node(f"Axe_Canon_{i:02}", point if axis is None else axis, a)
        node(f"Canon_{i:02}", point if axis is None else axis, b)
        return a, b

    extras = []

    def extra(tri, bone="Chassis", color=-1):
        extras.append((np.array(tri, "f"), bone, color))

    def cube(p, size, bone="Chassis", color=-1):
        extra(trimesh.creation.box(extents=size).triangles + p, bone, color)

    def tube(a, b, r, bone="Chassis", color=-1):
        extra(trimesh.creation.cylinder(r, segment=[a, b], sections=16).triangles, bone, color)

    if k == "ZBD05":
        keep = g < 2
        v[g == 1] += [0.0, 18.9 - 12.4169, 6.71 + 2.11]
    if k == "KJ600":
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components

        v = np.unique(v.reshape(-1, 9), axis=0).reshape(-1, 3, 3)
        v = (v @ Rotation.from_euler("x", np.degrees(np.arctan(0.5)), degrees=True).as_matrix()).astype("f")
        _, rev = np.unique(np.ascontiguousarray(v.round(4)).view("V12"), return_inverse=True)
        f = rev.reshape(-1, 3)
        size = rev.max() + 1
        _, parts = connected_components(
            coo_matrix(
                (np.ones(f.size, "b"), (f.ravel(), np.roll(f, 1, axis=1).ravel())), shape=(size, size)
            ),
            directed=False,
        )
        g = parts[f[:, 0]]
        # A separate display support and duplicate wheel at the tail are not aircraft components.
        keep = np.ones(len(v), bool)
        for j in np.unique(g):
            w = v[g == j]
            p = center(w)
            if len(w) == 2094 or (len(w) == 720 and p[1] < 15):
                keep[g == j] = False
        m = np.full(len(v), -1, "i")
        t = np.zeros((len(v), 3, 2), "f")
    if k == "ZFPV100":
        keep = g != 0
    if k == "AFT09":
        keep = g > 3
    if k == "HQ17":
        keep = g >= 8
    if k == "Z19E":
        keep = (g >= 76) & (~np.isin(g, [94, 95, 101]) if key == "Z21H" else True)
    if k == "D055":
        keep = v[:, :, 1].max(1) < 0.52
    if k == "F054B":
        keep = g != 5
    if k in ("S300C", "S400C"):
        keep = np.array([not n.startswith(("fx_", "msl_", "stand_")) for n in names])[g]
    if k == "HQ12":
        keep = g == 0
    if k == "CJ100":
        keep = g == 0
    if k == "CJ1K":
        from batch46_truck import chassis

        v, g = chassis(v, g)
        m = np.full(len(v), -1, "i")
        t = np.zeros((len(v), 3, 2), "f")
        keep = np.ones(len(v), bool)
    v, g, m, t = v[keep], g[keep], m[keep], t[keep]
    kind = "sea" if key in SHIPS else "heli" if key in HELI else "air" if key in AIR else "land"
    if k in ("KJ600", "S300C", "S400C", "ZBD03"):
        v = axes(v, 2, -1, 3)
    elif k in ("AG600", "D055", "HQ12"):
        v = axes(v, -1, -2, 3)
    elif k == "F054B":
        v = axes(v, -1, 3, 2)
    elif k == "C056A":
        v = axes(v, 1, -3, 2)
    elif k == "CH901":
        v = axes(v, 3, 2, -1)
    elif k not in ("D052D", "CJ1K"):
        v = axes(v, -2, 1, 3)
    if key == "D052DL":
        # Stretch only the aft landing deck.
        v[:, :, 0] += np.clip((v[:, :, 0] - 32.0) / 27.0, -1, 0) * 4.0
    if key == "F054A":
        v[:, :, 2] *= 0.91
    bounds = v.min((0, 1)), v.max((0, 1))
    origin = center(v)
    origin[2] = bounds[0][2]
    dim = np.ptp(v, axis=(0, 1))
    target = LENGTH[key]
    s = target / dim[0]
    if kind == "sea":
        origin[2] = {"D055": 0.377, "D052D": 0, "D052C": 0, "F054B": -7.12, "C056A": -4.21}[k]
    if key == "D055":
        origin[1] = -0.066
    if key == "D052C":
        origin[1] = 0.38
    if key == "ZFPV100":
        origin = center(v)
        s = target / dim[1]
    if key == "CH901":
        origin = center(v)
    if key in HELI:
        origin = np.array([0, 0, 0.0])
        s = target / 12.162
    if key in AIR:
        origin[2] = center(v)[2]
    v = (v - origin.astype("f")) * s
    if k == "HQ9":
        v[:, :, 1] *= 0.832
    if k == "HQ12":
        v[:, :, 1] *= 0.755
    if k == "KJ600":
        # Reduce the toy-like rudder thickness and seat its root inside the stabilizer.
        for j in (6, 11, 15, 20):
            p = center(v[g == j])
            v[g == j, :, 1] = p[1] + (v[g == j, :, 1] - p[1]) * 0.32
            v[g == j, :, 0] += 0.145
            v[g == j, :, 2] += 0.078
        v[g == 12, :, 2] = 0.22 + (v[g == 12, :, 2] - 0.22) * 0.55
        for j in (13, 16):
            # Taper the original constant-section outer wing.
            v[g == j, :, 2] = 0.17 + (v[g == j, :, 2] - 0.17) * (1.04 - abs(v[g == j, :, 1]) * 0.068)
        trunc = ~np.isin(g, [5, 7])
        v, g, m, t = (a[trunc] for a in (v, g, m, t))
    parts = np.full(len(v), "Chassis", dtype="<U24")
    x, y, z = v.mean(1).T

    def at(a, b, c):
        return (np.asarray([a, b, c]) - origin) * s

    def assign(sel, bone):
        parts[sel] = bone

    if k in ("S300C", "S400C"):
        load = np.array([n.startswith(("pack_", "lid_", "cyl_")) for n in names])[g]
        a, b = pivot(at(-5.82, 0, 1.49))
        assign(load, b)
    elif k == "HQ9":
        # The printed TEL is one solid shell. Close both sides of the hinge split.
        from batch46_truck import split_hq

        v, t, m, parts = split_hq(v, t, m, origin, s)
        a, b = pivot(at(-0.78, 0, -0.054))
        if key == "HQ9B":
            for side in (-1, 1):
                q = at(0.34, side * 0.216, 0.12)
                tube(q, q + [0, 0.09 * side, 0], 0.48, color=-3)
                tube(q + [0, 0.08 * side, 0], q + [0, 0.12 * side, 0], 0.27)
    elif k == "AFT09":
        a, b = pivot(at(-1.36, 0, 2.03), at(-1.39, 0, 2.82))
        assign(np.isin(g, [6, 7]), a)
        assign(np.isin(g, [5, 22]), b)
        for j in range(4):
            q = at(-1.335, (-1) ** j * (0.66 if j < 2 else 0.48), 2.899)
            node("AA_1_" + str(j + 1), q, b)
            # Sealed transport/launch containers remain after the shot.
            tube(q + [-0.704, 0, 0.091], q + [0.707, 0, 0.091], 0.083, b)
            for offset in [-0.707, -0.47, 0.47, 0.71]:
                tube(q + [offset - 0.018, 0, 0.091], q + [offset + 0.018, 0, 0.091], 0.091, b, -3)
    elif k == "AFT10":
        a, b = pivot(at(-1.8, 0, 2.1), at(-1.95, 0, 2.8))
        assign(np.isin(g, [11, 15]), a)
        assign((g >= 1) & (g <= 9), b)
    elif k == "ZSL92":
        a, b = pivot(at(-0.47, 0, 2.39), at(-0.03, 0, 2.61))
        assign(np.array(["turret" in n for n in names])[g], a)
        assign(np.array(["gun" in n for n in names])[g], b)
        if key == "Z92FS":
            q = at(0.15, 0.31, 2.68)
            cube(q, [0.46, 0.18, 0.17], b)
            tube(q, q + [0.56, 0, 0], 0.049, b, -3)
        if key == "ZSL92B":
            q = at(-0.54, -0.41, 3.13)
            cube(q, [0.21, 0.21, 0.19], a)
            cube(q + [0.105, 0, 0], [0.04, 0.145, 0.085], a, -4)
    elif k == "ZBD03":
        a, b = pivot(at(-0.66, 0, 2.04))
        assign(g == 1, a)
    elif k == "ZBD05":
        a, b = pivot(at(-18.9, 0, 6.7))
        assign(g == 1, a)
        if key == "ZBD05A":
            for sign in (-1, 1):
                q = at(-21, sign * 10, 12.8)
                cube(q, [1.29, 0.34, 0.38], a)
                for j in (-1, 1):
                    cube(q + [0.65, j * 0.086, 0], [0.025, 0.14, 0.29], a, -3)
    elif k == "VN20":
        a, b = pivot((-0.69, 0, 1.91))
        assign(z > 2.03, a)
    elif k == "C625":
        a, b = pivot(at(-0.21, -0.049, 0.027), at(-0.21, -0.049, 0.51))
        a2, b2 = pivot(at(-0.21, -0.049, 0.027), at(-0.21, -0.049, 0.51), 2)
        assign((g == 2) | (g == 3), a)
        assign(g == 0, b)
        assign(g == 1, b2)
        assign(
            (g == 3) & (v[:, :, 2].max(1) > 3.665) & (x < -1.53), node("radar", (-1.782, -0.043, 3.437), a)
        )
    elif k in ("PGZ09", "HQ17"):
        a, b = pivot(at(-0.58, 0, 2.18 if k == "HQ17" else 2.0), at(-0.5, 0, 2.82))
        assign(
            np.array([bool(re.search(r"turret|antenna_target|optic|radar|smoke_grenade", n)) for n in names])[
                g
            ],
            a,
        )
        if k == "HQ17":
            assign(np.isin(g, [64, 65]), a)
            # Raise the four inset sloping access covers above the segmented turret armour.
            r = v / s + origin
            height = r[:, :, 2]
            corners = (
                (height > 2.89)
                & (height < 3.365)
                & (abs(abs(r[:, :, 1]) - 0.8 * (3.94 - height) - 0.34) < 0.048)
            )
            touch = corners & (np.isclose(height, 3.335, atol=0.002) | np.isclose(height, 2.916, atol=0.002))
            assert touch.any()
            v[:, :, 1][touch] += 0.008 * np.sign(v[:, :, 1][touch])
            assign(g == 10, node("radar", at(-1.91, 0, 3.72), a))
        if k == "PGZ09":
            pivot(at(-1.45, 0, 2.0), at(-1.53, 0, 2.343))
            assign(np.isin(g, [2, 4]), node("radar", at(-2.511, 0, 3.04), a))
            assign(g == 1, a)
        assign(np.array(["gun_" in n for n in names])[g], b)
        if key == "HQ17A":
            from batch46_truck import wheeled

            body = parts == "Chassis"
            v, t, m, parts = (r[~body] for r in (v, t, m, parts))
            wheeled(extra, cube, tube)
    elif key == "HQ12":
        a, b = pivot((-2.38, 0, 2.06), (-2.28, 0, 3.11))
        tube((-2.38, 0, 1.83), (-2.38, 0, 2.26), 0.83, a)
        cube((-2.29, 0, 2.57), (1.27, 1.17, 0.77), a)
        cube((-2.29, 0, 3.05), (0.66, 1.08, 0.69), b)
        for j in range(2):
            side = (-1) ** j
            y = side * 0.955
            node("AA_1_" + str(j + 1), (-1.48, y, 3.465), b)
            tube((-2.28, 0, 3.11), (-2.28, y, 3.11), 0.22, b, -5)
            cube((-1.51, y, 3.075), (5.12, 0.29, 0.155), b)
            for x0 in (-3.46, -1.19, 0.45):
                cube((x0, y, 3.19), (0.14, 0.57, 0.145), b, -5)
            tube((-2.29, 0.48 * side, 2.31), (-3.22, 0.48 * side, 3.1), 0.087, a)
            cube((3.91, side * 1.31, 1.84), (0.91, 0.10, 0.83))
            cube((4.1, side * 1.38, 2.51), (0.12, 0.06, 0.54), color=-5)
        for j in (-1, 1):
            cube((4.93, j * 0.99, 1.11), (0.21, 0.48, 0.22), color=-6)
            cube((4.66, j * 0.61, 2.62), (0.18, 0.035, 0.84))
            tube((3.84, j * 1.49, 2.66), (3.84, j * 1.81, 2.74), 0.025)
            cube((3.84, j * 1.81, 2.7), (0.08, 0.205, 0.36), color=-3)
        for z1 in np.arange(1.2, 1.78, 0.093):
            cube((5.021, 0, z1), (0.065, 1.55, 0.039), color=-3)
    elif key.startswith("CJ"):
        a, b = pivot((-5.55, 0, 2.07))
        if key == "CJ1K":
            assign(g == 1, b)
            cube((6.05, 0, 2.72), (3.82, 2.65, 1.42))
            cube((6.34, 0, 3.49), (3.42, 2.77, 0.124))
            for side in [-1, 1]:
                cube((7.995, side * 0.66, 2.99), (0.083, 1.2, 0.66), color=-4)
                cube((6.97, side * 1.387, 2.98), (1.21, 0.097, 0.65), color=-4)
                cube((8.05, side * 1.1, 1.65), (0.12, 0.40, 0.19), color=-6)
                tube((7.71, side * 1.3, 3.21), (7.81, side * 1.72, 3.17), 0.035)
                cube((7.82, side * 1.73, 3.05), (0.08, 0.25, 0.38), color=-3)
            for h in np.arange(1.23, 2.44, 0.135):
                cube((8.09, 0, h), (0.076, 1.63, 0.062), color=-3)
        else:
            for j in range(8):
                cube((8.402, 0, 1.51 + 0.087 * j), (0.053, 1.84, 0.039), color=-3)
            cube((8.397, 0, 1.31), (0.21, 3.64, 0.16), color=-5)
            for sign in (-1, 1):
                cube((8.386, sign * 1.285, 1.6), (0.125, 0.43, 0.165), color=-6)
                tube((7.61, sign * 1.756, 3.44), (7.59, sign * 2.141, 3.36), 0.035)
                tube((7.59, sign * 2.14, 3.36), (7.57, sign * 2.14, 2.87), 0.024)
                cube((7.57, sign * 2.14, 3.04), (0.105, 0.214, 0.38), color=-3)
                cube((6.33, sign * 1.85, 2.41), (0.28, 0.055, 0.06), color=-3)
                for j in range(7):
                    cube((5.125 + j * 0.119, sign * 1.82, 3.078), (0.06, 0.078, 0.59), color=-3)
                for i in range(3):
                    cube((-0.95 + i * 0.98, sign * 1.78, 1.956), (0.921, 0.175, 0.901))
                    cube((-0.95 + i * 0.98, sign * 1.87, 2.226), (0.26, 0.039, 0.058), color=-5)
                cube((-1.56, sign * 0.76, 3.41), (11.88, 1.48, 1.53), b)
                cube((4.42, sign * 0.76, 3.41), (0.11, 1.42, 1.44), b, -3)
                for j in range(11):
                    cube((-7.32 + 1.15 * j, sign * 0.76, 4.18), (0.108, 1.493, 0.063), b)
                    cube((-7.32 + 1.15 * j, sign * 1.508, 3.46), (0.107, 0.09, 1.435), b)
    elif key in SHIPS:
        from batch46_truck import ship

        ship(key, v, parts, pivot, node, cube, tube)
    elif key in HELI:
        from batch46_truck import helicopter

        helicopter(key, v, g, parts, s, node, pivot, tube, cube, extra)
    elif key in AIR:
        if key == "KJ600":
            for i, side in enumerate([-1, 1], 1):
                q = np.array([3.385, 3.19 * side, -0.663 if side < 0 else -0.766])
                blade = node("Prop" + str(i), q)
                tube(q + [-0.38, 0, 0], q + [-0.12, 0, 0], 0.45, color=-3)
                tube(q + [-0.13, 0, 0], q + [0.15, 0, 0], 0.32, blade, -5)
                bulb = trimesh.creation.icosphere(subdivisions=2)
                extra(bulb.triangles * [0.38, 0.31, 0.31] + q + [0.13, 0, 0], blade, -5)
                for angle in range(0, 360, 60):
                    rot = Rotation.from_euler("x", angle, degrees=True).as_matrix()
                    for start, end, col in [(0.205, 1.374, -3), (1.374, 1.46, -6)]:

                        def section(r):
                            w = 0.097 + 0.046 * np.sin((r - 0.22) * 2.48)
                            return [
                                [x - y * 0.24, y + 0.133 * (r - 0.56) ** 2, r]
                                for x in (-0.026, 0.026)
                                for y in (-w, w)
                            ]

                        extra(
                            trimesh.convex.convex_hull(np.array(section(start) + section(end))).triangles
                            @ rot
                            + q,
                            blade,
                            col,
                        )
                tube(q + [-2.67, side * 0.5, -0.12], q + [-3.6, side * 0.59, -0.21], 0.182, color=-3)
                for j in range(4):
                    cube((-0.23 + j * 0.27, side * 3.842, -0.7), (0.136, 0.035, 0.31), color=-3)
            assign(np.isin(g, [8, 9, 18]), "Gear")
            for j in (8, 9, 18):
                q = center(v[g == j])
                tube(q, q + [0.05, 0, 1.03], 0.09, "Gear", -5)
                tube(q + [0, 0, 0.22], q + [-0.41, 0, 0.89], 0.042, "Gear", -5)
                for side in (-1, 1):
                    tube(q, q + [0, side * 0.38, 0], 0.203, "Gear", -5)
            for side in (-1, 1):
                for xx in (6.33, 5.4, 4.75):
                    cube((xx, 0.99 * side, -0.36), (0.30, 0.113, 0.30), color=-4)
                for ix in range(4):
                    tube(
                        (-0.21, side * (5.5 + 0.39 * ix), 0.21),
                        (-0.76, side * (5.5 + 0.39 * ix), 0.21),
                        0.044,
                    )
            tube((8.75, 0, -0.59), (9.24, 0, -0.64), 0.035)
        else:
            for j, yy in enumerate([-12.476, -6.301, 6.301, 12.476], 1):
                q = np.array([8.85, yy, 0.119])
                sel = (x > at(33.15, 0, 0)[0]) & (abs(y - q[1]) < 2.65) & (abs(z - q[2]) < 2.46)
                assign(sel, node("Prop" + str(j), q))
            gear = (
                (x > at(53, 0, 0)[0]) & (x < at(64, 0, 0)[0]) & (abs(y) < 0.84) & (z < at(0, 0, -17.8)[2])
            ) | (
                (abs(x - at(10.7, 0, 0)[0]) < 1.55)
                & (abs(y) > 1.48)
                & (abs(y) < 3.24)
                & (z < at(0, 0, -13.4)[2])
            )
            assign(gear, "Gear")
        node("LandingGear")
        node("Train")
        node("Cockpit", (target * 0.34, 0, 0))
    elif key == "ZFPV100":
        for j, i in enumerate([2, 33, 35, 36], 1):
            assign(g == i, node("Prop" + str(j), center(v[g == i])))
    if k in ("ZBD03", "ZBD05", "VN20"):
        px, py, pz, tip = {
            "ZBD03": (-0.165, 0.031, 1.888, 1.956),
            "ZBD05": (-0.32, 0.001, 2.677, 1.697),
            "VN20": (0.06, 0.118, 2.032, 1.584),
        }[k]
        if k == "VN20":
            assign((parts == a) & ((v[:, :, 0].min(1) < -2.2) | (z < 2.052)), "Chassis")
        axis = np.array([px, py, pz])
        pivot(nodes[a][1], axis)
        barrel = (
            (v[:, :, 0].max(1) > px + 0.07)
            & (abs(v[:, :, 1] - py).max(1) < 0.21)
            & (abs(v[:, :, 2] - pz).max(1) < 0.19)
            & (v[:, :, 0].min(1) > px - 0.47)
        )
        assert barrel.any()
        assign(barrel, b)
    if "Tourelle_01" not in nodes and key not in ("ZFPV100", "CH901"):
        pivot((0, 0, 0))
    if kind == "land" and key not in ("ZFPV100", "CH901"):
        for i in range(1, 4):
            bone = f"Axe_Canon_{i:02}"
            if bone not in nodes:
                pivot(nodes["Tourelle_01"][1], i=i)
            pos = np.asarray(nodes[bone][1])
            for j in range(1, 9):
                point = pos + [min(target * 0.38, 2.5), (-1) ** j * 0.24, 0.13]
                if k in ("ZBD03", "ZBD05", "VN20") and i == 1:
                    point = np.array([tip, py, pz])
                if key in TEL:
                    point = pos + [min(target * 0.54, 7.1), (-1) ** j * 0.54, 0.57 + (j // 3) * 0.47]
                node(f"Fx_Tourelle_{i:02}_Tir_{j:02}", point, bone)
        node("Fx_Stress_01", (0, 0, 1.45))
        node("Fx_Stress_02", (-target * 0.32, 0, 1.4))
    if extras:
        v = np.concatenate([v] + [a for a, _, _ in extras])
        t = np.concatenate([t, np.zeros((len(v) - len(t), 3, 2), "f")])
        m = np.concatenate([m] + [np.full(len(a), col, "i") for a, bone, col in extras])
        parts = np.concatenate([parts] + [np.full(len(a), bone, dtype="<U24") for a, bone, col in extras])
    if key == "F054A":
        # Scaling the donor above the world origin also scaled its water
        # plane. Translate every attachment except the origin and wake.
        dz = 7.12 * (1.0 - .91) * s
        v[:,:,2] -= dz
        for tag, (_, pos) in nodes.items():
            if tag not in ("Chassis", "Fx_Sillage"):
                pos[2] -= float(dz)
    if k in ("AFT09", "ZSL92", "C625", "S300C", "S400C", "HQ12", "HQ9", "CJ1K", "CJ100") or key == "HQ17A":
        from batch46_truck import wheels

        mask = None
        if k in ("C625", "AFT09", "ZSL92", "S300C", "S400C"):
            mask = np.zeros(len(v), bool)
            mask[: len(g)] = np.array(
                [
                    bool(re.search(r"(#wheel_|^wheel_|^body_(hubs|tread|wheels))", name.lower()))
                    for name in names
                ]
            )[g]
        wheels(key, v, parts, node, mask)
    ids = weld(v)
    v, t, m, parts = (a[ids] for a in (v, t, m, parts))
    if key == "D055":
        from batch46_panels import orient_pieces

        orient_pieces(v, t, np.ones(len(v), bool))
    if key in ("HQ17", "HQ17A", "S300C", "S400C"):
        from batch46_panels import panels, trim

        v, t, m, parts = trim(v, t, m, parts)
        v = panels(v)
        if key in ("HQ17", "HQ17A"):
            from batch46_panels import radar_back

            v, t, m, parts = radar_back(v, t, m, parts)
    print("BUILD", key, nsrc, len(v), np.ptp(v, axis=(0, 1)), flush=True)
    for gear in [False, True] if key in AIR else [False]:
        out = ("LG" if gear else "") + key
        dest = OUT / out
        dest.mkdir(exist_ok=True)
        sel = (parts == "Gear") if gear else (parts != "Gear")
        p = v[sel]
        groups = parts[sel]
        if gear:
            groups[:] = "Chassis"
        uv = atlas(out, k, p, t[sel], m[sel], kind, groups)
        from batch48_paint import RIMS
        rolling = np.char.startswith(groups, "Roue_") if out in RIMS else False
        for col, i in ((-3, 0), (-4, 2), (-5, 7), (-6, 4)):
            res = 1024 if gear else 2048
            if out not in ("AG600", "KJ600"):
                uv[(m[sel] == col) & np.logical_not(rolling)] = [(i * 16 + 8) / res, 1 - 7.5 / res]
        files = {"Chassis": nodes["Chassis"]} if gear else nodes
        np.savez(dest / "prepared.npz", v=p, t=uv, parts=groups)
        desc = dict(
            key=out,
            source=k,
            scale=float(s),
            kind=kind,
            src=nsrc,
            faces=len(p),
            origin=origin.tolist(),
            nodes=files,
        )
        (dest / "rig.json").write_text(json.dumps(desc, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    import traceback

    for key in sys.argv[1:] or LENGTH:
        try:
            assemble(key)
        except Exception:
            print("FAILED", key)
            traceback.print_exc()
