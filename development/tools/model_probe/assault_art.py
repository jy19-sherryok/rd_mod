"""Private source atlases for the 96B and ZTL, projected marine paint for the untextured 05."""

from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from collections import defaultdict
import re
import numpy as np
from model_sources import CHI

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / "development/build/modeling/toolkit-workspace/imports/wz8"
root = CHI
out = ROOT / "development/build/modeling/armor/three"
out.mkdir(exist_ok=True)
files = {
    "Z96B": "ztz96b.zip",
    "ZTL11": "chinese-zlt-11.zip",
    "ZTD05": "odztd-05ag-aav-05.zip",
}


def archive(k):
    outer = src = ZipFile(root / files[k])
    while True:
        n = next((n for n in src.namelist() if n.endswith(".zip")), None)
        if not n:
            break
        src = ZipFile(BytesIO(src.read(n)))
    return outer, src


def obj(k):
    outer, src = archive(k)
    return [
        src.read(next(n for n in src.namelist() if n.endswith("." + ext)))
        for ext in ("obj", "mtl")
    ]


def read_obj(k):
    b, mtl = obj(k)
    maps = dict(
        re.findall(r"newmtl (\S+)[\s\S]*?map_Kd textures/(\S+)\.jpg", mtl.decode())
    )

    v = np.fromstring(b" ".join(re.findall(rb"^v (.*)", b, re.M)), sep=" ").reshape(
        -1, 3
    )
    t = np.fromstring(b" ".join(re.findall(rb"^vt (.*)", b, re.M)), sep=" ").reshape(
        -1, 2
    )
    for i, part in enumerate(b.split(b"\no ")[1:]):
        name = part.split(b"\n")[0].decode()[8:].rsplit("_", 1)[0]
        for m in part.split(b"usemtl ")[1:]:
            texture = maps[m.split(b"\n")[0].decode()]
            f = (
                np.fromstring(
                    b" ".join(re.findall(rb"^f (.*)", m, re.M)).replace(b"/", b" "),
                    sep=" ",
                    dtype=np.int32,
                ).reshape(-1, 3, 2)
                - 1
            )
            yield i, name, texture, v[f[:, :, 0]][:, :, [2, 0, 1]], t[f[:, :, 1]]


# Layout is in top-left pixel coordinates, with padding for mip filtering.
boxes = {
    "body": (0, 0, 2688, 2688),
    "turret": (0, 2688, 2688, 1344),
    "gun": (2688, 0, 1408, 704),
    "track": (2688, 704, 512, 3072),
    "axle": (3200, 704, 896, 896),
    "mg_qjc88_mount": (3200, 1600, 896, 448),
    "mg_qjc88": (3200, 2048, 896, 448),
    "mg_pkt": (3200, 2496, 896, 448),
    "mg_dshkm_ammo": (3200, 2944, 384, 384),
    "headlight_glass": (3584, 2944, 512, 384),
    "glass": (3200, 3328, 448, 448),
    "barrel": (3648, 3328, 448, 448),
    "net": (2688, 3776, 1408, 320),
}


def region(tex):
    for k in ("body", "turret", "gun"):
        if tex.startswith(("ztz_96b_" + k, "ztl_11_" + k)):
            return k
    for k in (
        "mg_qjc88_mount",
        "mg_qjc88",
        "mg_pkt",
        "mg_dshkm_ammo",
        "headlight_glass",
        "net",
    ):
        if tex.startswith(k):
            return k
    if "glass" in tex:
        return "glass"
    if "barrel" in tex:
        return "barrel"
    if tex.startswith("cn_ztz"):
        return "track"
    assert tex.startswith(("attch_", "radpanzer_"))
    return "axle"


def atlas_uv(r, t):
    x, y, w, h = boxes[r]
    if r == "track":
        t[:, :, 1] = (t[:, :, 1] + 9) / 16
    elif r == "barrel":
        t[:, :, 0] = (t[:, :, 0] + 2) / 6
        t[:, :, 1] += 1
    elif r == "net":
        t = (t + 9) / 18
    elif r == "glass":
        t = (t + 2) / 3
    else:
        t -= np.floor(t.mean(1, keepdims=True))
    assert t.min() > -0.02 and t.max() < 1.02, (r, t.min(), t.max())
    return (np.clip(t, 0, 1) * (w - 16, h - 16) + (x + 8, 4096 - y - h + 8)) / 4096


def source(k):
    from PIL import Image
    import cv2

    outer, src = archive(k)
    canvas = Image.new("RGB", (4096, 4096), (54, 58, 50))
    used = set()
    for i, n, tex, v, t in read_obj(k):
        r = region(tex)
        if r in used:
            continue
        used.add(r)
        x, y, w, h = boxes[r]
        w -= 16
        h -= 16
        original = "textures/" + tex + ".jpg"
        override = "textures/" + tex.split("_c_")[0] + "_c.png"
        payload = (
            outer.read(override) if override in outer.namelist() else src.read(original)
        )
        img = Image.open(BytesIO(payload)).convert("RGB")
        if r in ("track", "barrel", "glass"):
            a = np.array(img.resize((256, 160)))
            img = Image.fromarray(
                np.tile(
                    a, {"track": (16, 1, 1), "barrel": (1, 6, 1), "glass": (3, 3, 1)}[r]
                )
            )
        img = img.resize((w, h), Image.Resampling.LANCZOS)
        a = np.array(img, dtype="f")
        if r in ("body", "turret", "gun"):
            n = Image.open(
                BytesIO(src.read("textures/" + tex.split("_c_")[0] + "_n_n.jpg"))
            ).resize((w, h))
            normal = np.asarray(n, dtype="f") / 255 - 0.5
            relief = normal[:, :, 1] * 18 - normal[:, :, 0] * 12
            lum = a.mean(2)
            edge = a - cv2.GaussianBlur(a, (0, 0), 1.4)
            if k == "ZTL11":
                mask = np.clip((a[:, :, 1] - a[:, :, 2]) / 16, 0, 1) * np.clip(
                    (165 - lum) / 60, 0, 1
                )
                a += mask[:, :, None] * (14, 17, 21)
            else:
                a = a * (1.035, 1.025, 1.035)
            a += edge * 0.42 + relief[:, :, None] + 2
        if r == "net":
            a[:] = [47, 48, 43]
        if r.startswith("mg_qjc") and k == "Z96B":
            a = a.mean(2)[:, :, None] * (1.24, 1.12, 0.91)
        canvas.paste(
            Image.fromarray(
                np.pad(
                    np.clip(a, 4, 249).astype("uint8"),
                    ((8, 8), (8, 8), (0, 0)),
                    mode="edge",
                )
            ),
            (x, y),
        )
    canvas.save(ART / (k + "_paint.png"), compress_level=2)


def read05(b):
    v = np.fromstring(b" ".join(re.findall(rb"^v (.*)", b, re.M)), sep=" ").reshape(
        -1, 3
    )[:, [2, 0, 1]]
    materials = []
    ids = []
    faces = []
    for i, p in enumerate(b.split(b"\no ")[1:]):
        for m in p.split(b"usemtl ")[1:]:
            mat = m.split(b"\n")[0].decode()
            f = (
                np.fromstring(
                    re.sub(
                        rb"/[0-9]*/[0-9]+",
                        b"",
                        b" ".join(re.findall(rb"^f (.*)", m, re.M)),
                    ),
                    dtype=np.int32,
                    sep=" ",
                ).reshape(-1, 3)
                - 1
            )
            faces.append(f)
            ids.extend([i] * len(f))
            materials.extend([mat] * len(f))
    return v, np.vstack(faces), np.array(ids), np.array(materials)


def islands(v, f):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    a, b = f.ravel(), np.roll(f, 1, 1).ravel()
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(v), len(v)))
    n, index = connected_components(g, directed=False)
    return index[f[:, 0]]


def marine():
    from PIL import Image, ImageDraw
    import cv2

    rng = np.random.default_rng(705)
    img = Image.new("RGB", (4096, 4096), (62, 93, 107))
    draw = ImageDraw.Draw(img)
    palette = [
        (37, 69, 93),
        (42, 95, 132),
        (79, 125, 154),
        (138, 163, 172),
        (172, 186, 183),
        (60, 83, 77),
    ]
    # Layer clusters of square cells on each projection. Avoid repeating a single swatch.
    for w in [64, 32]:
        for i in range(550 if w == 64 else 1500):
            x, y = rng.integers(0, 4096 // w, 2) * w
            c = palette[rng.choice(6, p=[0.23, 0.29, 0.23, 0.11, 0.07, 0.07])]
            for j in range(rng.integers(3, 9)):
                draw.rectangle(
                    (x, y, x + w * rng.integers(1, 5), y + w * rng.integers(1, 3)),
                    fill=c,
                )
                x += w * rng.integers(-2, 3)
                y += w * rng.integers(-1, 2)
    for band in (0, 1440):
        for n in range(8):
            x = 520 + n * 378
            y = band + 795
            draw.line([(x, y), (x, y + 190)], (44, 67, 77), 4)
            draw.line([(x + 4, y), (x + 4, y + 190)], (113, 139, 145), 2)
            for p in (y + 14, y + 169):
                for a in (-12, 12):
                    draw.ellipse(
                        (x + a - 5, p - 5, x + a + 5, p + 5),
                        fill=(53, 69, 75),
                        outline=(138, 152, 151),
                        width=2,
                    )
        # A painted insignia sits directly on each turret flank.
        x = round(2048 + (-1 if band else 1) * (-1.6 - 1.2) * 426)
        y = band + round(1400 - 2.49 * 295)

        def star(r):
            return [
                (
                    x + r * (0.43 if i % 2 else 1) * np.sin(i * np.pi / 5),
                    y - r * (0.43 if i % 2 else 1) * np.cos(i * np.pi / 5),
                )
                for i in range(10)
            ]

        draw.polygon(star(71), (210, 169, 65))
        draw.polygon(star(60), (166, 43, 31))
    a = np.asarray(img, dtype="f").copy()
    noise = rng.standard_normal((4096, 4096), dtype="f") * 3
    noise += (
        cv2.resize(
            rng.standard_normal((260, 100), dtype="f"),
            (4096, 4096),
            interpolation=cv2.INTER_CUBIC,
        )
        * 3.4
    )
    for y in (0, 1440):
        a[y + 885 : y + 1410] *= np.linspace(1, 0.55, 525)[:, None, None]
    colors = [
        (43, 47, 47),
        (56, 60, 62),
        (38, 51, 57),
        (95, 39, 29),
        (167, 167, 150),
        (174, 105, 34),
        (63, 73, 72),
        (56, 83, 92),
    ]
    for j, c in enumerate(colors):
        a[3910:, j * 512 : (j + 1) * 512] = c
    Image.fromarray(np.clip(a + noise[:, :, None], 5, 246).astype("uint8")).save(
        ART / "ZTD05_paint.png", compress_level=2
    )


def marine_uv(tri, materials):
    a, b, c = tri.transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    axis = np.abs(normals).argmax(1)
    x, y, z = tri.transpose(2, 0, 1)
    right = normals[:, 1] < 0
    u = 2048 + (x - 1.2) * np.where(right[:, None], 426, -426)
    v = 1400 - z * 295 + np.where(right[:, None], 0, 1440)
    top = axis == 2
    u[top] = 2048 + (x[top] - 1.2) * 426
    v[top] = 3390 + y[top] * 286
    front = axis == 0
    u[front] = 2048 + y[front] * 426
    v[front] = 1400 - z[front] * 295
    for j, mat in enumerate(
        (
            "橡胶",
            "履带",
            "玻璃窗口",
            "自发光红",
            "自发光白",
            "自发光橙",
            "金属色",
            "透明玻璃",
        )
    ):
        idx = np.char.startswith(materials, mat)
        u[idx] = 256 + j * 512 + x[idx] * 36
        v[idx] = 3940 + z[idx] * 27
    return np.stack([u, 4096 - v], axis=2) / 4096


def orient_shells(v, f):
    # Propagate winding through shared edges before testing signed volume.
    edges = defaultdict(list)
    for i, (a, b, c) in enumerate(f):
        for p, q in ((a, b), (b, c), (c, a)):
            edges[min(p, q), max(p, q)].append((i, p < q))
    links = defaultdict(list)
    for pair in edges.values():
        if len(pair) == 2:
            (i, a), (j, b) = pair
            links[i].append((j, a == b))
            links[j].append((i, a == b))
    seen = {}
    for i in range(len(f)):
        if i in seen:
            continue
        seen[i] = False
        group = [i]
        for a in group:
            for b, diff in links[a]:
                if b not in seen:
                    seen[b] = seen[a] ^ diff
                    group.append(b)
        ix = [j for j in group if seen[j]]
        f[ix] = f[ix, ::-1]
        tri = v[f[group]]
        tri -= tri.mean((0, 1))
        a, b, c = tri.transpose(1, 0, 2)
        if np.sum(a * np.cross(b, c)) < -1e-10:
            f[group] = f[group, ::-1]
    return f


def split05():
    v, f, ids, mat = read05(obj("ZTD05")[0])
    # Mirrored launcher housings have negative signed volume on both sides.
    for i in (1, 2, 5, 8, 9, 12, 23, 35, 48):
        f[ids == i] = orient_shells(v, f[ids == i])
    tri = v[f]
    mat[np.isin(ids, [40, 41, 42, 44, 46]) & (mat == "车身.004")] = "金属色.005"
    idx = ids == 0
    island = islands(v, f[idx])
    assembly = np.full(len(ids), "Chassis", dtype="<U30")
    assembly[(ids > 0) & (ids < 15)] = "TurretTrim"
    assembly[(ids >= 15) & (ids <= 63)] = "Tourelle_01"
    assembly[np.isin(ids, [15, 36, 60])] = "Canon_01"
    assembly[(ids >= 37) & (ids <= 47)] = "Tourelle_02"
    assembly[np.isin(ids, [39, 40, 41, 42, 44, 46])] = "Canon_02"
    assembly[ids == 47] = "Feed"
    # Track plates form individual islands. The twelve road wheels are connected
    # hubs with independent rubber rings. Keep left and right axle offsets.
    whole = np.where(idx)[0]
    p = tri[idx].mean(1)
    for s, side in [(1, "G"), (-1, "D")]:
        wheels = []
        for i in np.flatnonzero(np.bincount(island) == 2940):
            w = tri[whole[island == i]].reshape(-1, 3)
            center = (w.min(0) + w.max(0)) * 0.5
            if center[1] * s > 0:
                wheels.append(center)
        assert len(wheels) == 6
        side_ids = s * p[:, 1] > 0
        assembly[whole[side_ids & (mat[idx] == "履带.002")]] = (
            "Chenille_" + ("Gauche" if s > 0 else "Droite") + "_01"
        )
        for j, center in enumerate(sorted(wheels, key=lambda c: -c[0]), 1):
            near = (
                side_ids
                & (np.abs(p[:, 1] - center[1]) < 0.24)
                & (np.linalg.norm((p - center)[:, [0, 2]], axis=1) < 0.351)
            )
            components, counts = np.unique(island[near], return_counts=True)
            keep = components[counts > 0.82 * np.bincount(island)[components]]
            mask = np.isin(island, keep) & (mat[idx] != "履带.002")
            assembly[whole[mask]] = "Roue_" + side + str(j)
        assembly[
            whole[
                side_ids
                & (p[:, 2] < 1.06)
                & (np.abs(p[:, 1]) > 1.02)
                & (assembly[idx] == "Chassis")
            ]
        ] = "Drive_" + side
    uv = marine_uv(tri, mat)
    return tri, uv, assembly


if __name__ == "__main__":
    for k in ("Z96B", "ZTL11"):
        source(k)
    marine()
    v, t, g = split05()
    np.savez(out / "marine.npz", v=v, t=t, g=g)
    print(np.unique(g, return_counts=True))
