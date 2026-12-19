"""CN008 long-wheelbase truck. Keep the original roof hatch on the logistics vehicle."""

from squad_body import shells, out, atlas
from squad_views import sheet
from pathlib import Path
from PIL import Image
import numpy as np, json

M = (21.603 / (387 * 0.0254) + 8.023 / (144 * 0.0254)) / 2
scale = M * 5.80 / 5525.33


def world(v):
    return (np.asarray(v) - [-800, 1850, -499.864])[..., [1, 0, 2]] * [
        -scale,
        scale,
        scale,
    ]


# Pixels per elevation. UVs use millimetres from CN008, not normalised
# chassis coordinates, so seams align on the doors and wheel centres.
PANELS = [
    (0, 0, 1536, 704, -800, 4800, -550, 2000),
    (0, 704, 1536, 704, -800, 4800, -1350, 1350),
    (0, 1408, 704, 640, -1350, 1350, -550, 2000),
    (704, 1408, 704, 640, -1350, 1350, -550, 2000),
]


def projection(v, f, normal, material, part, piv):
    t = v[f].astype(float)
    t[:, :, 0] += 800
    plane = np.argmax(abs(normal), axis=1)
    xy = np.empty((*f.shape, 2))
    for side, axes in enumerate(((1, 2), (1, 0), (0, 2), (0, 2))):
        # world X corresponds to source -Y, world Y to source X.
        use = (plane == (1, 2, 0, 0)[side]) & (material == 0)
        if side >= 2:
            use &= (t[:, :, 1].mean(1) > 1850) == (side == 3)
        x, y, w, h, u0, u1, v0, v1 = PANELS[side]
        a, b = t[use][:, :, axes].transpose(2, 0, 1)
        xy[use, :, 0] = x + 6 + (w - 12) * (a - u0) / (u1 - u0)
        xy[use, :, 1] = y + 6 + (h - 12) * (v1 - b) / (v1 - v0)
    for name, pos in piv.items():
        if not name.startswith("Roue_"):
            continue
        use = part == name
        xy[use, :, 0] = 1792 + (t[use, :, 1] - (1850 - pos[0] / scale)) * 0.49
        xy[use, :, 1] = 256 - t[use, :, 2] * 0.49
    glass = material == 2
    side = (abs(t[glass, :, 0].mean(1)) > 1000)[:, None]
    xy[glass, :, 0] = 1792 + np.where(
        side, (t[glass, :, 1] - 1950) * 0.23, t[glass, :, 0] * 0.244
    )
    xy[glass, :, 1] = 768 - (t[glass, :, 2] - 1100) * 1.22
    for j in (1, 4, 5, 6):
        use = material == j
        xy[use, :, 0] = 1792 + (t[use, :, 1] - 1850) * 0.082 + t[use, :, 0] * 0.016
        xy[use, :, 1] = {1: 1290, 4: 1660, 5: 1290, 6: 1900}[j] - (
            t[use, :, 2] - 780
        ) * 0.16
    assert (xy[glass, :, 1] > 512).all() and (xy[glass, :, 1] < 1024).all()
    assert np.isfinite(xy).all() and xy.min() >= 0 and xy.max() < 2048
    return xy / [2048, -2048] + [0, 1]


def paint(i):
    from PIL import ImageDraw
    from scipy.ndimage import gaussian_filter

    rng = np.random.default_rng(880 + i)
    tex = Image.new("RGB", (2048, 2048), (49, 53, 45))
    # Related, distinct palettes for the armed truck and the darker supply body.
    palette = np.array([(51, 61, 50), (78, 92, 69), (106, 115, 75), (153, 134, 93)])
    if i:
        palette = np.array([(44, 56, 47), (66, 81, 60), (88, 101, 74), (124, 119, 82)])
    for panel, (x, y, w, h, a, b, c, d) in enumerate(PANELS):
        yy, xx = np.indices((h, w))
        u, z = a + (xx - 6) * (b - a) / (w - 12), d - (yy - 6) * (d - c) / (h - 12)
        cells = gaussian_filter(rng.normal(size=(h // 24 + 2, w // 24 + 2)), 1.42)
        cells = (cells - cells.mean()) / cells.std()
        code = np.digitize(cells[yy // 24, xx // 24], [-0.82, 0.47, 1.38])
        color = palette[code].astype(float)
        if panel != 1:
            mud = np.clip((520 - z + rng.normal(0, 96, z.shape)) / 460, 0, 1)
            color += (np.array([113, 92, 72]) - color) * (mud * 0.61)[:, :, None]
            color -= (np.exp(-abs(z - 852) / 38) * 19)[:, :, None]
        else:
            color += 7
        tile = Image.fromarray(color.clip(0, 255).astype("uint8"))
        brush = ImageDraw.Draw(tile, "RGBA")

        def point(r, t):
            return (
                round(6 + (w - 12) * (r - a) / (b - a)),
                round(6 + (h - 12) * (d - t) / (d - c)),
            )

        def seam(points, width=3):
            p = [point(*q) for q in points]
            brush.line([(r + 2, t + 2) for r, t in p], (181, 178, 148, 140), width)
            brush.line(p, (21, 25, 23, 215), width)

        def plate(left, bottom, right, top):
            seam(
                [
                    (left, bottom),
                    (right, bottom),
                    (right, top),
                    (left, top),
                    (left, bottom),
                ]
            )
            for r in (left + 36, right - 36):
                for t in (bottom + 33, top - 33):
                    dot = point(r, t)
                    brush.ellipse(
                        (dot[0] - 2, dot[1] - 2, dot[0] + 2, dot[1] + 2),
                        (176, 171, 145, 180),
                        (37, 39, 33, 230),
                    )

        if panel == 0:
            for left, right in [(814, 1880), (1920, 3085)]:
                plate(left, 254, right, 1326)
                for t in (370, 766):
                    brush.rectangle(
                        [point(left - 24, t + 25), point(left + 72, t - 24)],
                        (47, 52, 43, 244),
                    )
            plate(3240, 732, 4470, 1290)
            plate(3550, 844, 4220, 1198)
            for z0 in range(895, 1180, 50):
                seam([(3628, z0), (4140, z0)], 5)
            seam([(430, 180), (3330, 180)], 6)
            for r in range(900, 3290, 155):
                seam([(r, 205), (r, 239)], 2)
            star = [
                point(
                    1370 + 174 * rad * np.sin(t * np.pi / 5),
                    614 + 174 * rad * np.cos(t * np.pi / 5),
                )
                for t, rad in enumerate([1, 0.43] * 5)
            ]
            brush.polygon(star, (151, 54, 38, 235), (201, 169, 91, 220), 2)
        elif panel == 1:
            plate(-354, -710, 508, 710)
            for r in range(-196, 210, 56):
                seam([(r, -460), (r, 460)], 6)
            for t in (-675, 675):
                plate(3220, t - 296, 4335, t + 296)
        elif panel == 2:
            for r in range(-575, 600, 86):
                seam([(r, 390), (r, 703)], 12)
        else:
            for r in (-720, 12):
                plate(r, 208, r + 705, 1305)
                plate(r + 100, 866, r + 611, 1199)
                seam([(r + 277, 666), (r + 464, 666)], 9)
        tex.paste(tile, (x, y))

    yy, xx = np.indices((512, 512))
    radius = np.hypot(xx - 256, yy - 256)
    theta = np.arctan2(yy - 256, xx - 256)
    tyre = np.select(
        [radius < 78, radius < 121, radius < 137, radius < 144, radius < 204],
        [62, 80, 44, 100, 42],
        default=39,
    ).astype(float)
    tyre += 9 * np.cos(radius * 0.36) + (radius > 193) * 12 * np.cos(
        theta * 68 + radius * 0.13
    )
    tyre -= 36 * (np.hypot(radius - 95, np.sin(theta * 5) * 20) < 9)
    rim = np.where((radius < 144)[:, :, None], [1.0, 1.07, 0.83], [1.04, 0.98, 0.91])
    tex.paste(
        Image.fromarray((tyre[:, :, None] * rim).clip(10, 150).astype("uint8")),
        (1536, 0),
    )
    reflection = 32 * np.exp(-(((yy - 205 + xx * 0.16) / 42) ** 2)) + 32 * (
        1 - yy / 512
    )
    glass = reflection[:, :, None] + np.array([33, 48, 57])
    tex.paste(Image.fromarray(glass.astype("uint8")), (1536, 512))
    tex.paste((195, 183, 139), (1536, 1536, 2048, 1792))
    tex.paste((143, 55, 40), (1536, 1792, 2048, 2048))
    noise = rng.normal(size=(2048, 2048)).astype("f")
    patina = (
        noise * 5 + gaussian_filter(noise, 4) * 53 + gaussian_filter(noise, 18) * 220
    )
    patina += (noise > 2.45) * 23 - (noise < -2.35) * 26
    return Image.fromarray(
        (np.asarray(tex) + patina[:, :, None]).clip(9, 238).astype("uint8")
    )


def prepare():
    data = np.load(out / "CN008.npz")
    v = data["v"]
    f = data["f"]
    m = data["part"]
    group = np.full(len(v), "Chassis", dtype="U16")
    piv = {}
    for ix in shells(v, f):
        lo = v[ix].min(0)
        hi = v[ix].max(0)
        cen = (lo + hi) / 2
        if lo[2] > 1430 and abs(cen[0] + 800) < 390 and 890 < cen[1] < 2340:
            group[ix] = "Canon_01" if lo[2] > 1650 else "Tourelle_01"
        elif lo[2] > 1380 and abs(cen[0] + 800) < 120 and hi[2] > 1600:
            group[ix] = "Tourelle_01"
        elif lo[2] < -400 and len(ix) > 2000:
            name = (
                "Roue_"
                + ("G" if cen[0] > -800 else "D")
                + ("1" if cen[1] < 1850 else "2")
            )
            group[ix] = name
            piv[name] = world(cen).tolist()
    assert len(piv) == 4
    piv["Tourelle_01"] = world([-800, 1829, 1450]).tolist()
    piv["Canon_01"] = world([-800, 1720, 1778]).tolist()
    piv["Fx_Tourelle1_Tir_01"] = world([-800, 892, 1780]).tolist()
    part = group[f[:, 0]]
    coords = world(v)
    t = coords[f]
    a, b, c = t.transpose(1, 0, 2)
    norm = np.cross(b - a, c - a)
    keep = np.linalg.norm(norm, axis=1) > 1.0e-8
    center = v[f].mean(1)
    _, ids = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    _, ind = np.unique(np.sort(ids.ravel()[f], axis=1), axis=0, return_index=True)
    keep &= np.isin(np.arange(len(f)), ind)
    # Two flat source colours. Box project worn painted steel, glass and tyres.
    material = np.where(m == 2, 1, 0)
    material[(center[:, 2] < 150) & (norm[:, 2] < 0)] = 1
    material[m == 4] = 2
    material[np.char.startswith(part, "Roue_")] = 3
    material[
        (center[:, 1] < -545)
        & (center[:, 2] > 510)
        & (center[:, 2] < 670)
        & (abs(center[:, 0] + 800) > 620)
    ] = 4
    material[part == "Canon_01"] = 5
    material[
        (center[:, 1] > 4570)
        & (center[:, 2] > 260)
        & (center[:, 2] < 520)
        & (abs(center[:, 0] + 800) > 980)
        & (np.ptp(t, axis=1).max(1) < 0.32)
    ] = 6
    part[(part == "Chassis") & (center[:, 1] < 0)] = "Bumper"
    part[(part == "Bumper") & (center[:, 0] < -800)] = "LeftLight"
    part[(part == "Chassis") & (center[:, 1] > 2400)] = "Back"
    part[(part == "Chassis") & (center[:, 0] < -800)] = "LeftCab"
    uv = projection(v, f, norm, material, part, piv)
    for i, key in enumerate(("MSAPC", "MSLOG")):
        tex = paint(i)
        tex.save(out / (key + ".png"))
        tex.save(atlas / (key + "_paint.png"))
        good = keep.copy()
        if i:
            good &= ~np.isin(part, ["Canon_01", "Tourelle_01"])
        names = sorted(set(part[good]))
        result = {}
        for name in names:
            ix = np.where(good & (part == name))[0]
            points, ff = np.unique(
                coords[f[ix]].reshape(-1, 3).round(6), axis=0, return_inverse=True
            )
            result[name + "_v"] = points
            result[name + "_f"] = ff.reshape(-1, 3)
            result[name + "_uv"] = uv[ix]
        path = Path("development/build/modeling/chi-parts") / (
            "road13M.npz" if i else "road8.npz"
        )
        np.savez(path, meta=json.dumps(dict(names=names, pivots=piv)), **result)
        vv, ff = np.unique(f[good], return_inverse=True)
        np.savez(out / (key + ".npz"), v=coords[vv], f=ff.reshape(-1, 3), uv=uv[good])
    sheet(["MSAPC", "MSLOG"], "", "trucks.jpg", 430, 240, 2)


if __name__ == "__main__":
    prepare()
