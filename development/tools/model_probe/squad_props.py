"""Build static low-poly infantry props in local metres, muzzle towards positive X."""

from pathlib import Path
import io, json, zipfile
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
import fast_simplification
from PIL import Image
from math import pi
from model_sources import SOLDIER

OUT = Path("development/build/modeling/people/local")
SOURCE = SOLDIER / "out source weapons"
# Raw long axis, muzzle sign, displayed length and grip position from butt.
RAW = {
    "191": (1, -1, 0.90, 0.345),
    "192": (0, 1, 0.79, 0.38),
    "191U": (1, -1, 1.04, 0.32),
    "202": (1, 1, 1.28, 0.32),
    "171": (1, 1, 0.65, 0.40),
    "89J": (0, 1, 1.64, 0.13),
    "87": (1, -1, 1.04, 0.39),
    "69": (0, -1, 1.40, 0.46),
    "89": (1, -1, 0.89, 0.69),
    "95": (0, 1, 0.75, 0.48),
    "201B": (1, 1, 1.10, 0.34),
}
DARK = (42, 47, 47)
STEEL = (64, 70, 68)
OLIVE = (91, 99, 62)
RUBBER = (28, 31, 32)


def clean(v, f):
    fv = v[f]
    ok = (
        np.linalg.norm(np.cross(fv[:, 1] - fv[:, 0], fv[:, 2] - fv[:, 0]), axis=1)
        > 1.0e-10
    )
    f = f[ok]
    f = f[np.unique(np.sort(f, axis=1), axis=0, return_index=True)[1]]
    used, indices = np.unique(f, return_inverse=True)
    return v[used], indices.reshape(-1, 3)


def decimate(v, f, budget):
    points, order = np.unique(v.round(6), axis=0, return_inverse=True)
    points, tri = clean(points, order.ravel()[f])
    if len(tri) > budget:
        points, tri = fast_simplification.simplify(
            points, tri.astype(np.int32), target_count=budget, agg=6
        )
    return clean(points, tri)


def boxes(name):
    # Read the pack's geometry, not the independent animation scene with hands.
    with zipfile.ZipFile(next(SOURCE.glob("Suffuse*.zip"))) as z:
        j = json.loads(z.read("assets/suffuse/geo_models/gun/" + name + "_geo.json"))[
            "minecraft:geometry"
        ][0]
        pic = Image.open(
            io.BytesIO(z.read("assets/suffuse/textures/gun/uv/" + name + ".png"))
        ).convert("RGB")

    def rot(obj):
        m = np.eye(4)
        if "rotation" in obj:
            m[:3, :3] = Rotation.from_euler(
                "xyz", np.array(obj["rotation"]) * [-1, 1, -1], degrees=True
            ).as_matrix()
            p = np.array(obj["pivot"])
            m[:3, 3] = p - m[:3, :3] @ p
        return m

    b = {o["name"]: o for o in j["bones"]}

    def pose(k):
        return pose(b[k].get("parent")) @ rot(b[k]) if k else np.eye(4)

    def omit(k):
        return bool(
            k
            and (
                k
                in (
                    "lefthand_pos",
                    "righthand_pos",
                    "additional_magazine",
                    "bullet",
                    "attachment_adapter",
                    "sight_folded",
                    "bullet_in_mag",
                    "bullet_in_barrel",
                    "view",
                    "camera",
                )
                or k.startswith("mag_extended")
                or omit(b[k].get("parent"))
            )
        )

    vs = []
    fs = []
    cs = []
    for k, o in b.items():
        if omit(k):
            continue
        for c in o.get("cubes", []):
            if min(c["size"]) <= 0:
                continue
            t = pose(k) @ rot(c)
            v, f = cuboid(np.array(c["origin"]) + np.array(c["size"]) / 2, c["size"])
            vs.append(v @ t[:3, :3].T + t[:3, 3])
            fs.append(f + (len(vs) - 1) * 8)
            face = next(iter(c["uv"].values()))
            x, y = (np.array(face["uv"]) + np.array(face["uv_size"]) / 2).astype(int)
            cs.extend([pic.getpixel((x % pic.width, y % pic.height))] * 12)
    return np.vstack(vs)[:, [2, 0, 1]] * [-1, -1, 1], np.vstack(fs), np.array(cs)


def cuboid(p, size):
    v = (
        np.array([[x, y, z] for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)])
        * np.array(size)
        * 0.5
        + p
    )
    return v, np.array(
        [
            [0, 2, 3],
            [0, 3, 1],
            [4, 5, 7],
            [4, 7, 6],
            [0, 1, 5],
            [0, 5, 4],
            [2, 6, 7],
            [2, 7, 3],
            [0, 4, 6],
            [0, 6, 2],
            [1, 3, 7],
            [1, 7, 5],
        ]
    )


def tube(a, b, r, n=10):
    a = np.array(a)
    b = np.array(b)
    d = b - a
    d = d / np.linalg.norm(d)
    u = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.8 else [0, 1, 0])
    u /= np.linalg.norm(u)
    t = np.arange(n) * 2 * pi / n
    ring = r * (np.cos(t[:, None]) * u + np.sin(t[:, None]) * np.cross(d, u))
    f = []
    for i in range(n):
        j = (i + 1) % n
        f.extend(
            [[i, j, j + n], [i, j + n, i + n], [2 * n, j, i], [2 * n + 1, i + n, j + n]]
        )
    return np.vstack([a + ring, b + ring, a, b]), np.array(f)


def original(k):
    if k in ("11", "98"):
        v, f, c = boxes("qlu11" if k == "11" else "pf98a")
        axis, sign, length, grip = (
            (0, 1, 1.45, 0.35) if k == "11" else (0, 1, 1.72, 0.67)
        )
    else:
        data = np.load(OUT / (k + ".npz"))
        v, f = data["v"], data["f"]
        axis, sign, length, grip = RAW[k]
        c = None
        pics = {
            "191": "191_QBZ*png",
            "89": "89_UV*png",
            "89J": "89J_qjz_89.png",
            "171": "171*png",
        }
        if k in pics:
            im = np.array(Image.open(next(OUT.glob(pics[k]))).convert("RGB"))
            x, y = (data["uv"].mean(1) * [im.shape[1], -im.shape[0]]).astype(int).T
            c = im[y % len(im), x % im.shape[1]]
    v = v[:, [axis, 1 - axis, 2]] * [sign, sign * (1 - 2 * axis), 1]
    v = (v - v.min(0)) * length / np.ptp(v[:, 0])
    v -= np.array([length * grip, np.median(v[:, 1]), np.quantile(v[:, 2], 0.69)])
    cell = {
        "191": 0.009,
        "191U": 0.010,
        "202": 0.013,
        "192": 0.008,
        "89J": 0.012,
        "95": 0.007,
        "69": 0.011,
        "98": 0.013,
        "171": 0.008,
    }.get(k, 0.011)
    _, remap = np.unique(np.round(v / cell), axis=0, return_inverse=True)
    remap = remap.ravel()
    pts = np.column_stack(
        [np.bincount(remap, weights=x) / np.bincount(remap) for x in v.T]
    )
    p, t = clean(pts, remap[f])
    if len(t) > 3600:
        p, t = decimate(p, t, 3100)
    if k == "191":
        from scipy.sparse import coo_matrix, csgraph

        adj = coo_matrix(
            (np.ones(t.size), (t.ravel(), t[:, [1, 2, 0]].ravel())),
            shape=(len(p), len(p)),
        )
        ids = csgraph.connected_components(adj, directed=False)[1]
        p[ids == ids[p[:, 2].argmin()]] += [-0.008, 0.007, 0.045]
    cent = p[t].mean(1)
    if c is not None:
        c = c[cKDTree(v[f].mean(1)).query(cent)[1]].astype(float)
        c = np.clip(c * 0.74 + 11, 24, 144)
    else:
        c = np.tile(DARK, (len(t), 1))
        c[cent[:, 2] > 0.028] = STEEL
        c[cent[:, 2] < -0.065] = RUBBER
        if k == "69":
            c[cent[:, 0] > 0.33] = OLIVE
            c[cent[:, 0] < -0.23] = (94, 66, 43)
    return p, t, c


def exterior(v, f, c, pitch):
    """Fuse the launch tube, end caps, optic and mounts before simplifying."""
    from scipy import ndimage as ndi
    from skimage.measure import marching_cubes

    left = v.min(0) - 4 * pitch
    q = (v - left) / pitch
    field = np.zeros(np.ceil(q.max(0) + 5).astype(int), bool)
    samples = []
    sources = []
    # Rasterize each triangle on rows along its shortest side.
    for number, tri in enumerate(q[f]):
        i = np.argmin(np.linalg.norm(tri - np.roll(tri, 1, axis=0), axis=1))
        a, b, d = tri[(i + 1) % 3], tri[i - 1], tri[i]
        nu = 2 + int(1.8 * max(np.linalg.norm(b - a), np.linalg.norm(d - a)))
        nv = 2 + int(1.8 * np.linalg.norm(d - b))
        edge = np.linspace(b - a, d - a, nv)
        pts = a + np.linspace(0, 1, nu)[:, None, None] * edge
        subset = pts[::3, ::3].reshape(-1, 3)
        samples.append(subset)
        sources.extend([number] * len(subset))
        field[tuple(np.rint(pts.reshape(-1, 3)).astype(int).T)] = True
    filled = ndi.binary_fill_holes(ndi.binary_closing(field, iterations=2))
    # Fill enclosed tube sections even when the source has open barrel ends.
    for i in range(len(filled)):
        filled[i] = ndi.binary_fill_holes(filled[i])
    labels, num = ndi.label(filled)
    keep = np.bincount(labels.ravel()) >= 48
    keep[0] = False
    density = ndi.gaussian_filter(keep[labels].astype("f"), 0.88)
    pts, tris, _, _ = marching_cubes(
        density, 0.49, gradient_direction="ascent", allow_degenerate=False
    )
    p, t = decimate(pts.astype(float) * pitch + left, tris, 2600)
    # Transfer material from samples over the whole triangle, including
    # the long olive tube faces whose centres are far from their ends.
    origins = np.vstack(samples) * pitch + left
    near = np.asarray(sources)[cKDTree(origins).query(p[t].mean(1))[1]]
    return p, t, c[near]


def build(k):
    verts = []
    faces = []
    colors = []

    def add(mesh, color=None):
        v, f = mesh[:2]
        faces.append(f + sum(map(len, verts)))
        verts.append(v)
        colors.append(mesh[2] if color is None else np.tile(color, (len(f), 1)))

    def box(pos, size, color=DARK):
        add(cuboid(pos, size), color)

    def pipe(a, b, r, color=DARK):
        add(tube(a, b, r), color)

    def cylinder(x, x2, r, color, z=0, y=0):
        pipe((x, y, z), (x2, y, z), r, color)

    def legs(x, z, spread):
        for vec in [(1, 0), (-0.66, 0.88), (-0.66, -0.88)]:
            end = (x + vec[0] * spread, vec[1] * spread, z - spread)
            pipe((x, 0, z), end, 0.016, STEEL)
            box(end, (0.07, 0.045, 0.016))

    if k in RAW or k in ("11", "98", "98T", "201Y", "89A", "04"):
        base = {"201Y": "201B", "89A": "89", "98T": "98", "04": "87"}.get(k, k)
        v, f, c = original(base)
        if k in ("191U", "202"):
            box((0.04, 0, 0.020), (0.104, 0.029, 0.075))
        if k == "171":
            cylinder(-0.21, -0.008, 0.013, STEEL, -0.010, -0.002)
        if k == "201Y":
            v[:, 0] *= 1.08
            box((0.01, 0.076, -0.05), (0.19, 0.115, 0.14), OLIVE)
            for s in [-1, 1]:
                pipe((0.57, 0, 0), (0.60, 0.13 * s, -0.24), 0.011)
        if k == "89A":
            cylinder(0.17, 0.21, 0.071, (155, 144, 83))
        if k == "04":
            v *= 0.82
            box((-0.08, 0, 0), (0.28, 0.10, 0.112))
            pipe((0, 0.05, -0.06), (0, 0.161, -0.06), 0.109, STEEL)
            # The infantry pose carries the launcher without its ground tripod.
        if k in ("98", "98T"):
            box((0.08, 0.112, 0.043), (0.18, 0.084, 0.11), OLIVE)
            cylinder(-0.055, 0.196, 0.043, DARK, 0.069, 0.124)
            if k == "98T":
                legs(0.09, -0.075, 0.29)
        if k == "11":
            cylinder(-0.15, 0.17, 0.024, DARK, 0.108)
            cylinder(0.10, 0.20, 0.036, STEEL, 0.108)
            box((0, 0, 0.068), (0.113, 0.04, 0.106))
        add((v, f, c))
    elif k in ("12", "6"):
        # Visually distinct launcher, objective cover and shoulder unit.
        at = k == "12"
        lo, hi, r = (-0.62, 0.58, 0.084) if at else (-0.66, 0.88, 0.044)
        cylinder(lo, hi, r, OLIVE)
        for x in (lo, hi - 0.075):
            cylinder(x - 0.002, x + 0.082, r * (1.48 if at else 1.17), RUBBER)
        for x in (-0.27, 0.16):
            cylinder(x, x + 0.024, r * 1.095, STEEL)
        box((0.04, 0, -r - 0.046), (0.31, 0.095, 0.105), DARK if at else OLIVE)
        box((0.08, 0, -r - 0.135), (0.047, 0.05, 0.12), RUBBER)
        if at:
            box((0.04, 0.12, -0.045), (0.21, 0.14, 0.18))
            cylinder(-0.11, 0.183, 0.060, STEEL, 0.012, 0.13)
            cylinder(0.17, 0.20, 0.049, (36, 62, 72), 0.012, 0.13)
        else:
            cylinder(0.02, 0.30, 0.041, STEEL, -0.13, 0.04)
            box((0.12, 0, 0.078), (0.13, 0.05, 0.083))
            cylinder(-0.11, 0.19, 0.024, DARK, 0.112)
    elif k == "ENG":
        cylinder(-0.37, 0.235, 0.022, (118, 87, 56))
        box((0.306, 0, 0), (0.19, 0.024, 0.15), STEEL)
        box((-0.37, 0, 0), (0.043, 0.035, 0.12))
    else:
        raise ValueError(k)
    mesh = np.vstack(verts), np.vstack(faces), np.vstack(colors)
    if k in ("6", "12", "69", "89", "89A", "98", "98T", "87", "04", "11"):
        return exterior(*mesh, 0.004 if k in ("12", "98", "98T") else 0.003)
    return mesh


if __name__ == "__main__":
    for k in [*RAW, "201Y", "89A", "98", "98T", "04", "11", "12", "6", "ENG"]:
        v, f, c = build(k)
        np.savez(OUT / ("gun" + k + ".npz"), v=v, f=f, c=c)
        print(k, len(f), np.ptp(v, axis=0).round(2))
