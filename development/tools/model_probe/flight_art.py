"""Prepare isolated jet UV atlases, retaining original liveries wherever available."""

from flight_defs import PLANES
from flight_sources import art, out
import sys, hashlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter


def orient(k):
    s, length, span = PLANES[k]
    d = np.load(out / (s + "-raw.npz"))
    v, g, m, t = d["v"].astype(float), d["g"], d["m"], d["t"].astype(float)
    keep = np.ones(len(v), bool)
    prop = np.zeros(len(v), bool)
    images = {}
    if s in ("F11", "F15", "F16", "FWL"):
        names = d["names"].tolist()
        keep = ~np.isin(
            g,
            [
                i
                for i, n in enumerate(names)
                if n.startswith(
                    (
                        "gear",
                        "wheel",
                        "pl_",
                        "pylon",
                        "akd_",
                        "rocket_pylon",
                        "j_11b_pylon",
                        "pilot",
                    )
                )
                or "#@root" in n
                or (k.endswith("D") and n.startswith("optic"))
            ],
        )
        if s == "FWL":
            prop = g == names.index("prop01_1")
        if s == "F15" and k == "F15D":
            # Carrier EW has a second seat. Extend the aft transparency over the spine.
            for i, n in enumerate(names):
                if n.startswith("blister"):
                    x = v[g == i, :, 2]
                    v[g == i, :, 2] = x - np.clip((8.35 - x) * 0.56, 0, 1.27)
        for i, mat in enumerate(d["mats"]):
            if mat != "glass":
                images[i] = out / (s + "_" + mat)
        v = v[:, :, [2, 0, 1]]
        if s == "F15":
            v = v[:, ::-1]
            t = t[:, ::-1]
        if k.endswith("D"):
            v[:, :, 0] -= np.maximum(0, v[:, :, 0] - 10) * 0.19
    elif s == "F10":
        from assault_art import islands

        xyz, f = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
        ix = islands(xyz, f.reshape(-1, 3))
        keep = ~(
            np.isin(g, [2, 3, 4])
            | np.isin(ix, [29, 34, 41, 42, 43, 44, 45, 46, 47, 66])
            # Materials 1 and 21 include the fin and the fuselage brake doors.
        )
        v[:, :, 1] -= 0.701
    elif s == "F35":
        v[:, :, :2] *= -1
        if k == "F35N":
            v[:, :, 1] += (
                np.sign(v[:, :, 1]) * np.maximum(abs(v[:, :, 1]) - 46, 0) * 0.17
            )
    elif s == "F36":
        v = v[:, :, [2, 0, 1]]
        x, y, z = v.mean(1).T
        keep = ~(
            ((z < 4.06) & (x > 4.7) & (abs(y) < 0.82))
            | ((z < 4.03) & (x > -4.6) & (x < -0.34) & (abs(y) > 1.3) & (abs(y) < 3.28))
        )
        # Discard thousands of sub-pixel fasteners before simplification.
        from assault_art import islands

        xyz, idx = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
        group = islands(xyz, idx.reshape(-1, 3))
        hi = np.full((group.max() + 1, 3), -1e6)
        lo = -hi.copy()
        np.maximum.at(hi, group, v.max(1))
        np.minimum.at(lo, group, v.min(1))
        keep &= np.max(hi - lo, 1)[group] > 0.043
    elif s == "F50":
        x, y, z = v.transpose(2, 0, 1)
        v = np.stack((z * 0.8660254 - y * 0.5, x, y * 0.8660254 + z * 0.5), 2)
    else:
        v = v[:, :, [1, 0, 2]]
        v[:, :, 0] *= -1
        if s == "FKJ":
            keep = g < 314
            images = {i: out / f"FKJ_{i}_1.png" for i in range(1, 8)}
        if s == "FH6":
            keep = g == 0
            # Restore handedness and readable side numbers on both flanks.
            v[:, :, 1] *= -1
            # This GLB stores the skin upside down relative to Blender's UVs.
            # The cockpit interior occupies the lower right, the fin the top.
            t[..., 1] = 1 - t[..., 1]
            images = {0: out / "h6k_0.png"}
        if s == "F20":
            images = {0: out / "J20-C_A.png"}
    v, t, m, prop = v[keep], t[keep], m[keep], prop[keep]
    lo, hi = v.min((0, 1)), v.max((0, 1))
    mid = (lo + hi) / 2
    mid[2] = {
        "F11": 0,
        "F15": 0,
        "F16": 0,
        "FWL": 0.08,
        "F10": 0,
        "F20": 0,
        "F20A": 0,
        "F35": -9,
        "F36": 5.29,
        "F50": -2,
        "FKJ": 0.056,
        "FH6": 4.72,
    }[s]
    scale = length / (hi[0] - lo[0])
    v = (v - mid) * [scale, span / (hi[1] - lo[1]), scale]
    if s == "F15" and k == "F15B":
        v[:, :, 0] += np.clip((v[:, :, 0] - 9.7) * 0.3, 0, 0.24)
        v[:, :, 0] = (v[:, :, 0] - 0.12) * length / (length + 0.24)
    if s == "F50":
        # Remove build plate sprues at the articulation slots and exhaust.
        x, y, z = v.mean(1).T
        trim = ((abs(y) > 2.72) & (x < -6.2) & (z < -0.11)) | (
            (x < -8.67) & (abs(y) < 2.65) & (z < -0.49)
        )
        trim |= (abs(y) > 2.9) & (x < -8.1)
        trim |= (x < -5.45) & (abs(y) > 2.87) & (v[:, :, 2].min(1) < -0.18)
        trim |= (x < -6) & (abs(y) < 2.17) & (z < -0.98)
        v, t, m, prop = v[~trim], t[~trim], m[~trim], prop[~trim]
    if s == "F20A":
        # Blend a raised spine into the rear canopy of the updated version.
        v[:, :, 2] += (
            0.14
            * np.exp(-(((v[:, :, 0] - 2.7) / 2.55) ** 2) - (v[:, :, 1] / 0.77) ** 2)
            * np.clip(v[:, :, 2], 0, 1)
        )
    a, b, c = v.transpose(1, 0, 2)
    good = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1.0e-9
    v, t, m, prop = v[good], t[good], m[good], prop[good]
    return v, t, m, prop, images


def star(draw, x, y, r):
    for j, color in [(1.0, (175, 132, 62)), (0.83, (146, 50, 43))]:
        draw.polygon(
            [
                (
                    x + j * r * (0.42 if i % 2 else 1) * np.sin(i * np.pi / 5),
                    y - j * r * (0.42 if i % 2 else 1) * np.cos(i * np.pi / 5),
                )
                for i in range(10)
            ],
            color,
        )


def project(k, img, v, m, rng):
    s, length, span = PLANES[k]
    # Reserve separate deck, ventral and side fields on the atlas.
    draw = ImageDraw.Draw(img)
    base = {
        "F35A": (99, 111, 123),
        "F35N": (120, 131, 139),
        "F36": (91, 102, 109),
        "F50": (106, 117, 126),
        "F20A": (92, 104, 113),
        "F10C": (138, 150, 159),
    }[k]

    def paint(shade):
        return tuple(int(ch + shade) for ch in base)

    for row in range(3):
        y = row * 948
        draw.rectangle((0, y, 3071, y + 947), fill=paint([0, 13, 6][row]))
        # Faceted changes of finish between adjacent panels.
        for j in range(40):
            x0 = rng.integers(0, 3100)
            y0 = rng.integers(y, y + 930)
            w, h = rng.integers(63, 310, 2)
            draw.polygon(
                [
                    (x0, y0),
                    (x0 + w, y0),
                    (x0 + w - h, min(y0 + h, y + 946)),
                    (x0 - h, min(y0 + h, y + 946)),
                ],
                paint(rng.integers(-7, 8) + 5 * row),
            )
        for side in (-1, 1):

            def line(points):
                pts = [(x, y + 474 + side * z) for x, z in points]
                draw.line(pts, paint(-26 + 4 * row), 3)
                draw.line([(x, yy + 2) for x, yy in pts], paint(12 + 4 * row), 1)

            for x in [
                343,
                502,
                675,
                869,
                995,
                1252,
                1430,
                1671,
                1872,
                2144,
                2450,
                2625,
            ]:
                line([(x, 0), (x, 57), (x - 54, 73), (x - 173, 73)])
                for h in range(7, 52, 8):
                    draw.ellipse(
                        (x + 4, y + 474 + side * h, x + 6, y + 474 + side * h + 2),
                        fill=paint(-33),
                    )
            if row != 2:
                for x in [460, 720, 950, 1210, 1460, 1710, 1870, 2200]:
                    line([(x, 79), (x - 568, 391), (x - 610, 391)])
                for h in [90, 134, 215, 329, 411]:
                    line([(561, h), (1810 - h * 2, h)])
                for x in [476, 697, 1021, 1435]:
                    for h in range(9):
                        draw.line(
                            (
                                x + h * 6,
                                y + 474 + side * 37,
                                x + h * 6 - 14,
                                y + 474 + side * 57,
                            ),
                            paint(-31),
                            3,
                        )
        if row < 2:
            for side in (-1, 1):
                x = {
                    "F10C": 905,
                    "F35A": 1008,
                    "F35N": 1008,
                    "F36": 915,
                    "F50": 717,
                    "F20A": 1100,
                }[k]
                star(draw, x, y + 474 + side * 284, 32)
                draw.text(
                    (x + 52, y + 452 + side * 284),
                    {
                        "F35A": "3501",
                        "F35N": "3503",
                        "F36": "36012",
                        "F50": "5001",
                        "F20A": "62021",
                        "F10C": "50655",
                    }[k],
                    font=ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 30),
                    fill=paint(-51),
                )
    a, b, c = v.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    x, y, z = v.transpose(2, 0, 1)
    top = abs(n[:, 2]) > np.linalg.norm(n, axis=1) * 0.41
    u = 1536 + x * (2980 / length)
    w = np.where(
        top[:, None],
        474 - y * (922 / span) + (n[:, 2:3] < 0) * 948,
        2370 - z * min(170, 450 / np.max(abs(z))),
    )
    t = np.stack((u, 3072 - w), axis=2) / 3072
    # Metals, exhaust, antiglare and windscreen use the bottom paint strip.
    x, y, z = v.mean(1).T
    if k == "F10C":
        for mat, idx in [
            (5, 0),
            (13, 1),
            (16, 2),
            (7, 0),
            (9, 3),
            (18, 4),
            (23, 5),
            (11, 7),
        ]:
            t[m == mat] = swatch(idx)
    elif k in ("F20A", "F35A", "F35N"):
        t[(x < -0.365 * length) & (abs(y) < 0.113 * span) & (z < 0.48)] = swatch(2)
        # A continuous longitudinal UV also removes the stepped radome seam.
        nose = v[:, :, 0].min(1) > .374 * length
        u = 2220 + 5600 * (v[nose, :, 0] / length - .374)
        t[nose] = np.stack((u, 1280 + 8 * v[nose, :, 1]), axis=2) / 3072
        draw.rectangle((2180, 1750, 3000, 1830), paint(0))
        draw.rectangle((2410, 1750, 3000, 1830), "#64717b")
        draw.line((2410, 1750, 2410, 1830), paint(-32), 3)
        canopy(k, img, v, t, base)
    else:
        t[(x < -0.365 * length) & (abs(y) < 0.113 * span) & (z < 0.48)] = swatch(2)
        t[x > 0.408 * length] = swatch(7)
        delta_canopy(k, img, v, t, base)
    return t


def delta_canopy(k, img, v, t, base):
    """A planar island across the entire crown, including long 3MF facets."""
    if k == "F36":
        profile = [(5.10, 0), (5.27, .43), (5.6, .605), (6.6, .666),
                   (7.06, .628), (7.42, .542), (7.78, .35), (7.96, 0)]
        bow, slant = 6.89, .57
    else:
        assert k == "F50"
        profile = [(5.01, 0), (5.36, .345), (5.91, .468), (6.43, .475),
                   (6.86, .44), (7.25, .34), (7.62, 0)]
        bow, slant = 6.78, .89
    # Reserve a separate strip above the swatches. Preserve all other UV seams.
    img.paste(img.crop((0, 0, 3072, 2844)).resize((3072, 2336)), (0, 0))
    field = t[:, :, 1].min(1) > .07
    t[field, :, 1] = 1 - (1 - t[field, :, 1]) * (2336 / 2844)
    x, y, z = v.transpose(2, 0, 1)
    xp, widths = np.array(profile).T
    patch = ((x.max(1) > xp[0] - .1) & (x.min(1) < xp[-1] + .1)
             & (y.max(1) > -1) & (y.min(1) < 1) & (z.mean(1) > .26))
    u, w = (x[patch] - 6) * 294 + 1536, 2598 - y[patch] * 172
    t[patch] = np.stack((u.clip(8, 3064), 3072 - w.clip(2352, 2844)), axis=2) / 3072
    w, u = np.mgrid[2340:2856, :3072] + .5
    x, y = (u - 1536) / 294 + 6, abs(w - 2598) / 172
    r = np.interp(x, xp, widths**2) - .65 * np.maximum(0, np.maximum(xp[0]-x, x-xp[-1]))
    edge = (r-y*y) / (2 * np.sqrt(np.maximum(r, 0)+.06))
    rib = abs(x - bow - slant*y*y)
    rgb = np.broadcast_to(np.array(base, float), (*x.shape, 3)).copy()
    gloss = 20*np.exp(-((y-.18)/.18)**2) - 22*y + 3*np.cos(5*x)
    rgb[edge > 0] = (gloss[..., None] + [47, 65, 78])[edge > 0]
    for width, color in [(.046, (33, 40, 49)), (.032, np.array(base)+14),
                         (.019, np.array(base)-6)]:
        distance = np.where(edge > 0, np.minimum(abs(edge), rib/.7), abs(edge))
        coverage = np.clip(.5 + (width-distance)*140, 0, 1)
        rgb += (color-rgb)*coverage[..., None]
    img.paste(Image.fromarray(rgb.astype("uint8")), (0, 2340))


def canopy(k, img, v, t, base):
    """Unroll the actual crown. Keep glazing and the gasket on one continuous UV island."""
    j20 = k == "F20A"
    start = 3.6 if j20 else 2.62
    # The forward corners of the ventral projection are clear of the canards.
    left, top, width, height = 2160, 961, 900, 310
    atlas = t * (3072, -3072) + (0, 3072)
    assert not np.any(
        (atlas[:, :, 0].max(1) > left - 4)
        & (atlas[:, :, 1].max(1) > top - 4)
        & (atlas[:, :, 1].min(1) < top + height + 4)
    )
    x, y, z = v.transpose(2, 0, 1)
    patch = ((x > start) & (x < start + 4.34) & (abs(y) < 0.97) & (z > 0.27)).all(1)
    u = (x[patch] - start) * 200 + left + 16
    w = top + height / 2 - 96 * np.arctan2(y[patch], z[patch] - 0.18)
    t[patch] = np.stack((u, 3072 - w), axis=2) / 3072

    # Sill sections in metres from the aircraft origin and radians from the crown.
    # Interpolate the squared angle for a rounded end at each windscreen.
    if j20:
        profile = [(4.22, 0), (4.36, .51), (4.63, .71), (5.15, .84),
                   (5.85, .94), (6.38, .98), (6.78, .93), (7.14, .67), (7.38, 0)]
        bow, slope = 6.03, .38
    else:
        profile = [(3.06, 0), (3.24, .56), (3.64, .79), (4.26, .88),
                   (4.95, .94), (5.48, .98), (5.92, .91), (6.24, .60), (6.43, 0)]
        bow, slope = 5.32, .26
    # Draw directly on the model's paint sheet. No overlapping transparent shell.
    a, x = np.mgrid[:height, :width] + .5
    x = start + (x - 16) / 200
    a = abs(a - height / 2) / 96
    xp, ap = np.array(profile).T
    limit = np.interp(x, xp, ap**2) - 3 * np.maximum(0, np.maximum(xp[0] - x, x - xp[-1]))
    edge = (limit - a**2) / (2 * np.sqrt(np.maximum(limit, 0) + .12))
    rib = abs(x - bow - slope * a**2)
    rgb = np.broadcast_to(np.array(base, float), (*x.shape, 3)).copy()
    tint = np.array([53, 69, 79]) if j20 else np.array([51, 70, 83])
    sheen = 19 * np.exp(-((a - .32) / .23) ** 2) - 19 * a + 4 * np.cos(5 * x)
    rgb[edge > 0] = (tint + sheen[:, :, None])[edge > 0]
    for bound, color in [(.071, (39, 48, 53)), (.049, np.array(base) + 18),
                         (.029, np.array(base) - 4)]:
        rgb[(abs(edge) < bound) | ((edge > 0) & (rib < bound * .64))] = color
    img.paste(Image.fromarray(rgb.astype("uint8")), (left, top))


def swatch(i):
    return np.array(
        [[(i + 0.4) / 12, 0.024], [(i + 0.6) / 12, 0.024], [(i + 0.5) / 12, 0.047]]
    )


def make(k):
    v, t, m, prop, images = orient(k)
    seed = int(hashlib.sha256(k.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", (3072, 3072), (87, 99, 104))
    if images:
        cols = sorted(set(m), key=lambda i: -int(np.sum(m == i)))
        if k == "FKJ2":
            cols = [1, 2, 3, 4, 5, 6, 7, 0]
        rectangles = []
        for j, i in enumerate(cols):
            ix = m == i
            if i not in images:
                t[ix] = swatch(0)
                continue
            if k == "FKJ2" and j < 3:
                x, y, w, h = [
                    (0, 0, 1536, 1536),
                    (1536, 0, 1536, 1536),
                    (0, 1536, 1536, 1320),
                ][j]
            elif k == "FKJ2":
                # Isolate the equipment and decal sheets from the fuselage.
                x, y, w, h = 1536 + (j-3)%2*768, 1536 + (j-3)//2*660, 768, 660
            elif not j:
                x, y, w, h = 0, 0, 2560, 2840
            else:
                x, y, w, h = 2560, (j - 1) * 240, 512, 240
            assert x + w <= 3072 and y + h <= 2870
            assert all(x+w<=l or x>=r or y+h<=top or y>=bottom
                       for l,top,r,bottom in rectangles), (k, i)
            rectangles.append((x, y, x+w, y+h))
            part = (
                Image.open(images[i])
                .convert("RGB")
                .resize((w - 8, h - 8), Image.Resampling.LANCZOS)
            )
            part = ImageEnhance.Color(part).enhance(0.87)
            part = part.filter(
                ImageFilter.UnsharpMask(radius=1.4, percent=52, threshold=3)
            )
            rgb = np.asarray(part, dtype="f")
            tint = {
                "F15D": (-9, -8, -5),
                "F16D": (-9, -6, -3),
                "FH6J": (-6, 1, 6),
                "F15B": (5, 4, 1),
                "F15T": (-4, 0, 2),
            }.get(k, (1, 2, 3))
            rgb = np.clip(rgb * 0.91 + tint + 6, 4, 247).astype("uint8")
            img.paste(
                Image.fromarray(np.pad(rgb, ((4, 4), (4, 4), (0, 0)), mode="edge")),
                (x, y),
            )
            a = t[ix]
            a -= np.floor(a.mean(1, keepdims=True))
            t[ix] = (
                np.clip(a, 0, 1) * (w - 8, h - 8) + (x + 4, 3072 - y - h + 4)
            ) / 3072
    else:
        t = project(k, img, v, m, rng)
    draw = ImageDraw.Draw(img)
    for j, c in enumerate(
        [
            "344953",
            "23323a",
            "4b5256",
            "796354",
            "429582",
            "923729",
            "6f8089",
            "64717b",
            "92a0aa",
            "b3b4ae",
            "41494f",
            "868c81",
        ]
    ):
        draw.rectangle((j * 256, 2870, (j + 1) * 256, 3071), "#" + c)
    a = np.array(img, "uint8")
    a = np.clip(
        a.astype("int16") + rng.normal(0, 1.35, (3072, 3072, 1)).astype("int16"), 0, 255
    ).astype("uint8")
    Image.fromarray(a).save(art / (k + "_paint.png"), compress_level=2)
    np.savez(out / (k + "-air.npz"), v=v.astype("f"), t=t.astype("f"), prop=prop)
    print(k, len(v), np.ptp(v, (0, 1)).round(2), flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:] or PLANES:
        make(k)
