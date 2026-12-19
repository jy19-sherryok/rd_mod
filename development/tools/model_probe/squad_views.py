from numba import njit
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path

out = Path("development/build/modeling/people/local")
angles = [(0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)] + [
    (x, y, z) for z in (0.6, -0.6) for x in (-1, 1) for y in (-1, 1)
]


@njit(cache=True)
def draw(v, f, uv, tex, w, h):
    depth = np.full((h, w), -10000.0)
    pic = np.full((h, w, 3), 219, np.uint8)
    near = np.zeros((h, w), np.int32)
    for i in range(len(f)):
        p, q, r = v[f[i, 0]], v[f[i, 1]], v[f[i, 2]]
        a = q - p
        b = r - p
        d = a[0] * b[1] - a[1] * b[0]
        if d >= -1.0e-6:
            continue
        normal = np.cross(a, b)
        light = 0.62 + (
            0.32 * normal[0] - 0.50 * normal[1] - 0.32 * normal[2]
        ) / np.linalg.norm(normal)
        for x in range(
            max(0, int(min(p[0], q[0], r[0]))), min(w, int(max(p[0], q[0], r[0])) + 1)
        ):
            for y in range(
                max(0, int(min(p[1], q[1], r[1]))),
                min(h, int(max(p[1], q[1], r[1])) + 1),
            ):
                s = ((x - p[0]) * b[1] - (y - p[1]) * b[0]) / d
                t = (a[0] * (y - p[1]) - a[1] * (x - p[0])) / d
                if min(s, t, 1 - s - t) < 0:
                    continue
                z = p[2] + s * a[2] + t * b[2]
                if abs(z - depth[y, x]) < 0.005:
                    near[y, x] = 1
                if z < depth[y, x]:
                    continue
                depth[y, x] = z
                for k in range(3):
                    if len(tex) == 0:
                        val = uv[i, 0, k]
                    else:
                        u = (
                            uv[i, 0, 0] * (1 - s - t)
                            + uv[i, 1, 0] * s
                            + uv[i, 2, 0] * t
                        )
                        b2 = (
                            uv[i, 0, 1] * (1 - s - t)
                            + uv[i, 1, 1] * s
                            + uv[i, 2, 1] * t
                        )
                        val = tex[
                            int((1 - b2) * len(tex)) % len(tex),
                            int(u * tex.shape[1]) % tex.shape[1],
                            k,
                        ]
                    pic[y, x, k] = min(255, max(0, round(light * val)))
    return pic, near.sum()


def render(p, d, w, h, tex=None):
    v = p["v"]
    v = v - (v.max(0) + v.min(0)) / 2
    n = np.array(d, dtype=float)
    n /= np.linalg.norm(n)
    a = np.cross([0, 0, 1] if abs(n[2]) < 0.99 else [0, 1, 0], n)
    a /= np.linalg.norm(a)
    b = np.cross(a, n)
    v = v @ np.array([a, b, n]).T
    v = v * min((w - 10) / np.ptp(v[:, 0]), (h - 10) / np.ptp(v[:, 1])) + [
        w / 2,
        h / 2,
        0,
    ]
    uv = p["c"][:, None, :] if tex is None else p["uv"]
    img, overlap = draw(
        v,
        p["f"].astype(np.int64),
        uv.astype(float),
        np.zeros((0, 0, 3), np.uint8) if tex is None else tex,
        w,
        h,
    )
    return Image.fromarray(img), overlap


def sheet(keys, prefix, name, w, h, cols):
    full = Image.new("RGB", (cols * w, ((len(keys) + cols - 1) // cols) * h), "white")
    for i, k in enumerate(keys):
        p = dict(np.load(out / (prefix + k + ".npz")))
        tex = (
            np.array(Image.open(out / (k + ".png")).convert("RGB"))
            if not prefix
            else None
        )
        grid = Image.new("RGB", (7 * w, 2 * h))
        overlaps = []
        for j, d in enumerate(angles):
            im, num = render(p, d, w, h, tex)
            grid.paste(im, (j % 7 * w, j // 7 * h))
            overlaps.append(int(num))
            if j == 0:
                ImageDraw.Draw(im).text((3, 2), k, "red")
                full.paste(im, (i % cols * w, i // cols * h))
        grid.save(out / ("views" + k + ".jpg"), quality=92)
        print(k, len(p["f"]), np.ptp(p["v"], axis=0).round(3), max(overlaps))
    full.save(out / name, quality=94)


if __name__ == "__main__":
    import sys

    if "guns" in sys.argv:
        sheet(
            sorted(p.stem[3:] for p in out.glob("gun*.npz")),
            "gun",
            "props.jpg",
            335,
            120,
            4,
        )
    else:
        from weapon_targets.riflemen import MESHES

        sheet(list(MESHES), "", "units.jpg", 220, 200, 6)
