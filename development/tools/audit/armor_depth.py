"""Screen-space check for stacked faces in exported Blender geometry.

Run armor_triangles.py first. Each line reports yaw, pitch, then percentages
of visible pixels with two front faces closer than .018 and .004 scene units.
This is a diagnostic for overlaps, not a DX11 render or a flicker test.
"""

from pathlib import Path
from numba import njit
import numpy as np
from PIL import Image
import sys

root = Path(__file__).resolve().parents[2] / "build/modeling"
out = root / "armor"


@njit(cache=True)
def raster(v, w, h):
    z = np.full((h, w), -1e4)
    z2 = z.copy()
    f = np.full((h, w), -1)
    g = f.copy()
    for k in range(len(v)):
        x, y, vz = v[k, 0]
        a, b, c = v[k, 1] - v[k, 0]
        d, e, t = v[k, 2] - v[k, 0]
        det = a * e - b * d
        if det >= -1e-7:
            continue
        for j in range(max(0, int(np.ceil(y + min(0.0, b, e)))), min(h, 1 + int(y + max(0.0, b, e)))):
            for i in range(max(0, int(np.ceil(x + min(0.0, a, d)))), min(w, 1 + int(x + max(0.0, a, d)))):
                u = ((i - x) * e - (j - y) * d) / det
                v1 = ((j - y) * a - (i - x) * b) / det
                if u < 0 or v1 < 0 or u + v1 >= 1:
                    continue
                r = vz + c * u + t * v1
                if r > z[j, i]:
                    z2[j, i] = z[j, i]
                    g[j, i] = f[j, i]
                    z[j, i] = r
                    f[j, i] = k
                elif r > z2[j, i]:
                    z2[j, i] = r
                    g[j, i] = k
    return z, z2, f, g


def view(v, ang, el, w, h, scale):
    a = np.radians(ang)
    b = np.radians(el)
    x = np.array([np.sin(a), np.cos(a), 0])
    z = np.array([np.cos(a) * np.cos(b), -np.sin(a) * np.cos(b), np.sin(b)])
    y = np.cross(z, x)
    p = (v - [1, 0, 3.9]) @ np.stack([x * scale, -y * scale, z], axis=1) + [w / 2 + 0.123, h / 2 + 0.14, 0]
    return raster(p, w, h)


def check_guards(k, v, names):
    # Look straight along the vehicle's axis. Sample each track head across
    # the actual tread width, excluding the lower part touching the ground.
    w, h, scale = 880, 720, 80
    z, _, f, _ = view(v, 0, 0, w, h, scale)
    for side in ("Gauche", "Droite"):
        suffix = "_01" if k == "Q15" else "_01_geometry"
        track = v[names == "Chenille_" + side + suffix]
        assert len(track), (k, side)
        lower, upper = track[:, :, 1].min(), track[:, :, 1].max()
        cols = np.arange(w)
        rows = np.arange(h)
        y = (cols - w / 2 - 0.123) / scale
        height = 3.9 - (rows - h / 2 - 0.14) / scale
        assembled = k in ("Z99A", "Z99B")
        # The assembled 99 has curved fenders, with visible lower tread.
        # Sample the front arc above the idler centre, not the lower run.
        low, high = (2.10, 2.70) if assembled else (0.76, 2.10)
        mask = (height[:, None] > low) & (height[:, None] < high) & (y > lower + 0.03) & (y < upper - 0.03)
        assert mask.sum() > (4700 if assembled else 5000)
        assert np.all(f[mask] >= 0)
        assert np.all(names[f[mask]] == "Bow_geometry"), (
            k,
            side,
            np.unique(names[f[mask]], return_counts=True),
        )
        print(k, side, "guard samples", mask.sum())
        if assembled:
            deck = v[names == ("Deck_L_geometry" if side == "Gauche" else "Deck_R_geometry")]
            points = deck.reshape(-1, 3) / 2.19561
            outer = points[np.abs(points[:, 1]) > 1.45]
            profile = [outer[np.abs(outer[:, 0]-x) < .22, 2].max() for x in (0, .5, 1.5, 2.5, 2.8)]
            assert all(a > b for a, b in zip(profile, profile[1:])) and .10 < profile[0]-profile[-1] < .18
            belt, _, _, _ = view(track, 0, 0, w, h, scale)
            occupied = mask & (belt > 0)
            assert occupied.sum() > .80 * mask.sum()
            assert (z-belt)[occupied].min() > .20
            print(k, side, "outer deck drop, metres", round(profile[0]-profile[-1], 3))
        if k == "Q15":
            # Reverse winding to measure the inside of the guard against
            # the front of the moving tread on the same orthographic rays.
            inside, _, _, _ = view(v[names == "Bow_geometry"][:, ::-1], 0, 0, w, h, scale)
            belt, _, _, _ = view(track, 0, 0, w, h, scale)
            # Some rays pass through gaps between links on the 99s.
            tread = mask & (belt > 0)
            assert tread.sum() > .99 * mask.sum()
            assert np.all(z[mask] > inside[mask])
            clearance = (inside - belt)[tread]
            assert clearance.min() > 0.03, (k, side, clearance.min())
            print(k, side, "minimum clearance", round(clearance.min(), 4))


def check_rotation(k, v):
    """Measure same-winding duplicates and near layers at ten-degree intervals."""
    _, ix = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    faces = ix.reshape(-1, 3)
    start = faces.argmin(1)[:, None]
    oriented = np.take_along_axis(faces, (start + np.arange(3)) % 3, axis=1)
    assert len(v) == len(np.unique(oriented, axis=0)), k
    rows = []
    for yaw in range(0, 360, 10):
        z, z2, first, second = view(v, yaw, 12, 960, 534, 34)
        covered = (first >= 0).sum()
        ratios = [100 * ((z - z2 < t) & (second >= 0)).sum() / covered for t in (.018, .004)]
        rows.append([yaw, *ratios])
    folder = out / "three"
    folder.mkdir(exist_ok=True)
    np.savetxt(folder / (k + "-angles.csv"), rows, delimiter=",", fmt="%.4f")
    print(k, "36-view mean", np.mean(rows, axis=0)[1:].round(4))


def run(k):
    data = np.load(out / (k + "-tri.npz"))
    v = data["v"]
    if k in ("Z96B", "ZTL11", "ZTD05"):
        check_rotation(k, v)
    if k in ("Z100", "Z100FS", "Z99A", "Z99B", "Q15"):
        check_guards(k, v, data["o"])
    norm = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n = norm / np.maximum(np.linalg.norm(norm, axis=1)[:, None], 1e-10)
    shade = 125 + 64 * n[:, 2] + 36 * n[:, 0] - 19 * n[:, 1]
    W = 880
    H = 365
    im = Image.new("RGB", (W * 2, 3 * H))
    for j, (a, b) in enumerate([(0, 4), (90, 2), (35, 17), (125, 15), (180, 5), (90, 79)]):
        w, h = W, H
        z, z2, f, g = view(v, a, b, w, h, 30 if a not in [0, 180] else 41)
        q = (z - z2 < 0.018) & (g != -1)
        print(
            k,
            a,
            b,
            round(100 * q.sum() / (f >= 0).sum(), 3),
            round(100 * ((z - z2 < 0.004) & (g != -1)).sum() / (f >= 0).sum(), 3),
        )
        pic = np.repeat(np.clip(shade[f], 10, 250).astype("uint8")[:, :, None], 3, axis=2)
        pic[f < 0] = [30, 34, 39]
        pic[q] = [252, 112, 18]
        pic[(z - z2 < 0.004) & (g != -1)] = [232, 12, 66]
        im.paste(Image.fromarray(pic), (j % 2 * w, j // 2 * h))
    im.save(out / (k + "-check.png"))


if __name__ == "__main__":
    for k in sys.argv[1:]:
        run(k)
