"""Remove overlapping print/decal surfaces from Q15 before the rigid FBX export.

Input is the triangle soup exported from the unscaled ZTQ.blend by armor_triangles.py.
Requires Shapely 2.1. Keep UVs by interpolating new boundary points on the
source triangle, never reproject from a second material.
"""

from pathlib import Path
import numpy as np
from shapely import Polygon, STRtree, constrained_delaunay_triangles, union_all

ROOT = Path(__file__).resolve().parents[2] / "build/modeling/armor"


def trim(v, uv):
    e = v[:, 1:] - v[:, :1]
    n = np.cross(e[:, 0], e[:, 1])
    size = np.linalg.norm(n, axis=1)
    n /= np.maximum(size, 1.0e-12)[:, None]
    c = v.mean(axis=1)
    axis = np.argmax(abs(n), axis=1)
    cuts = {}
    for j in range(3):
        for side in (-1, 1):
            ids = np.where((axis == j) & (side * n[:, j] > 0.55) & (size > 0.00004))[0]
            # Prefer the continuous, larger panel in near-coincident pairs.
            ids = ids[np.argsort(-size[ids])]
            xy = [(j + 1) % 3, (j + 2) % 3]
            polys = [Polygon(p[:, xy]) for p in v[ids]]
            a, b = STRtree(polys).query(polys)
            keep = (b < a) & ((n[ids[a]] * n[ids[b]]).sum(1) > 0.977)
            a, b = ids[a[keep]], ids[b[keep]]
            keep = abs(((c[a] - c[b]) * n[b]).sum(1)) < 0.043
            for i, h in zip(a[keep], b[keep]):
                # Decimated skirt panels can diverge at one corner.
                limit = 0.135 if j == 1 and abs(c[h, 1]) > 3.15 else 0.061
                if np.max(abs((v[i] - c[h]) @ n[h])) > limit:
                    continue
                cuts.setdefault(i, []).append(h)
    newv = []
    newuv = []
    for i in range(len(v)):
        if size[i] < 1e-6:
            continue
        if i in cuts:
            j = axis[i]
            xy = [(j + 1) % 3, (j + 2) % 3]
            poly = Polygon(v[i][:, xy])
            mask = union_all([Polygon(v[h][:, xy]) for h in cuts[i]])
            if poly.intersection(mask).area > poly.area * 0.003:
                remainder = poly.difference(mask)
                if remainder.area < poly.area * 0.006:
                    continue
                inv = np.linalg.inv(e[i][:, xy])
                for p in constrained_delaunay_triangles(remainder).geoms:
                    if p.area < 0.00004:
                        continue
                    points = np.asarray(p.exterior.coords)[:3]
                    if p.exterior.is_ccw != poly.exterior.is_ccw:
                        points = points[::-1]
                    weights = (points - v[i, 0, xy]) @ inv
                    newv.append(v[i, 0] + weights @ e[i])
                    newuv.append(uv[i, 0] + weights @ (uv[i, 1:] - uv[i, 0]))
                continue
        newv.append(v[i])
        newuv.append(uv[i])
    return np.array(newv), np.array(newuv)


def skirt_uv(v, uv):
    """Continue each side's paint across exposed slivers of the printing core."""
    normals = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    size = np.linalg.norm(normals, axis=1)
    xz = v[:, :, [0, 2]]
    for side, low, high in ((-1, .305, .329), (1, .411, .437)):
        lateral = (side * v[:, :, 1] > 3.39).all(1) & (side * normals[:, 1] > .96 * size)
        panel = lateral & (v[:, :, 2] > 2.51).all(1)
        vertical = uv[:, :, 1].mean(1)
        painted = panel & (vertical > low) & (vertical < high)
        assert painted.any()
        ref = np.argmax(size * painted)
        plane = np.column_stack((xz[ref], np.ones(3)))
        affine = np.linalg.solve(plane, uv[ref])
        target = panel & (vertical > .275) & (vertical < .295)
        uv[target] = xz[target] @ affine[:2] + affine[2]


if __name__ == "__main__":
    src = np.load(ROOT / "ZTQ-tri.npz")
    result = {}
    for name in ("Chassis_geometry", "Tourelle_01_geometry", "Canon_01_geometry"):
        select = src["o"] == name
        source = src["v"][select]
        if name == "Chassis_geometry":
            # Align the displaced corner of the rear outer skirt BEFORE subtraction.
            x, y, z = source.reshape(-1, 3).T
            corner = (x < -9.45) & (abs(y) > 3.50) & (z > 3.6)
            y[corner] = np.sign(y[corner]) * 3.438
        v, u = trim(source, src["uv"][select])
        if name == "Chassis_geometry":
            skirt_uv(v, u)
        print(name, select.sum(), len(v))
        result[name] = v
        result[name + "_uv"] = u
    np.savez(ROOT / "Q15-clean.npz", **result)
