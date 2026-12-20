"""Lift a small inset plate away from the underlying surface without splitting its edges."""

import numpy as np
from batch46_checks import raster, ANGLES


def orient_pieces(v, t, mask):
    """Orient inward panels as whole edge-connected shells, with their corner UVs."""
    import trimesh

    sel = np.flatnonzero(mask)
    pts, indices = np.unique(v[sel].reshape(-1, 3), axis=0, return_inverse=True)
    q = trimesh.Trimesh(pts, indices.reshape(-1, 3), process=False)
    pieces = trimesh.graph.connected_components(q.face_adjacency, nodes=np.arange(len(sel)), min_len=4)
    corrected = 0
    for group in pieces:
        faces = sel[group]
        corners = v[faces].astype("d")
        centered = corners - corners.mean((0, 1))
        volume = (centered[:, 0] * np.cross(centered[:, 1], centered[:, 2])).sum() / 6
        if volume >= -1e-8:
            continue
        if -volume < np.prod(np.ptp(corners, axis=(0, 1))) * 0.003:
            continue
        v[faces] = v[faces, ::-1]
        t[faces] = t[faces, ::-1]
        corrected += len(group)
    print("Corrected panel winding", corrected)


def radar_back(v, t, m, parts):
    """Close the one-sided search dish behind its feed. Preserve the original front UV."""
    import trimesh

    sel = np.flatnonzero(parts == "radar")
    pts, idx = np.unique(v[sel].reshape(-1, 3), axis=0, return_inverse=True)
    mesh = trimesh.Trimesh(pts, idx.reshape(-1, 3), process=False)
    shells = trimesh.graph.connected_components(mesh.face_adjacency, nodes=np.arange(len(sel)), min_len=4)
    dish = max(shells, key=lambda p: mesh.area_faces[p].sum())
    assert len(dish) == 40 and np.max(mesh.face_normals[dish, 0]) < -0.5
    faces = mesh.faces[dish]
    pairs = np.stack([faces.ravel(), np.roll(faces, -1, axis=1).ravel()], axis=1)
    _, idx, count = np.unique(np.sort(pairs, axis=1), axis=0, return_index=True, return_counts=True)
    a, b = pts[pairs[idx[count == 1]]].transpose(1, 0, 2)
    offset = np.array([0.026, 0, 0], "f")
    rear = pts[faces[:, ::-1]] + offset
    rim = np.concatenate([np.stack([b, a, a + offset], 1), np.stack([b, a + offset, b + offset], 1)])
    patch = np.concatenate([rear, rim])
    return (
        np.concatenate([v, patch]),
        np.concatenate([t, np.zeros((len(patch), 3, 2), "f")]),
        np.r_[m, np.full(len(patch), -5, "i")],
        np.concatenate([parts, np.full(len(patch), "radar")]),
    )


def panels(v):
    a, b, c = v.transpose(1, 0, 2)
    norm = np.cross(b - a, c - a)
    area = np.linalg.norm(norm, axis=1)
    norm /= np.maximum(area[:, None], 1e-12)
    # Stitch incident edges inside each plate but never between disjoint shells.
    _, inv = np.unique(np.ascontiguousarray(v).view("V12"), return_inverse=True)
    faces = inv.reshape(-1, 3)
    w, h = 744, 422
    pairs = []
    for az, el in ANGLES:
        i, j = np.deg2rad([az, el])
        x = np.array([np.sin(i), np.cos(i), 0])
        z = np.array([np.cos(i) * np.cos(j), -np.sin(i) * np.cos(j), np.sin(j)])
        q = v @ np.stack([x, np.cross(x, z), z], axis=1).astype("f")
        lo, hi = q.min((0, 1)), q.max((0, 1))
        q[:, :, :2] = (q[:, :, :2] - (lo[:2] + hi[:2]) * 0.5) * min(
            (w - 12) / (hi[0] - lo[0]), (h - 12) / (hi[1] - lo[1])
        ) + [w / 2 + 0.13, h / 2 + 0.37]
        dep, d2, f, g = raster(q, w, h)
        sel = (g >= 0) & (dep - d2 < 0.00155)
        pairs.append(np.stack([f[sel], g[sel]], axis=1))
    ij, counts = np.unique(np.concatenate(pairs), axis=0, return_counts=True)
    x, y = ij.T
    ok = (counts >= 3) & (np.sum(norm[x] * norm[y], axis=1) > 0.99994)
    ok &= ~(faces[x, :, None] == faces[y, None, :]).any((1, 2))
    lift = np.where(area[x] < area[y], x, y)[ok]
    if len(lift) == 0:
        return v
    # Keep the bridge and chassis still. Extend the selected face to its coplanar neighbours.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    r = np.arange(len(v)).repeat(3)
    z = coo_matrix((np.ones(len(r), "b"), (r, faces.ravel()))).tocsr()
    i, j = (z @ z.T).nonzero()
    keep = np.sum(norm[i] * norm[j], axis=1) > 0.99996
    graph = coo_matrix((np.ones(keep.sum(), "b"), (i[keep], j[keep])), shape=(len(v), len(v)))
    _, patch = connected_components(graph, directed=False)
    sizes = np.bincount(patch, weights=area)
    u, w = patch[x[ok]], patch[y[ok]]
    active = np.unique(np.where(sizes[u] < sizes[w], u, w)[u != w])
    move = np.isin(patch, active)
    shifts = np.zeros((faces.max() + 1, 3), "f")
    np.add.at(shifts, faces[move].ravel(), np.repeat(norm[move], 3, axis=0))
    shifts *= 0.0036 / np.maximum(np.linalg.norm(shifts, axis=1)[:, None], 1.0)
    print("separated", len(active), "plates,", int(move.sum()), "faces", flush=True)
    return v + shifts[faces]


def trim(v, t, m, bones):
    # Subtract the smaller panel from the large one, carry UV by barycentric coordinates.
    import shapely as sh

    tri, uv, idx = [], [], []
    a, b, c = v.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area[:, None], 1e-12)
    keep = np.ones(len(v), bool)
    for axis in range(3):
        ids = np.where((abs(n[:, axis]) > 0.999999) & (area > 0.00028))[0]
        xy = np.delete(v, axis, axis=2)
        tags = np.rint(a[ids, axis] * 10000) * 2 + (n[ids, axis] > 0)
        for k in np.unique(tags):
            sel = ids[tags == k]
            if len(sel) < 2:
                continue
            poly = sh.polygons(xy[sel])
            x, y = sh.STRtree(poly).query(poly)
            use = ((area[sel[x]] > area[sel[y]]) | ((area[sel[x]] == area[sel[y]]) & (x > y))) & (
                bones[sel[x]] == bones[sel[y]]
            )
            x, y = x[use], y[use]
            clip = sh.area(sh.intersection(poly[x], poly[y])) > 1.0e-6
            x, y = x[clip], y[clip]
            for i in np.unique(x):
                f = sel[i]
                left = sh.difference(poly[i], sh.union_all(poly[y[x == i]]))
                keep[f] = False
                if left.area < 1.0e-7:
                    continue
                tiles = sh.get_parts(sh.constrained_delaunay_triangles(left))
                if not len(tiles):
                    continue
                q = sh.get_coordinates(tiles).reshape(-1, 4, 2)[:, :3]
                wt = np.column_stack((q.reshape(-1, 2), np.ones(q.size // 2))) @ np.linalg.inv(
                    np.column_stack((xy[f], [1, 1, 1]))
                )
                out = (wt @ v[f]).reshape(-1, 3, 3)
                tex = (wt @ t[f]).reshape(-1, 3, 2)
                rev = (np.cross(out[:, 1] - out[:, 0], out[:, 2] - out[:, 0]) @ n[f]) < 0
                out[rev] = out[rev, ::-1]
                tex[rev] = tex[rev, ::-1]
                tri.extend(out)
                uv.extend(tex)
                idx.extend([f] * len(out))
    print("trimmed", int((~keep).sum()), "coplanar triangles", flush=True)
    if not idx:
        return v, t, m, bones
    return (
        np.concatenate([v[keep], np.array(tri, "f")]),
        np.concatenate([t[keep], np.array(uv, "f")]),
        np.r_[m[keep], m[idx]],
        np.concatenate([bones[keep], bones[idx]]),
    )
