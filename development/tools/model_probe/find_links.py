"""Find rigid placements between print-kit parts by matching the congruent
triangles that the author's split surfaces share. Writes links.json.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))

objects = [o for o in bpy.data.objects if o.type == 'MESH']
print('OBJECTS', len(objects), flush=True)

data = []
for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    verts = np.array([obj.matrix_world @ v.co for v in mesh.vertices], dtype=np.float64)
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles], dtype=np.int64)
    data.append((obj, verts, tris))

index = defaultdict(list)
for oi, (obj, verts, tris) in enumerate(data):
    for ti, tri in enumerate(tris):
        pts = verts[tri]
        edges = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
        if edges.min() < 1e-6 or np.cross(pts[1] - pts[0], pts[2] - pts[0]).dot(
                np.cross(pts[1] - pts[0], pts[2] - pts[0])) < 1e-16:
            continue
        key = tuple(sorted(round(float(e), 5) for e in edges))
        index[key].append((oi, ti))
print('KEYS', len(index), flush=True)

pairs = defaultdict(list)
for key, hits in index.items():
    if len(hits) < 2 or len(hits) > 8:
        continue
    if len({h[0] for h in hits}) < 2:
        continue
    for i in range(len(hits)):
        for j in range(i + 1, len(hits)):
            a, b = hits[i], hits[j]
            if a[0] != b[0]:
                pairs[(a[0], b[0])].append((a[1], b[1]))
print('PAIRS', len(pairs), flush=True)

CELL = 0.0005
VOID = np.dtype((np.void, 24))


def keys_of(points):
    cells = np.floor(points / CELL).astype(np.int64)
    return np.ascontiguousarray(cells).view(VOID).ravel()


def frame(p0, p1, p2):
    x = p1 - p0
    x = x / np.linalg.norm(x)
    y = p2 - p0
    y = y - x * np.dot(x, y)
    n = np.linalg.norm(y)
    if n < 1e-12:
        return None
    y = y / n
    return np.stack([x, y, np.cross(x, y)], axis=1)


def transform_from(a, b):
    fa, fb = frame(*a), frame(*b)
    if fa is None or fb is None:
        return None
    R = fa @ fb.T
    return R, a[0] - R @ b[0]


links = []
for number, ((ai, bi), matches) in enumerate(pairs.items()):
    if number % 100 == 0:
        print('PAIR', number, 'links', len(links), flush=True)
    shared = len(matches)
    if shared < 6:
        continue
    bv = data[bi][1]
    a_set = np.unique(keys_of(data[ai][1]))
    best = None
    step = max(1, len(matches) // 8)
    for ati, bti in matches[::step][:8]:
        a = data[ai][1][data[ai][2][ati]]
        b = data[bi][1][data[bi][2][bti]]
        for shift in range(3):
            result = transform_from(a, np.roll(b, shift, axis=0))
            if result is None:
                continue
            R, t = result
            moved = bv @ R.T + t
            keys = keys_of(moved)
            score = int(np.isin(keys, a_set).sum())
            fraction = score / max(1, len(bv))
            if best is None or score > best[0]:
                best = (score, fraction, R, t)
    if best is None:
        continue
    score, fraction, R, t = best
    if fraction >= 0.5 or (shared >= 20 and fraction >= 0.25):
        links.append(dict(a=data[ai][0].name, b=data[bi][0].name, shared=shared, score=score,
                          vertices_a=len(data[ai][1]), vertices_b=len(bv), fraction=fraction,
                          R=R.tolist(), t=t.tolist()))
links.sort(key=lambda row: (-row['fraction'], -row['score']))
(OUT / 'links.json').write_text(json.dumps(links, indent=1), encoding='utf8')
print('ACCEPTED', len(links), flush=True)
for row in links[:50]:
    print(f"{row['fraction']:.2f} {row['score']:5d}/{row['vertices_b']:5d} shared={row['shared']:3d} "
          f"{row['a'][:36]} <- {row['b'][:36]}")
