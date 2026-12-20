"""Isolated diffuse maps. Keep usable per-corner UVs. Allocate a separate projection for bare prints."""

import json
import hashlib
import numpy as np
from batch46_source import source, ART, OUT
from PIL import Image
import cv2


def photo_rows(k):
    f = OUT / k / "mats.json"
    if not f.exists():
        return {}
    rows = json.loads(f.read_text(encoding="utf8"))
    res = {}
    for i, (_, _, file) in enumerate(rows):
        if k in ("HQ9", "CH901"):
            file = next((OUT / k).glob("texture_diffuse*.png")).name
        if k == "CJ100":
            file = str(next(source(k).parent.glob("*_baking.png")))
        if file and (OUT / k / file).is_file():
            res[i] = OUT / k / file
    return res


def condition(im, key, boost):
    rgb = np.asarray(im.convert("RGB")).astype("f")
    lum = rgb @ np.array([0.274, 0.56, 0.166], dtype="f")
    q = np.percentile(lum, [10, 65, 92])
    if q[1] > 18 and boost:
        target = 137 if key.startswith("D05") else 81 if key.startswith(("Z19", "Z21")) else 97
        rgb *= np.clip(target / q[1], 0.67, 1.44)
    gray = rgb.mean(2, keepdims=True)
    sat = 0.65 if key.startswith(("D05", "S300", "S400")) else 0.82
    rgb = gray + sat * (rgb - gray)
    if key in ("Z20F", "Z18F", "ORCAVT"):
        naval = np.minimum(gray * 1.47 + 11, 206) * [0.89, 0.98, 1.03]
        rgb = np.where((rgb[:, :, 0:1] > 1.55 * gray), rgb, 0.22 * rgb + 0.78 * naval)
    if key in ("HQ9B", "S400C", "ZSL92B", "Z92FS"):
        rgb = rgb * np.array([1.03, 1.0, 0.92]) + [3, 4, 1]
    if key in ("HQ9", "S300C", "C625"):
        rgb = rgb * np.array([0.95, 1.02, 0.95])
    if key in ("Z19H", "Z21H"):
        r = rgb.mean(2, keepdims=True)
        rgb = 0.18 * rgb + 0.82 * np.minimum(r * 1.16, 148) * np.asarray(
            [0.89, 1.0, 0.94] if key == "Z19H" else [0.94, 1.05, 0.82]
        )
    if key == "HQ9B":
        blue = rgb[:, :, 2] > rgb[:, :, 0] * 1.08
        rgb[blue] = rgb[blue].mean(1)[:, None] * [0.89, 1.01, 0.81]
    if key in ("HQ9","HQ9B","ZBD03","DF17"):
        # Retain the source markings, compress only the bright chalk tones.
        rgb -= np.maximum(0, rgb.mean(2, keepdims=True)-113)*.54
    if key in ("AFT09","HQ17","HQ17A","CHV","HQ7B","SX2190","DF17"):
        y = rgb.mean(2, keepdims=True)
        weight = np.clip((y-32)/29,0,1)*np.clip((166-y)/40,0,1)
        weight *= .66 if key in ("CHV","HQ17A") else .31
        rgb += (y*[.95,1.056,.72]-rgb)*weight
        rgb += (rgb - cv2.GaussianBlur(rgb,(0,0),4.0))*.21
    return np.clip(5 + rgb * 0.92 + (rgb - cv2.GaussianBlur(rgb, (0, 0), 1.1)) * 0.48, 5, 238).astype("uint8")


def bare(key, kind, n, rng):
    # Per-unit scale and palette. Sheet lines, directional wear and highlights
    # use the same coordinates as the silhouette rather than a second surface.
    if kind == "sea":
        colors = [[137, 151, 156], [143, 155, 161], [132, 146, 155], [148, 159, 163]]
    elif key.startswith("ZBD05"):
        colors = [[72, 96, 113], [104, 132, 147], [127, 148, 150], [54, 77, 98]]
    elif "AG600" in key:
        colors = [[190, 191, 181], [195, 197, 189], [201, 202, 195], [186, 190, 187]]
    elif kind == "air" or key in ("Z20F", "Z18F", "ORCAVT"):
        colors = [[133, 146, 151], [144, 156, 160], [152, 161, 161], [130, 142, 146]]
    elif kind == "heli":
        colors = [[50, 60, 56], [56, 65, 60], [54, 62, 60], [62, 70, 66]]
    elif key in ("ZFPV100", "CH901"):
        colors = [[83, 90, 87], [88, 90, 85], [91, 93, 90], [73, 83, 79]]
    else:
        colors = [[73, 85, 64], [82, 93, 73], [105, 108, 84], [56, 68, 55]]
    if key.endswith("A") and kind == "land":
        colors = [(np.asarray(c) * [0.91, 0.99, 1.04]).astype(int) for c in colors]
    base = np.zeros((n, n, 3), "f")
    for grid, gain in [(16, 0.26), (29, 0.43), (54, 0.31)]:
        z = cv2.resize(rng.random((grid, grid)), (n, n), interpolation=cv2.INTER_NEAREST)
        base += gain * np.array(colors)[np.minimum((4 * z).astype(int), 3)]
    for grid, amp in [(18, 3), (89, 2), (360, 2), (n, 2.5)]:
        base += cv2.resize(rng.normal(0, amp, (grid, grid)).astype("f"), (n, n))[:, :, None]
    if kind in ("air", "sea"):
        for x in range(n // 22, n, n // 11):
            base[x] -= 19
            base[x + 1] += 6
            base[:, x] -= 13
            base[:, x + 1] += 6
            base[x - 2, ::8] -= 15
            base[::8, x - 2] -= 13
    else:
        for i in range(280):
            x, y = rng.integers(0, n - 3, 2)
            base[y : y + 1, x : x + rng.integers(1, 9)] += rng.uniform(-22, 26)
    base[:16] = base[16]
    for j, c in enumerate(
        [
            (32, 34, 32),
            (55, 61, 58),
            (40, 53, 62),
            (71, 79, 81),
            (174, 179, 164),
            (151, 53, 42),
            (167, 137, 69),
            (82, 89, 95),
            (128, 135, 136),
            (203, 199, 183),
            (98, 108, 114),
            (43, 73, 86),
        ]
    ):
        base[:15, j * 16 : j * 16 + 16] = c
    return np.clip(base, 4, 230).astype("uint8")


def atlas(key, k, v, t, m, kind, parts):
    from batch48_paint import paint, rims, RIMS, UNITS
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "big"))
    if key in ("AG600", "KJ600"):
        from batch48_air import air_sheet, aircraft_uv
        Image.fromarray(air_sheet(key, rng)).save(ART / (key + "_paint.png"))
        return aircraft_uv(key, v, parts)
    res = 1024 if key in ("ZFPV100", "CH901") or key.startswith("LG") else 2048
    out = bare(key, kind, res, rng)
    sources = photo_rows(k)
    if k == "D052C":
        # SketchUp returns pixel UVs relative to the texture dimensions.
        for i in np.unique(m):
            if i in sources:
                uv = t[m == i]
                if abs(uv).max() > 8:
                    t[m == i] /= np.asarray(Image.open(sources[i]).size)
    ids = [i for i in sources if (m == i).any() and np.ptp(t[m == i]) > 0.002]
    areas = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
    ids.sort(key=lambda x: -float(areas[m == x].sum()))
    if not ids:
        side = res
    elif len(ids) == 1 and np.all(m == ids[0]) and key not in RIMS | {"AFT10","C625"}:
        side = 0
    else:
        side = res // 2
    if side:
        out[:side, :side] = bare(key, kind, side, rng)
    xyz = (v - v.min((0, 1))) / np.maximum(np.ptp(v, axis=(0, 1)), 1e-6)
    a, b, c = v.transpose(1, 0, 2)
    norm = np.cross(b - a, c - a)
    norm /= np.maximum(np.linalg.norm(norm, axis=1)[:, None], 1e-10)
    vert = abs(norm[:, 2]) > 0.62
    front = abs(norm[:, 0]) > abs(norm[:, 1])
    uv = np.stack(
        (
            np.where((front & ~vert)[:, None], xyz[:, :, 1], xyz[:, :, 0]),
            np.where(vert[:, None], xyz[:, :, 1], xyz[:, :, 2]),
        ),
        axis=2,
    )
    uv[:, :, 0] = 0.01 + 0.98 * uv[:, :, 0]
    uv[:, :, 1] = 0.01 + 0.95 * uv[:, :, 1]
    uv[:] = uv * side / res + [0, 1 - side / res]
    x, y, z = xyz.mean(1).T

    def ink(sel, i):
        uv[sel] = [(i * 16 + 8) / res, 1 - 7.5 / res]

    if kind == "sea":
        ink((norm[:, 2] > 0.74) & (z < 0.52), 7)
        ink(parts == "radar", 3)
        ink(
            (abs(norm[:, 2]) < 0.22)
            & (z > 0.37)
            & (z < 0.401)
            & (x > 0.50)
            & (x < 0.67)
            & (np.ptp(xyz[:, :, 2], axis=1) < 0.044),
            2,
        )
    if kind == "land":
        ink((z < 0.19) & (abs(y - 0.5) > 0.25), 0)
        ink((z < 0.29) & (abs(y - 0.5) > 0.29) & (norm[:, 2] < 0.2), 1)
        ink((z > 0.2) & (z < 0.46) & (abs(y - 0.5) > 0.38) & (norm[:, 2] < -0.25), 1)
        if key.startswith("CJ") or key == "HQ12":
            ink((x > 0.83) & (z > 0.5) & (z < 0.78) & (abs(norm[:, 2]) < 0.52), 2)
    if kind == "air":
        ink(np.char.startswith(parts, "Prop"), 0)
        if key.startswith("LG"):
            ink(z < 0.32, 0)
            ink(z >= 0.32, 8)
        elif key == "AG600":
            ink((z < 0.34) | (z > 0.77), 5)
            ink((z > 0.346) & (z < 0.385), 6)
            ink((x > 0.85) & (z > 0.415) & (z < 0.5) & (abs(y - 0.5) < 0.07), 2)
        elif OUT.name != "chi47":
            ink((x > 0.81) & (z > 0.33) & (z < 0.47) & (abs(y - 0.5) < 0.083), 2)
            ink((z > 0.77) & (x > 0.26) & (x < 0.68) & (norm[:, 2] > 0.2), 7)
    if key == "ZFPV100":
        ink(np.char.startswith(parts, "Prop"), 0)
        ink(z < 0.45, 1)
        ink((z > 0.55) & (z < 0.66), 4)
    if kind == "land" and side:
        if key in UNITS:
            paint(key, out, v, norm, m, parts, uv, side, rng)
    if len(ids) == 1 and side == 0:
        slots = [(0, 0, res)]
    else:
        half = res // 2
        slots = [(half, 0, half), (0, half, half)]
        n = max(1, int(np.ceil(np.sqrt(len(ids) - 2)))) if len(ids) > 2 else 1
        slots.extend(
            [(half + (i % n) * (half // n), half + (i // n) * (half // n), half // n) for i in range(n * n)]
        )
    for j, (i, (x0, y0, n)) in enumerate(zip(ids, slots)):
        sel = m == i
        src = Image.open(sources[i])
        data = condition(src.convert("RGB").resize((n - 8, n - 8), Image.Resampling.LANCZOS), key, j < 2)
        # Hold the original seams, lettering and surface relief. Move the
        # transferred assembly's paint into the same colour range as the hull.
        if (key == "PLL09" and i > 0) or (key == "ZBD86A" and i >= 12) or key == "PPZ10":
            from batch48_paint import palette
            color = data.astype("f")
            lum = color.mean(2)
            painted = (lum > 29) & (lum < 156) & (color[:,:,0] < color[:,:,1] * 1.38)
            match = np.asarray(palette(key), "f")[np.digitize(lum, [48,79,110])]
            data[painted] = np.clip(.59*color[painted] + .41*match[painted], 5, 220)
        out[y0 : y0 + n, x0 : x0 + n] = cv2.copyMakeBorder(data, 4, 4, 4, 4, cv2.BORDER_WRAP)
        a = t[sel]
        a = a - np.floor(a.mean(1, keepdims=True))
        if key in ("AFT10","C625"):
            # Source sheets include almost constant olive areas. Replace
            # only these, keeping the original running gear, optics & decals.
            center = (a.mean(1) % 1) * len(data)
            rgb = data[(len(data)-1-center[:,1].astype(int)),center[:,0].astype(int)].astype("f")
            replace = (rgb[:,1]>rgb[:,2]+8)&(rgb[:,1]>=rgb[:,0])&(rgb[:,1]>58)&(rgb[:,1]<132)
            sel[sel] = ~replace
            a = a[~replace]
        # Clamp isolated wrap seams into a padded copy of this tile.
        uv[sel] = np.clip(a, -3 / (n - 8), 1 + 3 / (n - 8)) * ((n - 8) / res) + [
            (x0 + 4) / res,
            1 - (y0 + n - 4) / res,
        ]
    if kind == "land":
        rims(key, out, v, parts, uv, side)
    if kind == "sea":
        from batch48_ship import SHIPS, chart
        if key in SHIPS:
            out, uv = chart(key, v, uv, out, rng)
    out[-1, -1] = rng.integers(0, 255, 3)
    Image.fromarray(out).save(ART / (key + "_paint.png"), compress_level=4)
    return uv.astype("f")
