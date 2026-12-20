"""Vehicle-specific material baking, in metres on the assembled rig.

The three charts share a physical camouflage field. Depth on the finished
geometry drives recess dirt and rim wear. Never lay meshes over the paint.
"""

import cv2
import numpy as np
from batch46_checks import raster

TRACK = {"PLZ07", "PLZ89", "PHZ89", "ZSD89", "AFT8", "Z89LOG", "PPZ10", "VN20", "ZBD05", "ZBD05A"}
WHEELED = {
    "MV3",
    "EQ2102",
    "PHL03",
    "PHL11",
    "PHL16",
    "PCL181",
    "PCL171",
    "HQ6A",
    "HQ12",
    "HQ16A",
    "HQ16B",
    "HQ16FE",
    "CJ1K",
    "CJ100",
    "DF17",
}
TRANSFER = {
    "Z10CMD",
    "ZSL10",
    "EWV",
    "Z09REC",
    "PLL09",
    "PLL05",
    "PCP001",
    "ZBD86A",
    "MSAT",
    "MSCMD",
    "MSREC",
    "PGZ04",
    "HQ11",
    "PLZ05",
    "PLZ05B",
}
RIMS = {
    "PHL03",
    "PHL16",
    "PCL181",
    "PCP001",
    "MSAT",
    "MSREC",
    "MSCMD",
    "CJ1K",
    "CJ100",
    "HQ12",
    "DF17",
    "HQ17A",
}
UNITS = TRACK | WHEELED | TRANSFER | RIMS | {"CLAW", "FOB", "AFT10", "C625"}


def rims(key, out, v, parts, uv, side):
    # The lower right quadrant of the end chart is reserved for rolling
    # parts. Project around each axle, never through the side of the hull.
    if key not in RIMS:
        return
    assert side >= 1024
    x0, y0, radius = int(0.743 * side), int(0.87 * side), int(0.106 * side)
    n = radius + 9
    z, x = np.mgrid[-n : n + 1, -n : n + 1].astype("f") / radius
    r = np.hypot(x, z)
    a = np.arctan2(z, x)
    base = np.asarray(palette(key)[2], dtype="f")
    color = np.zeros((*r.shape, 3), "f")
    for lim, rgb in [
        (2, [38, 37, 34]),
        (0.951, [32, 32, 31]),
        (0.88, [45, 44, 40]),
        (0.85, [36, 35, 33]),
        (0.71, [43, 42, 39]),
        (0.655, [25, 25, 23]),
        (0.604, base + 12),
        (0.569, base - 27),
        (0.52, base - 10),
        (0.398, base + 7),
        (0.365, base - 12),
        (0.226, base - 27),
        (0.198, base + 6),
        (0.126, base - 20),
        (0.105, base),
    ]:
        color[r < lim] = rgb
    # Tread shoulders, cast-in ribs, recessed fasteners and hub nuts.
    color[(r > 0.91) & (np.cos(a * 58 + np.sin(27 * r) * 2) > 0.06)] -= 11
    color[(r > 0.746) & (r < 0.831) & (np.sin(a * 110) > 0.59)] += 6
    for i in range(10):
        angle = i * np.pi / 5
        for dist, rad, shade in [
            (0.464, 0.046, [32, 32, 28]),
            (0.298, 0.039, [28, 28, 25]),
            (0.298, 0.024, base + 25),
        ]:
            color[np.hypot(x - dist * np.cos(angle), z - dist * np.sin(angle)) < rad] = shade
    color += (np.cos(r * 315) * 1.75 + np.sin(a * 11 + r * 8) * 1.6)[:, :, None]
    out[y0 - n : y0 + n + 1, x0 - n : x0 + n + 1] = color.clip(8, 165)
    for part in np.unique(parts):
        if not part.startswith("Roue_") or part.startswith("Roue_Elev_"):
            continue
        sel = parts == part
        coords = v[sel][:, :, [0, 2]]
        lo, hi = coords.min((0, 1)), coords.max((0, 1))
        unit = (coords - (lo + hi) / 2) * 2 / (hi - lo)
        uv[sel] = (unit * radius + [x0 + 0.5, len(out) - y0 - 0.5]) / len(out)


def palette(key):
    if key == "CJ100":
        return [[40, 47, 39], [62, 74, 55], [82, 95, 72], [115, 112, 93]]
    if key.startswith("ZBD05"):
        return [[40, 61, 80], [70, 92, 116], [122, 149, 162], [169, 179, 172]]
    if key in ("EQ2102", "MV3", "FOB"):
        return [[40, 46, 39], [55, 64, 50], [66, 76, 55], [81, 84, 63]]
    if key in ("Z89LOG", "AFT8", "ZSD89", "PPZ10"):
        return [[41, 43, 33], [61, 63, 42], [83, 87, 53], [106, 96, 68]]
    if key in ("Z10CMD", "EWV", "ZSL10", "PLL09", "Z09REC", "ZBD86A"):
        return [[36, 40, 39], [67, 72, 53], [89, 92, 65], [128, 118, 87]]
    if key in ("PLZ07", "PLZ89", "PHZ89"):
        return [[35, 44, 42], [57, 73, 46], [93, 111, 60], [139, 122, 92]]
    if key.startswith("HQ16") or key in ("PHL03", "PHL16", "PHL11"):
        return [[33, 40, 37], [53, 71, 47], [86, 99, 57], [123, 116, 82]]
    if key in {"AFT10", "C625", "HQ17A", "CLAW"} | RIMS:
        return [[49, 61, 49], [69, 78, 55], [101, 113, 74], [148, 138, 98]]
    return [[40, 48, 36], [61, 72, 50], [78, 85, 58], [107, 105, 73]]


def handwork(key, axis, img, loc):
    # The unit plans place welds, covers and stencils on actual plate edges.
    def line(a, b, c=-29, r=1):
        p1, p2 = loc(*a), loc(*b)
        for off, g in [(1, 16), (0, c)]:
            cv2.line(img, (p1[0], p1[1] + off), (p2[0], p2[1] + off), (g,) * 3, r, cv2.LINE_AA)

    def hatch(x, z, w, h):
        for a, b in [
            ((x, z), (x + w, z)),
            ((x + w, z), (x + w, z + h)),
            ((x + w, z + h), (x, z + h)),
            ((x, z + h), (x, z)),
        ]:
            line(a, b)
        for xx in (x + 0.047, x + w - 0.047):
            for zz in (z + 0.044, z + h - 0.044):
                cv2.circle(img, loc(xx, zz), 2, (-35,) * 3, -1)
                cv2.circle(img, loc(xx, zz + 0.008), 1, (29,) * 3, -1)

    def badge(x, z, code, w=0.36):
        d = loc(x, z)[0] - loc(x - w, z)[0]
        if d < 13:
            return
        pts = [
            loc(x + w * a * np.sin(i * np.pi / 5) / 2, z + w * a * np.cos(i * np.pi / 5) / 2)
            for i, a in enumerate([1, 0.42] * 5)
        ]
        cv2.fillPoly(img, [np.array(pts, np.int32)], (97, -34, -26), cv2.LINE_AA)
        cv2.polylines(img, [np.array(pts, np.int32)], True, (130, 67, 5), 1, cv2.LINE_AA)
        cv2.putText(
            img,
            code,
            loc(x + w * 0.7, z - w * 0.29),
            cv2.FONT_HERSHEY_SIMPLEX,
            d / 34,
            (113, 112, 101),
            max(1, d // 15),
            cv2.LINE_AA,
        )

    if axis == 1:
        if key == "EQ2102":
            hatch(1.01, 1.456, 1.048, 0.743)
            badge(1.36, 1.799, "21", 0.228)
            for x in [-3.711, -2.973, -2.216, -1.478, -0.748, 0.005, 0.724]:
                line((x, 1.4), (x, 2.06))
            for z in np.arange(1.455, 2.103, 0.183):
                line((-3.687, z), (1.512, z))
        elif key in ("PLZ07", "PLZ89", "PHZ89"):
            for x in np.arange(-3.012, 2.918, 0.865):
                hatch(x, 1.092, 0.825, 0.318)
            if key != "PHZ89":
                hatch(-2.61, 1.867, 0.589, 0.491)
                badge(-1.64, 2.11, "07" if key == "PLZ07" else "89", 0.32)
                for z in np.arange(2.049, 2.431, 0.062):
                    line((-2.505, z), (-2.143, z), -38, 2)
                line((-2.872, 1.739), (-0.225, 1.739))
        elif key in ("ZSL10", "Z10CMD", "EWV"):
            for x in [-3.22, -2.18, -1.14]:
                hatch(x, 2.069, 0.83, 0.45)
        elif key.startswith("HQ16"):
            for x in [3.343, 4.368]:
                hatch(x, 1.899, 0.962, 1.184)
            badge(3.635, 2.224, "16", 0.232)
            for z in [2.107, 2.866, 3.513]:
                line((-4.723, z), (1.176, z), -18)
        elif key in ("MSREC", "MSCMD", "MSAT", "PCP001", "PCL171"):
            offset = 0.96 if key == "PCL171" else 0
            for xx in (-1.168, -0.136):
                hatch(xx + offset, 1.016, 0.975, 0.494)
            badge(0.164 + offset, 1.287, "02", 0.197)
        elif key in ("ZSD89", "Z89LOG", "AFT8", "PPZ10", "AFT10", "C625"):
            for x in np.arange(-2.88, 2.08, 0.724):
                hatch(x, 1.122, 0.696, 0.302)
            badge(1.13, 1.724, {"C625": "25", "AFT10": "10", "PPZ10": "10"}.get(key, "89"), 0.278)
            for x in [-2.59, -1.82, -1.05]:
                hatch(x, 1.598, 0.662, 0.341)
        elif key in WHEELED:
            for x in [-3.82, -3.06, -2.30, -1.54, -0.78]:
                hatch(x, 1.29, 0.714, 0.42)
        elif key in TRACK:
            for x in np.arange(-2.743, 2.483, 0.761):
                hatch(x, 1.122, 0.728, 0.294)
    if axis == 2 and key in ("PLZ07", "PLZ89", "PHZ89"):
        hatch(1.237, -1.02, 1.127, 1.031)
        for x in np.arange(1.307, 2.308, 0.061):
            line((x, -0.95), (x, -0.051), -34, 2)
        hatch(1.308, 0.25, 1.006, 0.707)
    if axis == 0 and key in ("EQ2102", "MV3"):
        for y in [-0.77, 0.77]:
            line((y, 1.261), (y, 1.996))


def paint(key, field, v, normals, mat, parts, uv, side, rng):
    low, high = v.min((0, 1)), v.max((0, 1))
    # Tall whips have no meaningful surface area. Keep their own coordinates
    # but allocate most of the side chart to the armour below them.
    high[2] = min(high[2], max(2.9, float(np.percentile(v[:, :, 2], 99.83)) + 0.22))
    if key.startswith("PLZ"):
        high[2] = 3.52
    res = len(field)
    direction = abs(normals).argmax(1)
    table = np.asarray(palette(key), dtype="f")
    # A discrete three-dimensional pattern avoids unrelated scales on
    # a side skirt, its top lip and a transplanted turret.
    seed = rng.random((39, 51, 93)).astype("f")

    def layer(x, y, z, step):
        return seed[
            np.floor(z / step).astype(int) % 39,
            np.floor(y / step).astype(int) % 51,
            np.floor(x / step).astype(int) % 93,
        ]

    for axis, a, b, left, top, right, bottom in [
        (1, 0, 2, 0.009, 0.027, 0.991, 0.424),
        (2, 0, 1, 0.009, 0.448, 0.991, 0.732),
        (0, 1, 2, 0.009, 0.75, 0.492, 0.992),
    ]:
        ox, oy, xx, yy = (int(s * side) for s in (left, top, right, bottom))
        w, h = xx - ox, yy - oy
        dx = (high[a] - low[a]) / (w - 1)
        dz = (high[b] - low[b]) / (h - 1)
        proj = v[:, :, [a, b, axis]].copy()
        proj[:, :, 0] = (v[:, :, a] - low[a]) / dx
        proj[:, :, 1] = (high[b] - v[:, :, b]) / dz
        if axis == 1:
            proj[:, :, 2] *= -1
        mask = direction == axis
        uv[mask, :, 0] = (ox + proj[mask, :, 0] + 0.5) / res
        uv[mask, :, 1] = 1 - (oy + proj[mask, :, 1].clip(0, h - 1) + 0.5) / res
        depth, _, face, _ = raster(proj, w, h)
        valid = face >= 0
        depth = np.where(valid, depth, 0).astype("f")
        vv, uu = np.indices((h, w), dtype="f")
        coords = [None] * 3
        coords[axis] = abs(depth)
        coords[a] = uu * dx + low[a]
        coords[b] = high[b] - vv * dz
        x, y, z = coords
        y = np.abs(y)
        f = 0.57 * layer(x, y, z, 0.673) + 0.26 * layer(x, y, z, 0.331) + 0.17 * layer(x, y, z, 0.147)
        if key not in {
            "EQ2102",
            "MV3",
            "PLZ07",
            "PLZ05",
            "PLZ05B",
            "HQ11",
            "HQ16A",
            "HQ16B",
            "HQ16FE",
            "VN20",
            "ZBD05",
            "ZBD05A",
        }:
            # Main blocks with small, stepped satellite patches like ZBD-04A.
            f += 0.128 * (layer(x, y, z, 0.086) - 0.5) + 0.085 * (layer(x, y, z, 0.043) - 0.5)
        if key == "CJ100":
            f = 0.73 * layer(x, y, z, 1.15) + 0.27 * f
        col = table[np.digitize(f, [0.29, 0.536, 0.733])]
        if key in ("MV3", "FOB", "EQ2102"):
            col = col * 0.34 + np.array([48, 54, 42], dtype="f")
        val = np.zeros((h, w), dtype="f")
        # Multi-scale ambient occlusion from depth differences. Ignore
        # background and large gaps. Add rain marks and lower-hull dust.
        for step, power in [(0.018, 24), (0.083, 18), (0.212, 14)]:
            amount = np.zeros_like(val)
            for dy, du in [(0, 1), (1, 0), (-1, 0), (0, -1)]:
                shift = dy * max(1, int(step / dz)), du * max(1, int(step / dx))
                diff = np.roll(depth, shift, axis=(0, 1)) - depth
                good = valid & np.roll(valid, shift, axis=(0, 1)) & (abs(diff) < 0.55)
                amount += np.where(good, (diff / step).clip(-0.42, 1), 0)
            val -= amount * power / 3
        for metre, gain in [(0.73, 3.6), (0.119, 3.1), (0.025, 2.7)]:
            sz = max(2, int(h * dz / metre)), max(2, int(w * dx / metre))
            val += cv2.resize(rng.normal(0, gain, sz).astype("f"), (w, h), interpolation=cv2.INTER_CUBIC)
        val += rng.normal(0, 2.3, (h, w))
        if axis != 2:
            val += cv2.blur(rng.normal(0, 8, (h, w)).astype("f"), (1, 19))
        col += val[:, :, None]
        below = np.clip((1.24 - z) * 0.59, 0, 0.54)[:, :, None]
        col = col * (1 - below) + below * ([67, 59, 45] + val[:, :, None])
        if key in TRACK:
            belt = (z < 1.08) & (y > 1.012)
            col[belt] = [44, 42, 36] + val[belt, None] * 0.83
            if axis == 1 and key in ("PLZ07", "PLZ89", "PHZ89"):
                for cx, cz in [
                    (-2.96, 0.657),
                    (-2.191, 0.448),
                    (-1.35, 0.448),
                    (-0.383, 0.448),
                    (0.513, 0.448),
                    (1.412, 0.448),
                    (2.304, 0.448),
                    (2.942, 0.739),
                ]:
                    rad = np.hypot(x - cx, z - cz)
                    for rr, shade in [
                        (0.409, [32, 32, 28]),
                        (0.343, [97, 96, 79]),
                        (0.314, [67, 75, 48]),
                        (0.202, [44, 45, 32]),
                        (0.158, [75, 79, 54]),
                        (0.087, [48, 51, 39]),
                    ]:
                        pick = (rad < rr) & belt
                        col[pick] = shade + val[pick, None] * 0.78
        marks = np.zeros_like(col)
        handwork(key, axis, marks, lambda x, z: (round((x - low[a]) / dx), round((high[b] - z) / dz)))
        col += marks
        # Bleed at least five pixels on every chart side for the first mips.
        tile = np.clip(col, 9, 211).astype("uint8")
        field[oy - 5 : yy + 5, ox - 5 : xx + 5] = cv2.copyMakeBorder(tile, 5, 5, 5, 5, cv2.BORDER_REPLICATE)
    # Dark vulcanised rubber, dull fittings, window glass and light lenses.
    for j, c in enumerate(
        [
            (33, 32, 29),
            (52, 51, 46),
            (34, 47, 52),
            (61, 68, 53),
            (176, 172, 146),
            (133, 45, 31),
            (166, 119, 46),
            (55, 61, 49),
        ]
    ):
        field[:15, j * 16 : j * 16 + 16] = c
    return uv
