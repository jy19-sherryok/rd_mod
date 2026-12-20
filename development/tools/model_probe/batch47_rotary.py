"""Separate porting bones and two independent store banks. No rotor blur geometry."""

from batch47_rig import *

keys = "Z10H Z10AH Z8G MI171 Z20F Z18F".split()


def blades(r, idx, p, L, n):
    p = np.array(p)
    root = r.node(f"Bloc_Moteur_{idx}", p)
    bone = r.node(f"Helice_LS_{idx}", p, root)
    r.part(trimesh.creation.icosphere(subdivisions=2).triangles * L * 0.042 + p, bone, -5)
    for i in range(n):
        m = rot("z" if idx == 1 else "y", i * 360 / n)
        r.tube(p, p + np.array([0.139 * L, 0, 0]) @ m, L * 0.012, bone, -5)
        for a, b, col in [(0.117, 0.884, -3), (0.884, 0.974, -5), (0.974, 1, -8)]:
            pts = []
            for x in (a, b):
                for y in [-0.029, 0.029]:
                    for z in [-0.004, 0.004]:
                        q = y - max(0, x - 0.884) * 0.334
                        pts.append([x, q, z + 0.12 * y] if idx == 1 else [x, z + 0.12 * y, q])
            r.part(trimesh.convex.convex_hull(np.array(pts)).triangles @ m * L + p, bone, col)
    return bone


def build(k):
    r = Rig(k, "heli")
    if k in ("Z10H", "Z10AH"):
        ids = [0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 13] if k == "Z10H" else [0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 12]
        d = r.add(k, pick=lambda g, m, *_: np.isin(m, ids), base=False)
        v, t, g, m = d
        x, y, z = v.mean(1).T
        # High-poly source contains stacked rotor and simplified damage variants.
        parts = groups(g)
        drop = ((z > 1.795) & (x > -6.45)) | ((x < -7.1) & (y < -0.57) & (z > 0.495))
        drop |= (x < -7.5) & (abs(y) > 0.88) & (z > 1.02)
        chin = (x > 3.248) & (z < -0.799) & (abs(y) < 0.37)
        parts[chin] = np.where(x[chin] > 4.846, B, T)
        r.commit(d, parts, ~drop)
        p = (-0.286, 0, 2.327)
        q = (-8.587, -0.686, 1.742)
        r.tube((-0.286, 0, 1.239), p, 0.179, C, -5)
        r.tube((-8.587, 0.014, 1.742), q, 0.104, C, -5)
        blades(r, 1, p, 6.721, 5)
        blades(r, 2, q, 1.288, 4)
        r.pivot((4.446, 0, -0.936), (4.764, 0, -1.039))
        r.box((4.417, 0, -1.044), (0.451, 0.36, 0.237), T, -5)
        r.tube((4.548, 0, -1.05), (5.662, 0, -1.05), 0.051, B, -3)
        for s in [-1, 1]:
            for yy in (1.523, 2.244):
                r.box((-0.37, s * yy, -0.306), (1.387, 0.164, 0.357), C, -5)
            if k == "Z10AH":
                r.box((-0.971, s * 1.188, 0.962), (0.597, 0.483, 0.277), C, -5, -14)
                for i in range(4):
                    r.box((1.423 + i * 0.439, s * 0.653, -0.108), (0.428, 0.178, 0.559))
    elif k in ("Z8G", "Z20F"):
        large = k == "Z8G"
        src = "Z8BASE" if large else "Z20BASE"
        from rotary_scale import hub, GROUND, MI8

        # Rescan Z8BASE and Z20BASE from the calibrated supply .blend first.
        d = r.add(src, base=False, scale=100 / GROUND)
        v, t, g, m = d
        assert np.allclose(size(v)[0] * GROUND, 4678.53 if large else 4088.88, atol=0.6)
        if large:
            # Narrow cabin only. Keep both discs circular and the tail hub on its shaft.
            v[g == 0, :, 1] *= 0.895
        parts = groups(g)
        for idx in (1, 2):
            p = np.array(hub(large, idx)) * (100 / GROUND)
            root = r.node(f"Bloc_Moteur_{idx}", p)
            parts[g == idx] = r.node(f"Helice_LS_{idx}", p, root)
        r.commit(d, parts)
        if large:
            for s in [-1, 1]:
                r.tube((1.54, s * 1.02, -0.23), (1.54, s * 1.58, -0.23), 0.079, C, -5)
                r.tube((1.54, s * 1.58, -0.28), (1.54, s * 1.58, -0.048), 0.062, C, -5)
                bone = B if s == 1 else C
                r.box((1.54, s * 1.58, -0.065), (0.43, 0.132, 0.15), bone, -5)
                r.tube((1.72, s * 1.58, -0.065), (2.266, s * 1.58, -0.065), 0.034, bone, -3)
                r.box((0.148, s * 0.932, 1.54), (1.064, 0.45, 0.36))
            r.pivot((1.54, 1.58, -0.105), (1.54, 1.58, -0.065))
        else:
            sub = r.add("Z20F", (-2, 1, 3), scale=89 * MI8 / GROUND, base=False, pick=lambda g, *_: g == 22)
            v = sub[0]
            v -= center(v)
            v[:] = v @ rot("y", 90) + [-0.942, 0, -0.904]
            r.commit(sub)
            for s in [-1, 1]:
                r.box((0.06, s * 1.76, 0.19), (1.12, 1.88, 0.17))
                r.box((0.267, s * 2.33, -0.076), (1.51, 0.197, 0.45), C, -5)
            r.tube((3.8, 0, -0.53), (3.8, 0, -1.12), 0.422, C, -5)
            r.pivot((1.81, 1.75, -0.16))
    elif k == "MI171":
        d = r.add(
            k, (-2, 1, 3), base=False, scale=69.4, pick=lambda g, *_: np.isin(g, [0, 1, 2, 3, 6, 7, 8, 9, 10])
        )
        v, t, g, m = d
        m[g == 0] = -4
        m[g == 2] = -5
        r.commit(d)
        p = (0.133, 0, 3.128)
        q = (-10.336, -0.448, 2.825)
        r.tube((0.133, 0, 1.69), p, 0.213, C, -5)
        r.tube((-10.336, 0.075, 2.825), q, 0.131, C, -5)
        blades(r, 1, p, 10.638, 5)
        blades(r, 2, q, 1.952, 3)
        r.pivot((1.913, 1.736, -0.113))
        r.tube((1.81, 1.547, -0.192), (2.181, 2.554, -0.198), 0.054, B, -3)
        for s in [-1, 1]:
            for x in np.arange(-2.86, 3.54, 1.03):
                r.tube((x, s * 1.304, 0.191), (x, s * 1.397, 0.191), 0.197, C, -4)
    else:
        d = r.add(k, (-2, 1, 3), base=False, scale=78.2, pick=lambda g, *_: np.isin(g, [1, 4, 5, 10]))
        v, t, g, m = d
        m[g == 5] = -4
        r.commit(d)
        p = (-0.831, 0, 3.776)
        q = (-11.326, 0.584, 3.226)
        r.tube((-0.831, 0, 1.696), p, 0.231, C, -5)
        r.tube((-11.326, 0, 3.226), q, 0.164, C, -5)
        r.tube((-10.513, 0, 1.775), (-11.326, 0, 3.226), 0.338)
        blades(r, 1, p, 9.492, 6)
        blades(r, 2, q, 1.93, 5)
        for s in [-1, 1]:
            r.box((0.19, s * 2.749, -0.521), (1.42, 2.312, 0.168))
            r.box((0.192, s * 3.504, -0.828), (1.46, 0.168, 0.531), C, -5)
        r.pivot((0, 0, -1.089))
    attack = k in ("Z10H", "Z10AH")
    for j, s in [(1, 1), (2, -1)]:
        r.node(f"Fx_Chaleur_{j}", (-1.74, s * 0.844, 1.029))
        r.node(f"Fx_Stress_0{j}", (0.357, s * 0.692, 0.593))
    r.node("Fx_Tourelle1_Tir_01", (5.661, 0, -1.045) if attack else (2.29, 2.523, -0.427), B)
    r.node("Cockpit", (3.427, 0, 0.213))
    r.node("Fx_Leurre", (-3.131, 0, 0.264))
    for idx in [1, 2]:
        for i in range(8):
            y = (2.244 if i < 4 or idx == 2 else 1.523) + (0.119 if i % 4 < 2 else -0.119)
            p = (-0.36, (-1) ** i * y, -0.59 - (i // 2 % 2) * 0.224)
            if not attack:
                p = (0.19, (-1) ** i * (3.504 if k == "Z18F" else 2.612), -1.221 if k == "Z18F" else -0.94)
            r.node(f"AA_{idx}_{i + 1}", p)
    if k == "Z8G":
        r.node("Fx_Tourelle1_Tir_01", (2.266, 1.58, -0.065), B)
    if k == "Z20F":
        for idx in (1, 2):
            for i in range(8):
                r.node(f"AA_{idx}_{i + 1}", (0.19, (-1) ** i * 2.33, -0.485))
    return r


if __name__ == "__main__":
    run(keys, build)
