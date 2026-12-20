"""Orthographic and oblique depth pairs, in metres. Offline only."""

from batch46_source import OUT, FILES
import sys, json
import numpy as np

sys.path.insert(0, str(OUT.parents[1] / "tools/audit"))
from armor_depth import raster
from PIL import Image, ImageDraw

ANGLES = [
    (0, 0),
    (180, 0),
    (-90, 0),
    (90, 0),
    (90, 90),
    (90, -90),
    (43, 19),
    (137, 25),
    (-35, 38),
    (-152, 9),
    (-62, -16),
    (108, -29),
]


def audit(v, g, k, path, angles=ANGLES, w=380, h=226, shade=None):
    v = v.astype("f")
    v -= (v.max((0, 1)) + v.min((0, 1))) / 2
    a, b, c = v.transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    length = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(length[:, None], 1e-12)
    p = np.asarray([0.32, -0.46, 0.83])
    color = np.array([161, 180, 172], dtype=float) if shade is None else shade
    size = float(np.ptp(v, axis=(0, 1)).max())
    data = {
        "key": k,
        "faces": len(v),
        "degenerate": int((length < 1e-10).sum()),
        "size": np.ptp(v, axis=(0, 1)).tolist(),
        "volume": float((a * normal * length[:, None]).sum() / 6),
        "views": [],
    }
    image = Image.new("RGB", (w * min(3, len(angles)), h * ((len(angles) + 2) // 3)), (42, 46, 48))
    draw = ImageDraw.Draw(image)
    for j, (az, el) in enumerate(angles):
        a, b = np.deg2rad((az, el))
        x = np.array([np.sin(a), np.cos(a), 0])
        z = np.array([np.cos(a) * np.cos(b), -np.sin(a) * np.cos(b), np.sin(b)])
        y = np.cross(z, x)
        q = v @ np.stack([x, -y, z], axis=1).astype("f")
        lo, hi = q.min((0, 1)), q.max((0, 1))
        scale = min((w - 12) / (hi[0] - lo[0]), (h - 23) / (hi[1] - lo[1]))
        q[:, :, :2] = (q[:, :, :2] - (lo[:2] + hi[:2]) * 0.5) * scale + [w / 2 + 0.13, h / 2 + 7.37]
        depth, other, f, g2 = raster(q, w, h)
        mask = f >= 0
        diff = depth - other
        near = mask & (diff < size * 0.00009)
        flat = mask & (diff < size * 0.000003)
        data["views"].append([az, el, int(mask.sum()), int(near.sum()), int(flat.sum())])
        rgb = np.full((h, w, 3), [38, 42, 44], dtype="uint8")
        lit = (0.50 + 0.37 * (normal @ p) + 0.28 * (normal @ z)).clip(0.19, 1.3)
        rgb[mask] = (lit[:, None] * color).clip(0, 255).astype("uint8")[f[mask]]
        rgb[near] = [232, 157, 85]
        rgb[flat] = [245, 68, 70]
        dx, dy = j % 3 * w, j // 3 * h
        image.paste(Image.fromarray(rgb), (dx, dy))
        draw.text((dx + 4, dy + 2), f"{k}   {az:+} / {el:+}    {near.sum()}   {flat.sum()}", fill="white")
    image.save(path.with_suffix(".jpg"), quality=91)
    path.with_suffix(".json").write_text(json.dumps(data))
    return data


def source_check(k):
    folder = OUT / k
    src = folder / "raw.npz"
    if not src.exists():
        return
    raw = np.load(src)
    v, g, names = raw["v"], raw["g"], raw["names"]
    with (folder / "parts.txt").open("w", encoding="utf8") as fp:
        bounds_min = np.full((len(names), 3), np.inf)
        bounds_max = -bounds_min.copy()
        np.minimum.at(bounds_min, g, v.min(1))
        np.maximum.at(bounds_max, g, v.max(1))
        for i, count in enumerate(np.bincount(g)):
            print(i, names[i], count, *bounds_min[i].round(4), "/", *bounds_max[i].round(4), file=fp)
    print(k, len(v), len(names), flush=True)
    audit(v, g, k, folder / "source", w=292, h=186)


def overview(keys, fn="source"):
    files = [OUT / k / (fn + ".jpg") for k in keys if (OUT / k / (fn + ".jpg")).exists()]
    for idx in range(0, len(files), 12):
        img = Image.new("RGB", (1110, 4 * 225))
        for j, file in enumerate(files[idx : idx + 12]):
            a = Image.open(file)
            w, h = a.width // 3, a.height // 4
            img.paste(a.crop((0, h * 2, w, h * 3)).resize((370, 225)), (j % 3 * 370, j // 3 * 225))
        img.save(OUT / (fn + str(idx) + ".jpg"), quality=89)


if __name__ == "__main__":
    for k in sys.argv[1:] or FILES:
        source_check(k)
    overview(FILES)
