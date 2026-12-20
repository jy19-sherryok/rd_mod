"""Uncrewed systems, plus isolated display art for the existing logistics role."""

from batch47_armor import *

keys = ["FPVR", "FPVFO", "JARI", "FOB"]


def build(k):
    if k == "JARI":
        r = Rig(k, "sea")
        r.hull(
            [
                (-7.41, 1.21, -0.81, 1.13),
                (-3, 1.72, -1.24, 1.37),
                (3.68, 1.56, -0.96, 1.58),
                (7.5, 0.04, 0.02, 1.822),
            ]
        )
        r.hull([(-6.69, 2.351, 0.612, 1.233), (-1, 2.409, 0.84, 1.507), (3.73, 1.51, 1.18, 1.63)])
        for s in [-1, 1]:
            p = np.array([0, s * 1.922, 0])
            v = []
            for x, w, a, b in [
                (-7.06, 0.31, -0.571, 1.055),
                (-2.51, 0.383, -0.63, 1.346),
                (3.32, 0.026, 0.392, 1.265),
            ]:
                for y in [-w, w]:
                    for z in [a, b]:
                        v.append(np.array([x, y, z]) + p)
            r.part(trimesh.convex.convex_hull(np.array(v)).triangles)
            r.tube((-7.44, s * 0.8, 0.16), (-7.699, s * 0.8, 0.16), 0.238, C, -3)
            for x in [-4.91, -4.178, -3.44]:
                r.box((x, s * 1.176, 1.36), (0.541, 0.61, 0.111), C, -5)
            r.box((-0.94, s * 1.414, 1.552), (2.435, 0.381, 0.44))
            r.tube((-3.19, s * 0.94, 1.36), (-3.19, s * 0.94, 3.573), 0.02, C, -3)
        r.hull(
            [
                (-3.31, 1.29, 1.304, 2.11),
                (-1.53, 1.17, 1.315, 2.714),
                (1.916, 0.96, 1.475, 2.693),
                (2.47, 1.012, 1.44, 1.76),
            ]
        )
        r.hull([(-1.682, 0.683, 2.53, 3.22), (-0.28, 0.612, 2.53, 3.41), (0.582, 0.493, 2.627, 3.27)])
        r.hull([(-1.462, 0.414, 3.18, 4.63), (-0.396, 0.421, 3.216, 4.56)])
        r.box((-0.888, 0, 4.389), (1.283, 1.283, 0.623), C, -5)
        r.tube((-0.871, 0, 4.67), (-0.871, 0, 5.16), 0.26)
        r.node(R, (-0.871, 0, 5.16))
        r.box((-0.871, 0, 5.217), (0.264, 1.934, 0.159), R, -6)
        aerial(r, -1.31, 0, 4.744, 1.038)
        for i in range(8):
            r.box((-5.27 + i * 0.362, 0, 1.323), (0.275, 1.13, 0.09), C, -5)
        rcws(r, 3.737, 0, 1.571, 1.34, station=2)
        return r
    r = Rig(k)
    if k == "FOB":
        # Original logistics footprint and collision remain owned by the FOB descriptor.
        for x in [-9.5, -3, 3.5, 10.0]:
            for y in [-9.5, 9.5]:
                r.box((x, y, 1.195), (6.158, 2.512, 2.39))
                for t in range(14):
                    for s in [-1, 1]:
                        r.box((x - 2.709 + t * 0.416, y + s * 1.267, 1.201), (0.104, 0.063, 2.33), C, -5)
                for s in [-1, 1]:
                    r.box((x + 3.096, y + 0.618 * s, 1.201), (0.109, 1.214, 2.241))
                    r.box((x + 3.166, y + 0.422 * s, 1.201), (0.06, 0.056, 2.123), C, -5)
        for x in [-9, -2, 5]:
            r.hull([(x - 2.52, 3.628, 0, 2.311), (x + 2.52, 3.628, 0, 2.311)])
            for s in [-1, 1]:
                r.box((x + s * 1.281, 0, 2.89), (2.936, 7.561, 0.169), C, -1, 25 * s)
                for y in np.arange(-3.5, 3.6, 1.66):
                    r.box((x + 2.537 * s, y, 1.39), (0.063, 0.853, 0.649), C, -4)
        for i in range(4):
            for j in range(3):
                r.tube(
                    (10.6 + j * 0.88, -4.82 + i * 2.35, 0.11),
                    (10.6 + j * 0.88, -4.82 + i * 2.35, 1.386),
                    0.402,
                    C,
                    -5,
                )
        for y in [-13.1, 13.1]:
            for i in range(18):
                r.box((-13 + i * 1.59, y, 0.697), (1.533, 1.21, 1.394), C)
        r.node(R, (10.4, 5.58, 5.41))
        r.tube((10.4, 5.58, 0), (10.4, 5.58, 5.468), 0.13, C, -5)
        r.box((10.4, 5.58, 5.529), (0.373, 2.028, 0.312), R)
        return r
    d = r.add("FPVR", length=0.623)
    v, t, g, m = d
    x, y, z = v.mean(1).T
    parts = groups(g)
    # Fit each shaft from the broad outer blade faces, then isolate only that disc.
    for i, (a, b) in enumerate([(1, 1), (1, -1), (-1, 1), (-1, -1)], 1):
        sel = (x * a > 0.086) & (y * b > 0.087)
        pts = v[sel].reshape(-1, 3)
        h = float(np.median(pts[pts[:, 2] > np.percentile(pts[:, 2], 84), 2]))
        p = center(v[sel & (z > h - 0.019)])
        parts[sel & (z > h - 0.018)] = r.node("Prop" + str(i), p)
    if k == "FPVFO":
        r.tube((-0.139, 0, 0.029), (0.133, 0, 0.029), 0.064, C, -5, 28)
        for x0 in np.arange(-0.129, 0.13, 0.017):
            r.tube((x0, 0, 0.029), (x0 + 0.009, 0, 0.029), 0.066, C, -6)
        r.tube((-0.167, 0, 0.029), (-0.129, 0, 0.029), 0.078, C, -3)
        r.box((-0.015, 0, 0.078), (0.189, 0.066, 0.041))
    r.commit(d, parts)
    return r


if __name__ == "__main__":
    run(keys, build)
