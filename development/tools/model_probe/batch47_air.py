"""Fixed wings with separate landing gear carriers. Only prop discs rotate."""

from batch47_rig import *

keys = "Y9EL Y9EW KQ200 KJ500 KJ3K SU35 GJ2 VTU BZK5 CH802 WZ7".split()


def wheel(r, x, y, h, rad, top, pair=False):
    r.tube((x, y, h), (x - 0.12 * rad, y, top), 0.21 * rad, "Gear", -5)
    r.tube((x, y, h + 0.14 * rad), (x - 1.85 * rad, y, top), 0.104 * rad, "Gear", -6)
    for s in [-1, 1] if pair else [0]:
        u = y + s * 0.379 * rad
        r.tube((x, u - 0.241 * rad, h), (x, u + 0.241 * rad, h), rad, "Gear", -3, 24)
        r.tube((x, u - 0.257 * rad, h), (x, u + 0.257 * rad, h), rad * 0.61, "Gear", -5, 20)


def gear(r, x, y, nose, floor, top, rad, pairs=1):
    wheel(r, nose, 0, floor + rad * 0.763, rad * 0.763, top, rad > 0.45)
    for s in [-1, 1]:
        for a in range(pairs):
            wheel(r, x - 2.19 * rad * a, s * y, floor + rad, rad, top, pairs > 1)


def prop(r, p, i, L, count, vertical=False):
    p = np.array(p)
    bone = r.node("Prop" + str(i), p)
    axis = 2 if vertical else 0
    normal = np.eye(3)[axis]
    r.tube(p - normal * L * 0.22, p + normal * L * 0.061, L * 0.119, bone, -5)
    r.tube(p + normal * L * 0.058, p + normal * L * 0.136, L * 0.087, bone)
    for j in range(count):
        matrix = rot("z" if vertical else "x", j * 360 / count)
        for lo, hi, col in [(0.074, 0.9, -3), (0.9, 1, -8)]:
            verts = []
            for x in (lo, hi):
                off = 0.072 * max(0, x - 0.63)
                for y in [-0.049, 0.049]:
                    for z in [-0.012, 0.012]:
                        a = [x, y - off, z + y * 0.44]
                        verts.append(a if vertical else [a[2], a[0], a[1]])
            r.part(trimesh.convex.convex_hull(np.array(verts)).triangles @ matrix * L + p, bone, col)


def loft(r, rows, bone=C, col=-1, n=18):
    rings = []
    for x, y, z, w, h in rows:
        a = np.arange(n) * np.pi * 2 / n
        rings.append(np.column_stack([x + 0 * a, y + w * np.cos(a), z + h * np.sin(a)]))
    for a, b in zip(rings, rings[1:]):
        q = []
        for v, w in [(a, b)]:
            for i in range(n):
                q.extend([[v[i - 1], v[i], w[i - 1]], [v[i], w[i], w[i - 1]]])
        r.part(q, bone, col)
    for cap, direction in [(rings[0], -1), (rings[-1], 1)]:
        a = cap[::direction]
        r.part([[a[0], a[i], a[i + 1]] for i in range(1, n - 1)], bone, col)


def wing(r, sections, col=-1):
    for s in [-1, 1]:
        for a, b in zip(sections, sections[1:]):
            data = []
            for x, y, z, c, h in [a, b]:
                data.extend(
                    [
                        [x + dx * c, s * y, z + dz * h]
                        for dx, dz in [(-0.5, 0), (0.12, 0.57), (0.5, 0), (0.1, -0.43)]
                    ]
                )
            r.part(trimesh.convex.convex_hull(np.array(data)).triangles, C, col)


def stores(r, k):
    if k == "SU35":
        groups = [[(-3.06, 5.57, -0.115)], [(-1.754, 3.944, -0.125), (-0.569, 2.92, -0.144)]]
    else:
        groups = [[(0.063, 2.134, -0.618), (0.019, 3.272, -0.617)]]
    for index, pts in enumerate(groups, 1):
        for j, (x, y, z) in enumerate(pts):
            for h, s in enumerate([1, -1]):
                r.node(f"AA_{index}_{2 * j + h + 1}", (x, s * y, z))
                r.box((x, s * y, z + 0.246), (0.842 if k == "GJ2" else 1.502, 0.109, 0.479), C, -5)


def nest_struts(v):
    # The inner and outer Y-20 oleos share a cap. Sink just the inner
    # cylinder's hidden end into its sleeve, keeping all wheel contacts.
    pts, ix = np.unique(v.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = trimesh.Trimesh(pts, ix.reshape(-1, 3), process=False)
    groups = trimesh.graph.connected_components(mesh.face_adjacency, nodes=np.arange(len(v)))
    count = 0
    for ids in groups:
        xyz = v[ids]
        z = xyz[:, :, 2]
        if len(ids) != 44 or z.max() < -1.77 or z.min() > -3.3:
            continue
        top = z > z.mean()
        delta = xyz[~top].mean(0) - xyz[top].mean(0)
        xyz[top] += delta * 0.034
        v[ids] = xyz
        count += 1
    assert count == 14, count


def build(k):
    r = Rig(k, "air")
    if k in ["KJ500", "KQ200", "Y9EW", "Y9EL"]:
        # Source names for the side array and balance beam are transposed.
        src = {"Y9EW": "Y9EL", "Y9EL": "Y9EW"}.get(k, k)

        def keep(g, m, names, v):
            return np.isin(
                g, [i for i, n in enumerate(names) if n in ("glass", "hull", "canopy", "probe", "hull.001")]
            )

        d = r.add(src, (-2, 1, 3), scale=64.18, base=False, pick=keep)
        v, t, g, m = d
        names = raw(src)["names"]
        m[np.isin(g, np.flatnonzero(np.isin(names, ["glass", "canopy"])))] = -4
        r.commit(d)
        for i, y in enumerate((4.465, -4.465, 9.177, -9.177), 1):
            p = (5.355, y, 1.57)
            prop(r, p, i, 2.01, 6)
            r.tube((3.621, y, 1.59), (5.308, y, 1.57), 0.469, C, -5)
        gear(r, -0.413, 2.64, 11.337, -3.972, -1.192, 0.56, 2)
        for s in [-1, 1]:
            for pos in np.arange(-9, 11.5, 1.795):
                if k == "KQ200" and pos < 1:
                    continue
                r.tube((pos, 1.699 * s, 0.117), (pos, 1.896 * s, 0.117), 0.169, C, -4)

    elif k == "KJ3K":
        # Same transport wing, nacelles, undercarriage and UV as project Y-20.
        for src, bone in [("Y20BASE", C), ("Y20LG", "Gear")]:
            d = r.add(src, scale=1 / 2.173985, base=False)
            if bone == "Gear":
                nest_struts(d[0])
            r.commit(d, bone)
        r.tube((-4, 0, 3.04), (-4, 0, 5.881), 1.089)
        for s in [-1, 1]:
            r.tube((-5.47, s * 1.137, 2.45), (-4, s * 0.628, 5.72), 0.358)
        hub = trimesh.creation.icosphere(subdivisions=3).triangles
        r.part(hub * [5.35, 5.35, 0.697] + [-4, 0, 6.076])
        r.tube((-4, 0, 5.928), (-4, 0, 6.246), 5.319, C, -5, 58)
        r.part(hub * [2.184, 1.66, 1.02] + [19.04, 0, -0.17], C, -5)
    elif k == "SU35":
        # 3, 5 and 8 are fixed example missiles. The runtime mounts the selected loadout.
        d = r.add(k, (2, -1, 3), scale=1.024, base=False, pick=lambda g, *_: ~np.isin(g, [1, 3, 5, 8]))
        v, t, g, m = d
        x, y, z = v.mean(1).T
        m[np.isin(g, [2, 7, 9])] = -4
        m[g == 6] = -1
        mask = np.isin(g, [10, 11, 12, 13]) | ((g == 6) & (x > 3.3) & (z < -0.531) & (abs(y) < 0.452))
        parts = np.where(mask, "Gear", C)
        r.commit(d, parts)
        stores(r, k)
    elif k == "GJ2":
        d = r.add(
            k,
            scale=[1.121, 1.566, 1.247],
            base=False,
            pick=lambda g, m, *_: np.isin(m, [0, 1, 4, 7, 8, 9, 10, 11]),
        )
        v, t, g, m = d
        x, y, z = v.mean(1).T
        r.commit(d, keep=~((z < -0.612) & (x > 2.498) & (abs(y) < 0.3)) & (x > -4.193))
        prop(r, (-4.22, 0, 0.05), 1, 1.102, 3)
        gear(r, -0.522, 1.325, 3.529, -1.611, -0.325, 0.243)
        stores(r, k)
    elif k == "BZK5":
        d = r.add("BZK5", (-2, 1, 3), scale=[8.17, 7.889, 8.26], base=False, pick=lambda g, *_: g == 0)
        v, t, g, m = d
        x, y, z = v.mean(1).T
        r.commit(d, keep=(x > -2.212) & (z > -0.627))
        for s in [-1, 1]:
            r.tube((-0.241, s * 1.381, -0.204), (-0.241, s * 1.381, 0.296), 0.122)
            r.tube((0.238, s * 1.381, 0.268), (-4.331, 1.381 * s, 0.298), 0.139)
        wing(r, [(-3.747, 1.381, 0.287, 1.34, 0.128), (-4.174, 1.405, 1.639, 0.882, 0.13)])
        r.box((-3.991, 0, 1.609), (0.993, 2.83, 0.122))
        prop(r, (-2.201, 0, 0.164), 1, 0.866, 3)
        gear(r, -0.53, 1.394, 2.782, -1.334, 0.023, 0.199)
    elif k == "WZ7":
        loft(
            r,
            [
                (-6.937, 0, 0.359, 0.102, 0.104),
                (-5.27, 0, 0.233, 0.52, 0.498),
                (-2.38, 0, 0.077, 0.828, 0.716),
                (1.691, 0, 0.024, 0.896, 0.831),
                (5.161, 0, 0.072, 0.749, 0.781),
                (6.596, 0, 0.076, 0.395, 0.438),
                (7.172, 0, 0.021, 0.034, 0.036),
            ],
        )
        loft(
            r,
            [
                (-6.14, 0, 0.962, 0.517, 0.422),
                (-3.317, 0, 1.046, 0.698, 0.594),
                (-1.369, 0, 0.913, 0.544, 0.435),
            ],
        )
        nozzle = r.node("FixedNozzle", (-6.12, 0, 0.974))
        r.tube((-6.223, 0, 0.974), (-6.014, 0, 0.974), 0.41, nozzle, -3, 32)
        r.tube((-6.233, 0, 0.974), (-6.217, 0, 0.974), 0.342, nozzle, -5, 32)
        r.tube((-6.241, 0, 0.974), (-6.222, 0, 0.974), 0.288, nozzle, -3, 32)
        for s in [-1, 1]:
            r.tube((-1.107, 0.76 * s, 0.041), (1.839, 0.761 * s, 0.047), 0.144, C, -5)
            r.tube((-2.362, 11.391 * s, 0.532), (-2.019, 11.391 * s, 0.550), 0.052, C, -6)
            for y in [3.61, 5.3, 6.92]:
                x = 2.33 - 0.408 * y
                r.tube((x - 0.79, s * y, 0.065 + 0.029 * y), (x + 0.06, s * y, 0.096 + 0.029 * y), 0.076)
        r.tube((5.46, 0, -0.386), (5.571, 0, -0.539), 0.195, C, -5)
        r.tube((5.571, 0, -0.54), (5.621, 0, -0.613), 0.141, C, -4)
        r.tube((-1.579, 0, 0.964), (-1.298, 0, 0.964), 0.366, C, -3)
        wing(
            r,
            [
                (2.377, 0.388, 0.139, 3.124, 0.244),
                (-0.62, 7.73, 0.371, 1.282, 0.143),
                (-2.24, 11.45, 0.55, 0.586, 0.07),
            ],
        )
        wing(r, [(-5.559, 0.621, 1.142, 1.37, 0.168), (-0.641, 7.759, 0.423, 1.135, 0.121)])
        wing(r, [(-5.312, 0.547, 0.83, 2.11, 0.16), (-6.012, 1.612, 2.45, 0.899, 0.105)])
        gear(r, -0.723, 0.812, 4.332, -1.753, -0.298, 0.273)
    elif k == "CH802":
        loft(
            r,
            [
                (-0.602, 0, 0.01, 0.028, 0.041),
                (0.22, 0, 0.02, 0.098, 0.097),
                (0.53, 0, 0.021, 0.063, 0.058),
                (0.629, 0, 0.014, 0.015, 0.019),
            ],
            n=12,
        )
        wing(r, [(0.075, 0.036, 0.056, 0.296, 0.058), (0.036, 1.196, 0.096, 0.159, 0.033)])
        wing(r, [(-0.499, 0.014, 0.018, 0.166, 0.05), (-0.545, 0.239, 0.211, 0.118, 0.029)])
        r.tube((0.401, 0, -0.029), (0.411, 0, -0.103), 0.058, C, -5)
        r.tube((0.422, 0, -0.074), (0.461, 0, -0.081), 0.031, C, -4)
        prop(r, (-0.641, 0, 0.01), 1, 0.161, 2)
        gear(r, -0.196, 0.174, 0.412, -0.227, 0.019, 0.045)
    else:
        loft(
            r,
            [
                (-1.19, 0, 0.08, 0.038, 0.03),
                (-0.28, 0, 0.049, 0.155, 0.14),
                (0.773, 0, 0.026, 0.211, 0.171),
                (1.196, 0, 0.027, 0.041, 0.033),
            ],
        )
        wing(r, [(0.099, 0.092, 0.096, 0.613, 0.07), (-0.023, 2.11, 0.148, 0.272, 0.044)])
        wing(r, [(-1.062, 0.03, 0.092, 0.292, 0.028), (-1.221, 0.497, 0.447, 0.196, 0.034)])
        for s in [-1, 1]:
            r.tube((-0.929, s * 0.892, 0.172), (0.966, s * 0.892, 0.172), 0.048)
            for j, x in enumerate([0.92, -0.885]):
                r.tube((x, s * 0.892, 0.15), (x, s * 0.892, 0.302), 0.061, C, -5)
                prop(r, (x, s * 0.892, 0.299), j + 1 + (2 if s == 1 else 0), 0.519, 2, True)
        prop(r, (-1.26, 0, 0.08), 5, 0.294, 3)
        gear(r, -0.36, 0.392, 0.744, -0.369, 0.047, 0.077)
    for node in ("LandingGear", "Train", "Cockpit"):
        r.node(node)
    return r


if __name__ == "__main__":
    run(keys, build)
