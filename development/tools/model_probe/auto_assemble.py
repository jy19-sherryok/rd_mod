"""Recover the assembled configuration of a split print kit by matching the
congruent triangles that the author's cuts left on mating parts.

Run inside Blender with the GLB directory and an output directory after --.
Writes assembly.json (per-object world matrix) and a .blend preview.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))

objects = [o for o in bpy.data.objects if o.type == 'MESH']
print('OBJECTS', len(objects))


def triangles(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    verts = np.array([obj.matrix_world @ v.co for v in mesh.vertices], dtype=np.float64)
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles], dtype=np.int64)
    return verts, tris


data = []
for obj in objects:
    verts, tris = triangles(obj)
    data.append((obj, verts, tris))

PRECISION = 5  # round edge lengths to 0.01 mm


def key_of(tri):
    edges = sorted((round(float(np.linalg.norm(tri[1] - tri[0])), PRECISION),
                    round(float(np.linalg.norm(tri[2] - tri[1])), PRECISION),
                    round(float(np.linalg.norm(tri[0] - tri[2])), PRECISION)))
    return tuple(edges)


index = defaultdict(list)
for oi, (obj, verts, tris) in enumerate(data):
    for ti, tri in enumerate(tris):
        pts = verts[tri]
        edges = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
        if edges.min() < 1e-6:
            continue
        index[key_of(pts)].append((oi, ti))

print('KEYS', len(index))
pairs = defaultdict(list)
for key, hits in index.items():
    if len(hits) < 2 or len(hits) > 8:
        continue
    owners = {h[0] for h in hits}
    if len(owners) < 2:
        continue
    for i in range(len(hits)):
        for j in range(i + 1, len(hits)):
            a, b = hits[i], hits[j]
            if a[0] == b[0]:
                continue
            pairs[(a[0], b[0])].append((a[1], b[1]))
print('PAIRS', len(pairs), 'candidate links', sum(1 for v in pairs.values() if len(v) >= 4))


def make_grid(points, cell=0.0004):
    grid = defaultdict(list)
    for p in points:
        grid[(int(p[0] / cell), int(p[1] / cell), int(p[2] / cell))].append(p)
    return grid


def inliers(grid, points, cell=0.0004, tol=0.0006):
    count = 0
    for p in points:
        cx, cy, cz = int(p[0] / cell), int(p[1] / cell), int(p[2] / cell)
        found = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q in grid.get((cx + dx, cy + dy, cz + dz), ()):
                        if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 < tol * tol:
                            found = True
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        count += found
    return count


def triangle_frame(p0, p1, p2):
    x = p1 - p0
    x /= np.linalg.norm(x)
    y = p2 - p0
    y -= x * np.dot(x, y)
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    return np.stack([x, y, z], axis=1)


def transform_from(a, b):
    """Rigid transform mapping triangle b onto triangle a (with vertex order)."""
    fa, fb = triangle_frame(*a), triangle_frame(*b)
    R = fa @ fb.T
    t = a[0] - R @ b[0]
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = t
    return M


links = []
for (ai, bi), matches in pairs.items():
    if len(matches) < 4:
        continue
    av, at = data[ai][1], data[ai][2]
    bv, bt = data[bi][1], data[bi][2]
    a_grid = make_grid(av)
    best = None
    seen = 0
    for ati, bti in matches[:400]:
        a = av[at[ati]]
        b = bv[bt[bti]]
        for shift in range(3):
            bs = np.roll(b, shift, axis=0)
            M = transform_from(a, bs)
            moved = bv @ M[:3, :3].T + M[:3, 3]
            score = inliers(a_grid, moved)
            if best is None or score > best[0]:
                best = (score, M)
        seen += 1
        if seen >= 40:
            break
    if best and best[0] >= max(60, int(0.15 * len(bv))):
        links.append((best[0], ai, bi, best[1]))
        print('LINK', objects[ai].name, '<-', objects[bi].name, 'inliers', best[0], 'of', len(bv))

print('ACCEPTED', len(links))

# Grow the assembly from the object with the most accepted links.
degree = defaultdict(int)
for score, ai, bi, M in links:
    degree[ai] += 1
    degree[bi] += 1
seed = max(degree, key=degree.get) if degree else 0
print('SEED', objects[seed].name)

world = {seed: np.eye(4)}
frontier = [seed]
adj = defaultdict(list)
for score, ai, bi, M in links:
    adj[ai].append((bi, np.linalg.inv(M), score))
    adj[bi].append((ai, M, score))
while frontier:
    current = frontier.pop(0)
    for other, M, score in adj[current]:
        if other in world:
            continue
        world[other] = world[current] @ M
        frontier.append(other)

print('PLACED', len(world), 'of', len(objects))
result = {}
for oi, M in world.items():
    obj = data[oi][0]
    mat = Matrix(M.tolist())
    obj.matrix_world = mat @ obj.matrix_world
    result[obj.name] = [list(row) for row in mat]
(OUT / 'assembly.json').write_text(json.dumps(result, indent=1), encoding='utf8')

# Hide the unplaced parts in the saved preview.
for oi, (obj, _, _) in enumerate(data):
    if oi not in world:
        obj.hide_render = True
        obj.hide_viewport = True
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'assembled.blend'))
print('SAVED', OUT / 'assembled.blend')
