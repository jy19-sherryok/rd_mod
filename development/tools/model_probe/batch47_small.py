"""Uncrewed systems, plus isolated display art for the existing logistics role."""

from batch47_armor import *

keys = ["FPVR", "FPVFO", "JARI", "FOB"]


def build(k):
    if k == "JARI":
        # The 15 m demonstrator is a hard-chine monohull, unlike the much
        # larger trimaran sometimes shown under the same family name.
        r = Rig(k,"sea")
        hull = []
        for x,beam,z,keel in [(-7.38,1.918,1.11,-.88),(-4.6,2.016,1.27,-.982),
                              (-1,2.031,1.43,-1.02),(2.6,1.796,1.57,-.721),
                              (5.6,1.07,1.71,-.04),(7.5,.033,1.86,.912)]:
            for s in (-1,1):
                hull.extend([(x,s*beam,z),(x,s*beam*.917,z-.43),(x,s*.23*beam,keel)])
        r.part(trimesh.convex.convex_hull(np.array(hull)).triangles)
        for s in [-1,1]:
            r.tube((-7.26,s*.617,.16),(-7.5,s*.617,.16),.291,C,-3)
            r.tube((-7.481,s*.617,.16),(-7.41,s*.617,.16),.176,C,-5)
            for x in [-4.91,-4.178,-3.44]:
                r.box((x,s*1.176,1.37+.049*(x+4.91)),(.552,.633,.139))
            for x in (-6.781,2.678):
                z=1.118 if x<0 else 1.559
                for j in (-.085,.085):
                    r.tube((x+j,s*1.501,z-.057),(x+j,s*1.501,z+.12),.051,C,-5,9)
                r.box((x,s*1.501,z+.112),(.423,.075,.052),C,-5)
            for x0,x1,y0,y1,z0,z1 in [(-7.36,-4.6,1.896,1.988,1.056,1.222),
                    (-4.6,-1,1.988,2.009,1.222,1.378),(-1,2.6,2.009,1.779,1.378,1.519),
                    (2.6,5.6,1.779,1.057,1.519,1.66),(5.6,7.49,1.057,.032,1.66,1.826)]:
                r.tube((x0,s*y0,z0),(x1,s*y1,z1),.054,C,-5,9)
            r.box((-.94,s*1.358,1.528),(2.435,.381,.38))
            r.tube((-3.19,s*.94,1.36),(-3.19,s*.94,3.573),.02,C,-3)
            for j in range(8):
                r.box((-2.295,s*1.083,1.655+j*.058),(.66,.183,.029),C,-5)
        # Sloping deckhouse and compact faceted integrated mast.
        def house(levels):
            cloud=[(x,side*w,z) for z,fore,aft,w in levels for x in [fore,aft] for side in (-1,1)]
            r.part(trimesh.convex.convex_hull(np.asarray(cloud)).triangles)
        house([(1.256,2.92,-3.32,1.296),(1.786,2.354,-3.301,1.178),(2.723,1.19,-2.16,.88)])
        house([(2.64,1.09,-1.924,.846),(3.378,.535,-1.591,.661),(4.087,.143,-1.363,.526)])
        r.box((.358,0,3.718),(.082,1.018,.694),C,-5,-28)
        for sign in [-1,1]:
            r.tube((-.544,sign*.49,3.647),(-.544,sign*.631,3.647),.314,C,-5,8)
            r.tube((-.544,sign*.628,3.647),(-.544,sign*.654,3.647),.246,C,-6,8)
        r.tube((-.59,0,4.019),(-.59,0,4.217),.436)
        r.node(R,(-.59,0,4.18))
        r.box((-.59,0,4.294),(.212,1.412,.178),R,-6)
        r.tube((-1.14,0,4.031),(-1.14,0,4.395),.071,C,-5)
        aerial(r,-1.14,0,4.38,.785)
        r.tube((-2.764,0,2.098),(-2.764,0,2.712),.183)
        r.part(trimesh.creation.icosphere(subdivisions=2,radius=.313).triangles+[-2.764,0,2.901])
        r.tube((3.737,0,1.534),(3.737,0,1.77),.561)
        rcws(r,3.737,0,1.751,1.34,station=2)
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
