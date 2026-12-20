"""Local attachment geometry in model metres. Keeps non-rendered print supports outside the game."""

import numpy as np
import trimesh
from math import pi, cos, sin


def split_hq(v, t, m, origin, s):
    # Clip against the turntable deck. The original hull and four canisters
    # are joined even along the bottom edges of the cylinders.
    origin = np.asarray(origin)
    p = v / s + origin
    in_bay = (p[:, :, 0].mean(1) < 0.153) & (p[:, :, 2].mean(1) > -0.062)
    parts = np.where(in_bay, "Axe_Canon_01", "Chassis").astype("<U24")
    return v, t, m, parts


def wheeled(extra, cube, tube):
    # 8x8 chassis. The tracked vehicle is only used above the turret ring.
    cube((0, 0, 1.18), (9.45, 2.65, 0.87))
    cube((-0.12, 0, 1.85), (9.55, 3.04, 0.49))
    cube((3.38, 0, 2.35), (2.79, 2.94, 1.32))
    cube((4.78, 0, 2.54), (0.08, 2.78, 0.56), color=-4)
    cube((4.83, 0, 2.55), (0.05, 0.088, 0.56))
    cube((4.81, 0, 1.41), (0.34, 3.1, 0.27), color=-3)
    for side in [-1, 1]:
        cube((3.69, side * 1.48, 2.55), (1.46, 0.08, 0.53), color=-4)
        cube((3.08, side * 1.49, 2.10), (0.85, 0.07, 0.22))
        for x in (-3.45, -1.37, 1.36, 3.43):
            a, b = side * 1.06, side * 1.533
            tube((x, a, 0.704), (x, b, 0.704), 0.704, color=-3)
            tube((x, b, 0.704), (x, b + 0.045 * side, 0.704), 0.398)
            tube((x, b + 0.046 * side, 0.704), (x, b + 0.108 * side, 0.704), 0.176, color=-3)
            for j in range(8):
                p = (x + 0.294 * cos(j * pi / 4), b + 0.05 * side, 0.704 + 0.294 * sin(j * pi / 4))
                tube(p, np.array(p) + (0, side * 0.035, 0), 0.036, color=-5)
            cube((x, side * 1.39, 1.54), (1.92, 0.48, 0.16))
        for i in range(14):
            cube((-3.72 + i * 0.19, side * 1.53, 1.86), (0.079, 0.052, 0.28), color=-3)
        cube((4.82, side * 1.18, 1.89), (0.13, 0.31, 0.22), color=-6)
    tube((-0.58, 0, 2.04), (-0.58, 0, 2.446), 1.15)
    # Cab panel edging, rear service hatches, windscreen framing and separate mirrors.
    for i in range(7):
        cube((4.799, 0, 1.668 + 0.081 * i), (0.078, 1.59, 0.044), color=-3)
    cube((3.53, 0, 3.034), (2.64, 3.035, 0.086))
    for s in (-1, 1):
        cube((4.832, 0.89 * s, 2.538), (0.035, 0.052, 0.58))
        tube((4.384, s * 1.451, 2.91), (4.46, s * 1.8, 2.97), 0.026)
        cube((4.46, s * 1.79, 2.765), (0.095, 0.201, 0.458), color=-3)
        cube((3.43, s * 1.52, 2.554), (0.074, 0.075, 0.584))
        cube((3.011, s * 1.526, 2.171), (0.21, 0.048, 0.057), color=-3)
        cube((4.854, s * 1.185, 1.87), (0.054, 0.443, 0.091), color=-6)
        tube((2.602, s * 1.489, 2.322), (2.602, s * 1.489, 2.861), 0.035, color=-5)
        for i in range(3):
            cube((-0.776 + 0.724 * i, s * 1.525, 1.908), (0.69, 0.086, 0.501))
            cube((-0.776 + 0.724 * i, s * 1.577, 2.055), (0.188, 0.041, 0.052), color=-3)
        cube((-4.925, s * 0.761, 1.825), (0.098, 1.377, 0.461))
        cube((-4.931, s * 1.295, 1.473), (0.132, 0.192, 0.116), color=-6)


def chassis(v, g):
    # Printing plates store each half with the body-up direction on Y.
    # Restore the two five-axle frame sections, cab, ten wheels and twin box lids.
    arrays = []
    parts = []

    def piece(i, pt, size, ax=(1, -3, 2), part=0):
        q = v[g == i]
        q = q[:, :, (np.abs(ax) - 1)] * np.sign(ax)
        assert np.linalg.det(np.eye(3)[np.abs(ax) - 1] * np.sign(ax)[:, None]) > 0
        q = (q - (q.min((0, 1)) + q.max((0, 1))) / 2) * np.asarray(size) / np.ptp(q, axis=(0, 1)) + pt
        arrays.append(q)
        parts.append(np.full(len(q), part, "i"))

    piece(38, (4.14, 0, 1.556), (7.64, 2.81, 2.87), (-1, 3, 2))
    piece(153, (-4.352, 0, 1.385), (9.44, 2.79, 1.99), (-1, 3, 2))
    piece(114, (5.51, 0, 2.48), (5.12, 2.86, 2.06), (-1, -2, 3))
    piece(123, (-0.8, 0, 2.54), (9.73, 2.51, 0.49))
    piece(40, (-4.9, 0, 3.45), (6.19, 2.76, 1.21), (-1, 3, 2), 1)
    piece(61, (1.066, 0, 3.45), (5.748, 2.76, 1.21), (-1, 3, 2), 1)
    for i, xx in enumerate([5.88, 3.21, -2.60, -4.98, -7.37]):
        for j, side in enumerate([-1, 1]):
            piece(154 + 2 * i + j, (xx, side * 1.239, 0.785), (1.57, 0.523, 1.57))
            hub = trimesh.creation.cylinder(
                0.461, segment=[(xx, side * 1.23, 0.785), (xx, side * 1.492, 0.785)], sections=28
            )
            arrays.append(hub.triangles)
            parts.append(np.zeros(len(hub.faces), "i"))
    return np.concatenate(arrays).astype("f"), np.concatenate(parts)


def ship(key, v, parts, pivot, node, cube, tube):
    x, y, z = v.mean(1).T
    length = np.ptp(v[:, :, 0])
    beam = np.ptp(v[:, :, 1])
    deck = np.percentile(v[(x > length * 0.27) & (x < length * 0.4), :, 2], 76)
    if key in ("F054A", "F054B", "C056A"):
        # Bottom-only mounting holes and the sacrificial round footing are print artefacts.
        deck = 5.45 if key != "C056A" else 4.7
    size = {"D055": 1.08, "C056A": 0.68, "F054A": 0.79, "F054B": 0.87}.get(key, 1)
    # Native gun, missile bay and CIWS station names follow the two Chinese naval donors.
    gun_pos = {
        "D055": 0.321,
        "D052C": 0.322,
        "D052D": 0.319,
        "D052DL": 0.325,
        "F054B": 0.333,
        "F054A": 0.333,
        "C056A": 0.318,
    }[key]
    p = length * gun_pos
    near = (abs(x - p) < 0.059 * length) & (abs(y) < 0.17 * beam)
    if near.any():
        deck = float(np.percentile(z[near], 30))
    # Positions measured from each hull's trunnion, in metres. Filter by all
    # three vertices so a long deck face never follows the gun in traverse.
    p, cy, base, trunnion, cz, tip = {
        "D055": (60.7, -0.078, 9.32, 63.75, 11.45, 70.48),
        "D052C": (48.5, -0.381, 5.67, 51.02, 8.03, 54.48),
        "D052D": (50.34, 0, 7.02, 52.89, 9.425, 58.34),
        "D052DL": (52.42, 0, 7.02, 54.92, 9.421, 60.35),
        "F054A": (42.58, 0, 7.16, 44.51, 8.75, 47.79),
        "F054B": (46.73, 0, 7.25, 48.79, 9.14, 52.43),
        "C056A": (26.21, 0, 4.0, 27.92, 5.54, 30.74),
    }[key]
    gun = (
        (v[:, :, 0].min(1) > p - (3.45 if key == "D055" else 2.62))
        & (v[:, :, 0].max(1) < tip + 0.4)
        & (abs(v[:, :, 1] - cy).max(1) < 2.32)
        & (z > base)
    )
    barrel = (
        gun & (v[:, :, 0].max(1) > trunnion) & (abs(v[:, :, 1] - cy).max(1) < 0.64) & (abs(z - cz) < 0.79)
    )
    assert barrel.sum() and (gun & ~barrel).sum()
    if key == "D052C":
        v[barrel, :, 2] -= (v[barrel, :, 0] - trunnion) * 0.13
    points = [
        (p, cy, base),
        (0.257 * length, -0.09 * beam, deck),
        (0.257 * length, 0.09 * beam, deck),
        (0.183 * length, 0, deck),
        (-0.085 * length, 0.25 * beam, deck + 3.8),
        (-0.085 * length, -0.25 * beam, deck + 3.8),
        (-0.17 * length, 0.28 * beam, deck + 4.0),
        (-0.17 * length, -0.28 * beam, deck + 4.0),
    ]
    for j, point in enumerate(points, 1):
        a, b = pivot(point, (trunnion, cy, cz) if j == 1 else None, i=j)
        if j == 1:
            parts[gun] = a
            parts[barrel] = b
        for ix in range(1, 5):
            offset = (0.43 * (ix - 2.5), 0.57 * (-1) ** ix, 1.45 * size)
            if j == 1:
                offset = (tip - p, 0, cz - base)
            node(f"Fx_Tourelle{j}_Tir_{ix:02}", np.array(point) + offset, b)
            if j in (2, 3):
                node(f"AA_{j - 1}_{ix}", np.array(point) + offset, a)
    for j in range(1, 5):
        node("Fx_Stress_0" + str(j), (length * (0.28 - 0.113 * j), 0, deck + 3.0))
    node("Fx_Fumee_Cheminee", (-0.04 * length, 0, deck + 8.0))
    node("Fx_Sillage", (-length * 0.483, 0, 0.04))
    if key in ("F054A", "F054B", "C056A"):
        # Restore engraved side and bridge details lost at the 1:2000 print scale.
        for side in (-1, 1):
            for xx in np.linspace(-0.25, 0.24, 20):
                sel = (abs(x - xx * length) < length * 0.025) & (y * side > beam * 0.29)
                if sel.any():
                    height = np.percentile(z[sel], 57)
                    q = sel & (abs(z - height) < 1.0)
                    if q.any():
                        yy = np.max(y[q] * side)
                        if yy > beam * 0.4:
                            tube(
                                (xx * length, side * (yy - 0.6), height),
                                (xx * length, side * (yy + 0.023), height),
                                0.17,
                                color=-4,
                            )
        if key == "F054A":
            for sign in (-1, 1):
                for j in range(4):
                    cube(((-0.065 + 0.016 * j) * length, sign * 3.1, 9.8), (0.84, 4.87, 0.83), color=-5)
    if key == "D052DL":
        # Longer helo spot and new radar face on the aft mast.
        cube((-length * 0.085, 0, 25.5), (0.49, 7.5, 1.84), color=-5)
        tube((-length * 0.085, 0, 16), (-length * 0.085, 0, 25), 0.36)


def helicopter(key, v, g, parts, s, node, pivot, tube, cube, extra):
    # Start from the detailed tandem cockpit. Separate both rotor axes and the chin station.
    heavy = key == "Z21H"
    if heavy:
        v[:, :, 1] *= 1.105
        v[:, :, 2] *= 1.063
    q1 = (0.0, 0.0, 1.59 * s * (1.063 if heavy else 1))
    q2 = (-8.62, 0.495, 0.87) if heavy else (-6.377 * s, 0.13 * s, -0.294 * s)
    node("Bloc_Moteur_1", q1)
    node("Bloc_Moteur_2", q2)
    for j, mask in enumerate([g == 94, g == 95], 1):
        parts[mask] = node("Helice_LS_" + str(j), q1 if j == 1 else q2, "Bloc_Moteur_" + str(j))
    if heavy:
        import trimesh
        from scipy.spatial.transform import Rotation

        def shell(a, b, bone="Chassis", col=-1):
            extra(trimesh.convex.convex_hull(np.asarray(a + b)).triangles, bone, col)

        def ring(x, z, w, h):
            return [[x, i * w, z + j * h] for i in [-1, 1] for j in [-1, 1]]

        # Tapered boom, fin and stabilizers, replacing the enclosed tail fan.
        shell(ring(-4.46, -0.19, 0.344, 0.604), ring(-8.49, 0.036, 0.164, 0.212))
        shell(ring(-8.14, 0.016, 0.185, 0.235), ring(-9.16, 2.19, 0.094, 0.088))
        for side in (-1, 1):
            shell(
                [[x, side * 0.11, z] for x in (-8.33, -7.46) for z in (-0.05, 0.065)],
                [[x, side * 1.98, z] for x in (-8.67, -8.15) for z in (0.128, 0.19)],
            )
        tube((-8.61, 0, 0.87), q2, 0.124)
        tube((-5.27, 0, -0.23), (-6.41, 0, -1.44), 0.108, color=-5)
        tube((-6.84, 0, -0.15), (-6.41, 0, -1.44), 0.079, color=-5)
        tube((-5.03, 0, -0.4), (-5.88, 0, -1.1), 0.174)
        cube((-4.49, 0, -0.31), (0.55, 1.08, 1.19))
        tube((0, 0, 1.21), q1, 0.157)
        for root, idx, count, length in [(q1, 1, 5, 7.77), (q2, 2, 4, 1.47)]:
            bone = "Helice_LS_" + str(idx)

            def turn(points):
                return (np.array(points) @ R) * length + root

            for j in range(count):
                R = Rotation.from_euler("z" if idx == 1 else "y", 360 * j / count, degrees=True).as_matrix()

                def plate(x):
                    return turn(
                        [
                            [x, y - (max(0, x - 0.9) * 0.33), z + y * 0.128]
                            for y in (-0.027, 0.027)
                            for z in (-0.004, 0.004)
                        ]
                        if idx == 1
                        else [[x, y + z * 0.16, z] for y in (-0.013, 0.013) for z in (-0.066, 0.066)]
                    ).tolist()

                for lo, hi, col in [(0.071, 0.215, -5), (0.215, 0.92, -3), (0.92, 0.976, -3), (0.976, 1, -6)]:
                    shell(plate(lo), plate(hi), bone, col)
                tube(root, turn([[0.139, 0, 0]])[0], length * 0.014, bone, -5)
            hub = trimesh.creation.icosphere(subdivisions=2)
            extra(hub.triangles * (0.32 if idx == 1 else 0.158) + root, bone, -5)
        # Faceted intakes and independent exhaust lips.
        for side in (-1, 1):
            yy = side * 0.957
            tube((1.54, yy, 0.89), (1.605, yy, 0.89), 0.362, color=-3)
            for z in np.linspace(0.68, 1.10, 5):
                cube((1.615, yy, z), (0.029, 0.53, 0.028), color=-5)
            tube((-2.22, side * 1.127, 1.247), (-2.31, side * 1.151, 1.284), 0.266, color=-3)
            cube((0.5, side * 3.04, -0.36), (0.95, 0.18, 0.36))
            for j in range(6):
                cube((-1.19 + j * 0.159, side * 1.35, 0.87), (0.077, 0.045, 0.307), color=-3)
    a, b = pivot((3.82 * s, 0, -0.96 * s))
    tube((3.86 * s, 0, -1.02 * s), (5.01 * s, 0, -1.02 * s), 0.052 * s, b, -3)
    cube((3.82 * s, 0, -0.959 * s), (0.46 * s, 0.32 * s, 0.23 * s), a)
    for side in (-1, 1):
        if heavy:
            for shift in (0,):
                p = (-1.4, side * 0.957, 0.89 + shift)
                tube((1.56, p[1], p[2]), p, 0.413)
            tube((-1.37, side * 0.957, 0.97), (-2.27, side * 1.13, 1.26), 0.32, color=-3)
            cube((0.23, side * 2.43, -0.26), (1.32, 1.62, 0.147))
        j = 1 if side == 1 else 2
        node("Fx_Chaleur_" + str(j), (-1.76 * s, side * 0.84 * s, 0.75 * s))
        node("Fx_Stress_0" + str(j), (0.36 * s, side * 0.68 * s, 0.55 * s))
    node("Fx_Tourelle1_Tir_01", (5.01 * s, 0, -1.02 * s), b)
    node("Cockpit", (2.63 * s, 0, 0.16))
    node("Fx_Leurre", (-3.15 * s, 0, 0.25))
    for rack in (1, 2):
        for j in range(8):
            y = (1.69 if j < 4 or rack == 2 else 1.12) + (0.127 if j % 4 < 2 else -0.127)
            y *= s * (1.105 if heavy else 1.0)
            node(f"AA_{rack}_{j + 1}", (0, (-1) ** j * y, -s * (0.58 + 0.218 * (j // 2 % 2))))


def wheels(key, v, parts, node, mask):
    # Fit separately on both sides from the road contacts, including split rear dual wheels.
    x, y, z = v.mean(1).T
    radius = {
        "S400C": 0.678,
        "S300C": 0.678,
        "HQ12": 0.64,
        "HQ9": 0.702,
        "HQ9B": 0.702,
        "CJ1K": 0.77,
        "CJ100": 0.74,
        "HQ17A": 0.704,
        "C625": 0.612,
        "AFT09": 0.616,
    }.get(key, 0.606)
    cloud = v.reshape(-1, 3)
    for side, sign in (("G", 1), ("D", -1)):
        low = cloud[(cloud[:, 2] < 0.105) & (cloud[:, 1] * sign > 0.61)]
        order = low[low[:, 0].argsort()[::-1]]
        sets = np.split(order, np.flatnonzero(np.diff(order[:, 0]) < -0.61) + 1)
        for i, q in enumerate(sets, 1):
            if len(q) < 4:
                continue
            lo, hi = q.min(0), q.max(0)
            cx, cy, _ = (lo + hi) / 2
            p = (cx, cy, radius)
            name = side + str(i)
            top = node("Roue_Elev_" + name, p)
            wheel = node("Roue_" + name, p, top)
            radial = (v[:, :, 0] - cx) ** 2 + (v[:, :, 2] - radius) ** 2
            select = (
                (radial.max(1) < (radius + 0.084) ** 2)
                & (abs(y - cy) < (hi[1] - lo[1]) * 0.5 + 0.064)
                & (parts == "Chassis")
            )
            if mask is not None:
                select = mask & (abs(x - cx) < radius + 0.141) & (y * sign > 0)
                verts = v[select]
                p = (verts.min((0, 1)) + verts.max((0, 1))) / 2
                node("Roue_Elev_" + name, p)
                node("Roue_" + name, p, top)
            if select.sum() < 8:
                raise ValueError((key, name, p, len(q)))
            parts[select] = wheel
