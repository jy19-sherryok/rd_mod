"""P1 print assembly and cross-platform mobile support bodies."""

from batch47_armor import *
from batch48_detail import eq_cab, launcher_kit, spg_kit, truck_fittings

keys = "PCL181 PCL171 PHL03 PHL16 PHL11 PHZ89 PLZ07 PLZ89 EQ2102 SX2190 MV3 CHV DF17 HQ11 HQ16A HQ16B HQ16FE HQ6A HQ7B".split()


def cab(r, x, width=2.5, h=3.0, l=2.2):
    w = width / 2
    r.hull([(x - l, w, 0.87, h), (x - 0.39, w, 0.87, h), (x, w - 0.12, 0.95, h - 0.67)])
    r.box((x - l * 0.51, 0, h + 0.025), (l - 0.32, width - 0.04, 0.078))
    for s in [-1, 1]:
        if r.k in ("PHL11","PHL16","HQ6A"):
            r.box((x-.173,s*w*.464,h-.355),(.052,w*.882,.691),C,-3,-30)
            r.tube((x+.01,s*w*.23,h-.613),(x-.124,s*w*.658,h-.408),.015,C,-3,7)
            r.tube((x-.086,s*w*.425,h-.469),(x-.154,s*w*.838,h-.351),.018,C,-3,7)
            r.box((x-l*.46,s*w,h-1.359),(.45*l,.047,.659))
            r.box((x-l*.353,s*(w+.037),h-.62),(.043,.04,.784))
            for z in (h-1.078,h-1.407):
                r.box((x-.243*l,s*(w+.038),z),(.086,.049,.053),C,-5)
            for j in range(3):
                r.box((x-l*.823,s*w,h-1.238+j*.097),(.366,.052,.046),C,-5)
            r.box((x+.133,s*w*.782,1.219),(.028,.305,.118),C,-6)
            r.box((x+.099,s*w*.777,1.408),(.067,.22,.084),C,-8)
        r.box((x - 0.162, s * w * 0.464, h - 0.356), (0.057, w * 0.843, 0.624), C, -4, -30)
        r.box((x - l * 0.46, s * (w + 0.013), h - 0.62), (l * 0.43, 0.044, 0.76), C, -4)
        r.box((x - l * 0.62, s * (w + 0.033), h - 1.18), (0.24, 0.052, 0.06), C, -3)
        r.tube((x - 0.41, s * w, h - 0.37), (x - 0.24, s * (w + 0.27), h - 0.43), 0.031, C, -3)
        r.box((x - 0.26, s * (w + 0.25), h - 0.61), (0.092, 0.14, 0.4), C, -5)
        r.box((x + 0.04, s * w * 0.782, 1.211), (0.15, 0.38, 0.21), C, -6)
    for i in range(6):
        r.box((x + 0.023, 0, 1.24 + 0.101 * i), (0.061, width * 0.49, 0.057), C, -3)
    r.box((x + 0.076, 0, 0.964), (0.21, width, 0.24), C, -5)


def truck(r, length, axles, w=2.52, rad=0.59):
    truck_fittings(r, axles, w, rad, length)
    r.box((0, 0, 0.872), (length, w * 0.74, 0.53), C, -5)
    r.box((0, 0, 1.235), (length, w, 0.173))
    for i, x in enumerate(axles):
        r.tube((x, -w * 0.421, rad), (x, w * 0.421, rad), 0.14, C, -5)
        for sign, side in [(1, "G"), (-1, "D")]:
            y = (w / 2 - 0.23) * sign
            label = side + str(i + 1)
            p = (x, y, rad)
            n = r.node("Roue_" + label, p, r.node("Roue_Elev_" + label, p))
            r.tube((x, y - 0.24, rad), (x, y + 0.24, rad), rad, n, -3, 28)
            r.tube((x, y + 0.238 * sign, rad), (x, y + 0.251 * sign, rad), rad * 0.641, n, -5, 24)
            r.tube((x, y + 0.249 * sign, rad), (x, y + 0.29 * sign, rad), rad * 0.37, n, -1, 24)
            for a in np.arange(0, 6.28, np.pi / 4):
                p = np.array((x + rad * 0.51 * np.cos(a), y + 0.251 * sign, rad + rad * 0.51 * np.sin(a)))
                r.tube(p, p + [0, 0.021 * sign, 0], 0.039, n, -3, 8)


def segment(r, i, p, dirs, extent, bone=C, angle=0, color=-1):
    a = raw("PCL181")
    v = axes(a["v"][a["g"] == i], *dirs)
    if angle:
        v = v @ rot("y", angle)
    v = (v - center(v)) * np.asarray(extent) / size(v) + p
    r.part(v, bone, color)


def pcl(r, big):
    r.sources.append(("PCL181", "plate segments", "per part"))
    if big:
        segment(r, 41, (0.51, 0, 0.91), (3, 1, 2), (5.86, 2.54, 1.52))
        segment(r, 2, (3.23, 0, 2.1), (3, 1, 2), (2.49, 2.79, 1.92))
        segment(r, 27, (4.49, 0, 1.421), (-2, 1, 3), (0.19, 2.791, 1.56))
        segment(r, 3, (-2.58, 0, 1.33), (-3, -1, 2), (4.06, 2.753, 1.19))
        for j, x in enumerate([3.01, -1.27, -2.85]):
            for s, side in [(1, "G"), (-1, "D")]:
                p = (x, s * 1.09, 0.63)
                label = side + str(j + 1)
                n = r.node("Roue_" + label, p, r.node("Roue_Elev_" + label, p))
                segment(r, 35, p, (1, 3, -2), (1.26, 0.535, 1.26), n, color=-3)
                r.tube((x, s * 1.24, 0.63), (x, s * 1.392, 0.63), 0.297, n)
        for s in [-1, 1]:
            for i in [15, 16]:
                segment(r, i, (0.86, 1.046 * s, 1.741 + (i - 15) * 0.571), (3, 1, 2), (1.79, 0.56, 0.578))
            segment(r, 44, (-4.17, s * 0.876, 0.993), (-2, 1, 3), (0.69, 0.823, 1.38))
            r.box((4.398, s * 0.616, 2.5), (0.21, 1.13, 0.722), C, -4, -14)
            r.box((3.553,s*1.365,2.516),(1.043,.093,.526),C,-4)
            r.box((3.673,s*1.414,2.51),(.053,.042,.565))
            r.box((3.117,s*1.398,2.104),(.208,.063,.048),C,-3)
            r.tube((4.284,s*1.239,2.688),(4.417,s*1.547,2.564),.027,C,-3)
            r.box((4.426,s*1.544,2.409),(.087,.201,.391),C,-5)
            r.box((4.587,s*1.032,1.263),(.103,.406,.214),C,-6)
        for j in range(6):
            r.box((4.587,0,1.346+j*.109),(.064,1.336,.06),C,-3)
        r.box((-0.74, 0, 0.838), (7.75, 1.73, 0.455), C, -5)
        r.box((3.714, 0, 1.038), (1.697, 2.06, 0.697))
        r.box((4.284, 0, 1.462), (0.54, 2.616, 0.984))
        r.box((2.2, 0, 1.32), (0.891, 2.63, 0.491))
        x, h = -2.82, 2.974
        r.pivot((x, 0, 1.86), (x, 0, h), (4.917, 0, h + 0.475))
        segment(r, 30, (x, 0, 2.423), (-2, 1, 3), (1.469, 1.29, 1.27), T)
        segment(r, 29, (0.504, 0, h + 0.127), (2, -1, 3), (8.826, 1.084, 0.947), B, 48)
        r.tube((x, 0, 1.643), (x, 0, 1.931), 0.621, T)
    else:
        # Short six wheel version. Retain the protected cabin and the gun cradles.
        truck(r, 7.06, [2.36, -0.815, -2.32], 2.336, 0.555)
        data = r.add("MS", (-2, 1, 3), length=5.12, offset=(0.96, 0, 0.11))
        v, t, g, m = data
        x, y, z = v.mean(1).T
        m[g == 4] = -4
        m[g == 2] = -3
        r.commit(data, keep=(x > 0.01) & (z > 1.017) & (z < 2.096))
        r.box((1.572, 0, 2.002), (2.023, 1.841, 0.135))
        r.box((0.074, 0, 1.681), (0.127, 2.015, 0.816))
        r.pivot((-2.18, 0, 1.49), (-2.18, 0, 2.251), (2.579, 0, 2.251))
        r.tube((-2.18, 0, 1.3), (-2.18, 0, 2.098), 0.524, T)
        segment(r, 29, (-0.28, 0, 2.25), (2, -1, 3), (5.94, 0.865, 0.787), B, 48)
        for s in [-1, 1]:
            r.box((-0.667, s * 0.871, 1.55), (1.22, 0.53, 0.56))
            segment(r, 44, (-3.309, s * 0.816, 0.86), (-2, 1, 3), (0.62, 0.712, 1.31))


def bed(r, x, l):
    r.box((x, 0, 1.727), (l, 2.37, 0.858))
    for s in [-1, 1]:
        for u in np.linspace(-l / 2 + 0.072, l / 2 - 0.072, 9):
            r.box((x + u, 1.207 * s, 1.776), (0.068, 0.073, 0.885), C, -5)
    for i in [-1, 0, 1]:
        for side in [-1, 1]:
            r.box((x + l * 0.33 * i, side * 0.57, 2.51), (l * 0.306, 1.02, 0.692))
            for j in [-0.09, 0.09]:
                r.box((x + l * (0.33 * i + j), side * 0.57, 2.51), (0.049, 1.034, 0.72), C, -5)


def grid(r, x, z, n, m, length, span, boxed=False):
    r.pivot((x, 0, z - 0.62), (x, 0, z), (x + length * 0.5, 0, z))
    r.tube((x, 0, z - 0.98), (x, 0, z - 0.601), 0.681, T)
    r.box((x, 0, z - 0.46), (1.41, 2.39, 0.41), T)
    for i in range(n):
        y = (i - (n - 1) * 0.5) * span
        for j in range(m):
            h = z + (j - (m - 1) * 0.5) * span
            for a, b, rad, col in [
                (-0.5, 0.5, 0.448, -1),
                (-0.507, -0.466, 0.475, -5),
                (0.47, 0.509, 0.47, -5),
                (0.505, 0.512, 0.38, -3),
            ]:
                r.tube((x + a * length, y, h), (x + b * length, y, h), rad * span, B, col, 12)
    for s in [-1, 1]:
        if boxed:
            y = s * n * span / 4
            r.box((x, y, z), (length * 0.998, n * span * 0.492, m * span + 0.035), B)
            for i in np.linspace(-0.43, 0.43, 6):
                r.box((x + length * i, y, z), (0.09, n * span * 0.5, m * span + 0.08), B, -5)
        else:
            r.box((x + length * 0.33 * s, 0, z), (0.085, n * span + 0.042, m * span + 0.08), B, -5)


def build(k):
    r = Rig(k)
    if k in ("PCL171", "PCL181"):
        pcl(r, k == "PCL181")
    elif k in ("PHL03", "PHL16"):
        d = r.add("PHL03", base=False, scale=1 if k == "PHL03" else 1.056)
        v, t, g, m = d
        parts = groups(g)
        rack = ((g >= 150) & (g < 174)) | np.isin(g, [177, 178, 179, 180])
        parts[rack] = B
        parts[g == 149] = T
        m[np.isin(g, range(2, 10))] = -3
        m[(g == 0) & (v[:, :, 2].mean(1) > 2.264) & (v[:, :, 2].mean(1) < 2.97)] = -4
        r.rolling = True
        if k == "PHL03":
            r.pivot((-3.72, 0, 1.7), (-3.72, 0, 2.49), (1.49, 0, 2.65))
            r.commit(d, parts)
        else:
            r.commit(d, keep=~rack & (g != 149) & (g != 0) & (g != 176))
            cab(r, 6.214, 3.13, 3.49, 2.938)
            grid(r, -2.521, 2.61, 4, 2, 7.82, 0.677, True)
            for s in [-1, 1]:
                r.box((2.523, s * 0.83, 2.515), (1.26, 1.4, 1.923))
    elif k in ("PHL11", "PHZ89", "PLZ07", "PLZ89"):
        if k == "PHL11":
            truck(r, 7.68, [2.52, -1.195, -2.706])
            cab(r, 3.82)
            r.box((1.08, 0, 1.86), (0.991, 2.46, 1.12))
            grid(r, -1.72, 2.34, 10, 4, 3.57, 0.219)
        else:
            d = r.add(
                "PLZ07", (-2, 1, 3), scale=69.9, base=False, pick=lambda g, *_: np.isin(g, [2, 4, 5, 8])
            )
            r.commit(d)
            if k == "PHZ89":
                r.box((1.3, 0, 2.131), (3.11, 2.77, 0.95))
                for i in range(7):
                    r.box((0.118 + i * 0.418, 0, 2.62), (0.067, 2.827, 0.096), C, -5)
                grid(r, -1.614, 2.511, 10, 4, 3.51, 0.226)
            elif k == "PLZ07":
                spg_kit(r)
                d = r.add(k, (-2, 1, 3), scale=69.9, base=False, pick=lambda g, *_: np.isin(g, [3, 7]))
                v, t, g, m = d
                v[g == 7] += [-1.02, 0, 1.582]
                v[g == 3] += [-0.47, 0, 2.31]
                r.commit(d, np.where(g == 3, B, T))
                r.pivot((-1.143, 0, 1.58), (0.01, 0, 2.31), (3.74, 0, 2.31))
            else:
                d = r.add(
                    k,
                    (-2, 1, 3),
                    scale=66,
                    base=False,
                    pick=lambda g, *_: np.isin(g, [7, 8, 33, 38, 39, 40, 41]),
                )
                v, t, g, m = d
                v += [-0.847, 0, 0.395]
                r.pivot((-0.96, 0, 1.598), (-0.04, 0, 2.358), (2.97, 0, 2.358))
                r.hull(
                    [(-2.831, 1.319, 1.63, 2.749), (-2.45, 1.301, 1.59, 2.84), (0.215, 1.04, 1.66, 2.62)], T
                )
                r.commit(d, np.where(g == 33, B, T))
    elif k in ("EQ2102", "MV3", "SX2190"):
        if k == "SX2190":
            d = r.add(k, (-2, 1, 3), length=7.76)
            r.commit(d)
            r.rolling = True
        else:
            mv = k == "MV3"
            truck(r, 8.42 if mv else 7.91, [2.79, -1.378, -2.81])
            if mv:
                cab(r, 4.253, 2.5, 3.26, 2.36)
            else:
                eq_cab(r)
            if mv:
                r.box((-1.115, 0, 1.723), (5.697, 2.372, 0.779))
                r.hull(
                    [
                        (-3.984, 1.212, 2.036, 3.153),
                        (-3.799, 1.021, 2.18, 3.472),
                        (1.59, 1.021, 2.18, 3.472),
                        (1.743, 1.208, 2.036, 3.153),
                    ]
                )
                for xx in np.arange(-3.8, 1.71, 0.719):
                    r.box((xx, 0, 3.0), (0.041, 2.361, 0.914), C, -5)
            else:
                bed(r, -1.076, 5.266)
                d = r.add(
                    k, (-2, 1, 3), base=False, scale=1.215, offset=(0.25, 0, 0.048), pick=lambda g, *_: g == 1
                )
                from batch46_panels import orient_pieces

                orient_pieces(d[0], d[1], np.ones(len(d[0]), bool))
                r.commit(d)
    elif k == "CHV":
        d = r.add(k, (-2, 1, 3), length=9.38)
        v, t, g, m = d
        x, y, z = v.mean(1).T
        parts = groups(g)
        arm = (x < -0.87) & (z > 1.5) & (x < 0.48 * z - 3.15)
        parts[arm] = B
        p = np.array([-4.13, 0, 1.72])
        v[arm] = (v[arm] - p) @ rot("y", 65) + p + [0, 0, 0.51]
        p[2] += 0.51
        r.pivot(p, p, (-0.99, 0, 1.75))
        r.commit(d, parts)
        r.rolling = True
    elif k in ("DF17", "DF17R"):
        d = r.add("DF17", (-2, 1, 3), length=16.17)
        v, t, g, m = d
        x, y, z = v.mean(1).T
        parts = groups(g)
        # This scan has a single watertight shell for the payload and truck.
        # Close the cut in both directions so the empty trough has a floor.
        arm = (abs(y) < 1.11) & (z > 2.941) & (x < 7.125)
        if k == "DF17R":
            v -= [-0.188, 0, 3.441]
            r.commit(d, keep=arm)
            r.tube((-6.831, 0, -0.26), (0.341, 0, 0.093), 0.555, r.node("Sleeve"), -1, 32)
            r.fx = 0
        else:
            r.pivot((-6.878, 0, 2.64), (-6.878, 0, 2.722), (6.681, 0, 3.617))
            r.commit(d, parts, ~arm)
            r.box((-0.233, 0, 2.818), (14.172, 2.23, 0.302))
            r.box((-0.154, 0, 3.011), (13.61, 1.372, 0.128), B, -5)
            for s in [-1, 1]:
                r.box((-0.127, s * 0.996, 3.084), (13.43, 0.147, 0.28), B)
            r.node("AA_1_1", (-0.188, 0, 3.441), B)
            r.rolling = True
    else:
        air_defense(r, k)
    return r


def air_defense(r, k):
    if k == "HQ11":
        d = r.add(k, base=False)
        v, t, g, m = d
        parts = groups(g)
        # Re-seat the erected launch cells on the hinge of the driving configuration.
        arm = np.isin(m, [7, 8, 10])
        hinge = np.array([-5.14, 0, 1.62])
        deployed = v[arm] + [0, 0, .35]
        v[arm] = (deployed - hinge) @ rot("y", 90) + hinge
        assert np.allclose((v[arm] - hinge) @ rot("y", -90) + hinge, deployed, atol=1e-5)
        parts[arm] = B
        parts[(m == 9) & (v[:, :, 2].mean(1) > 5.17)] = R
        r.node(R, (2.21, 0, 5.17))
        r.pivot(hinge, tip=(-2.05, 0, 3.44))
        r.commit(d, parts)
        r.rolling = True
    elif k == "HQ7B":
        d = r.add("H7", (-2, 1, 3), length=6.22)
        v, t, g, m = d
        x, y, z = v.mean(1).T
        parts = groups(g)
        parts[z > 1.972] = T
        parts[z > 2.358] = B
        r.pivot((-0.622, 0, 1.929), (-0.622, 0, 2.45), (0.99, 0, 2.51))
        r.commit(d, parts)
        r.rolling = True
    else:
        r.rolling = True
        if k == "HQ6A":
            d = r.add("HQ6A", (-2, 1, 3), length=8.215, pick=lambda g, *_: g == 0)
            x, y, z = d[0].mean(1).T
            # Keep the upper cab. The donor's wheel wells and deck contain
            # open low-poly shells. Rebuild the frame, axle groups and saddle.
            r.rolling = False
            truck(r, 8.21, [2.54, -1.14, -2.42], 2.44, 0.556)
            r.commit(d, keep=(x > 1.721) & (z > 1.232))
            r.box((2.985, 0, 1.451), (2.233, 2.292, 0.41))
            r.tube((-1.523, 0, 1.29), (-1.523, 0, 1.664), 0.774, C, -5, 32)
            r.box((1.147, 0, 1.611), (0.853, 2.173, 0.647))
            for s in (-1, 1):
                r.box((4.103, 0.539 * s, 2.318), (0.068, 1.011, 0.501), C, -4)
                r.box((3.218, 1.211 * s, 2.246), (1.126, 0.091, 0.592), C, -4)
                r.box((4.143, 0.869 * s, 1.441), (0.103, 0.322, 0.19), C, -6)
                r.tube((3.91, 1.196 * s, 2.424), (3.962, 1.394 * s, 2.371), 0.037, C, -5)
                r.box((3.96, 1.397 * s, 2.299), (0.115, 0.135, 0.317), C, -5)
            for j in range(5):
                r.box((4.134, 0, 1.61 + j * 0.087), (0.073, 1.202, 0.041), C, -3)
            r.pivot((-1.523, 0, 1.664), (-1.588, 0, 2.41), (0.78, 0, 2.41))
            r.box((-1.55, 0, 1.803), (1.92, 1.78, 0.59), T)
            for y in [-0.568, 0.568]:
                r.box((-1.64, y, 2.436), (4.393, 1.02, 0.934), B)
                r.box((0.568, y, 2.436), (0.08, 0.969, 0.856), B, -5)
                for x in [-3.42, -1.68, 0.142]:
                    r.box((x, y, 2.436), (0.106, 1.063, 0.975), B, -5)
            for j in range(2):
                r.node(f"AA_1_{j + 1}", (-1.68, (-1) ** j * 0.561, 2.434), B)
        else:
            d = r.add("HQ16A", (-2, 1, 3), length=10.77, pick=lambda g, *_: g == 0)
            v, t, g, m = d
            x, y, z = v.mean(1).T
            r.rolling = False
            truck(r, 10.75, [3.042, -1.794, -3.928], 3.012, 0.656)
            r.commit(d, keep=(x > 2.847) & (z > 1.371))
            r.box((4.141, 0, 1.644), (2.513, 2.952, 0.677))
            r.box((-0.941, 0, 1.566), (8.613, 2.868, 0.516))
            hinge = (-4.50, 0, 1.13)
            r.tube((-4.50, -1.437, 1.13), (-4.50, 1.437, 1.13), 0.142, C, -5)
            r.box((2.242, 0, 1.872), (0.647, 2.439, 1.342))
            for side in (-1, 1):
                r.box((-4.96, 1.307 * side, 2.27), (0.528, 0.157, 1.19))
                r.box((0.747, 1.268 * side, 1.883), (0.279, 0.185, 0.146), C, -5)
                r.box((4.615, 1.497 * side, 2.685), (1.397, 0.129, 0.603), C, -4)
                r.box((5.427, 1.104 * side, 1.621), (0.085, 0.457, 0.217), C, -6)
                r.tube((5.179, side * 1.502, 2.84), (5.124, side * 1.754, 2.816), 0.048, C, -3)
                r.box((5.122, side * 1.765, 2.682), (0.118, 0.159, 0.397), C, -5)
                for x0 in np.arange(-4.2, 1.85, 0.945):
                    r.box((x0, side * 1.443, 1.584), (0.189, 0.069, 0.324), C, -5)
            for i in range(6):
                r.box((5.429, 0, 1.604 + 0.106 * i), (0.095, 1.452, 0.059), C, -3)
            launcher_kit(r)
            z = 2.837
            r.pivot(hinge, tip=(1.46, 0, z))
            for sign in (-1, 1):
                y = 1.29 * sign
                r.tube((-4.50, y, 1.13), (-4.43, y, 1.99), .106, B)
                r.tube((-4.50, y, 1.13), (-3.61, y, 1.97), .072, B, -5)
                for x0 in (-4.59, -3.35, -1.68, .32, 1.18):
                    r.box((x0, sign * 1.243, z), (.106, .087, 1.624), B)
                    if sign == 1:
                        r.box((x0, 0, z + .787), (.11, 2.53, .073), B)
                    for h in (z - .61, z + .56):
                        r.tube((x0, sign*1.267,h), (x0,sign*1.313,h),.043,B,-5,8)
            for i in range(3):
                for j in [-1, 1]:
                    y = (i - 1) * 0.797
                    h = z + j * 0.393
                    r.tube((-4.934, y, h), (1.449, y, h), 0.381, B)
                    for xx in [-4.966, -4.138, -2.169, 0.839, 1.405]:
                        r.tube((xx, y, h), (xx + 0.081, y, h), 0.399, B, -5)
                    if k == "HQ16FE":
                        r.tube((1.481, y, h), (1.581, y, h), 0.366, B, -5)
            r.box((-1.875, 0, z - 0.876), (6.38, 2.672, 0.168), B)
            for y in (-1.35, 1.35):
                for z0 in (z - .456, z + .057):
                    r.box((-1.79, y, z0), (6.147, .098, .107), B)
                for j in range(8):
                    r.box((-4.446 + j*.759, y, z-.195), (.91,.071,.069), B, -5,
                          -34.1 if j%2 else 34.1)
                if k != "HQ16A":
                    r.box((1.876, y * 0.736, 2.36), (0.526, 0.581, 1.58))
            r.box((5.022, 0, 2.755), (0.76, 2.51, 0.989))
            for s in [-1, 1]:
                r.box((5.423, s * 0.639, 2.862), (0.091, 1.11, 0.604), C, -4)


if __name__ == "__main__":
    run(keys, build)
