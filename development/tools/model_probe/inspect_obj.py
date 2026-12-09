"""Inspect the ZTQ-15 OBJ: groups, materials, bounds and loose parts."""

import json
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

SRC = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(SRC), forward_axis='NEGATIVE_Z', up_axis='Y')

report = []
lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    for i in range(3):
        lo[i] = min(lo[i], min(c[i] for c in corners))
        hi[i] = max(hi[i], max(c[i] for c in corners))
    report.append(dict(name=obj.name, verts=len(obj.data.vertices),
                       tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                       materials=[m.name if m else None for m in obj.data.materials],
                       size=[round(max(c[i] for c in corners) - min(c[i] for c in corners), 3) for i in range(3)],
                       lo=[round(min(c[i] for c in corners), 3) for i in range(3)],
                       hi=[round(max(c[i] for c in corners), 3) for i in range(3)]))
print('OBJECTS', len(report), 'TRIS', sum(r['tris'] for r in report))
print('BOUNDS', [round(v, 3) for v in lo], [round(v, 3) for v in hi],
      'SIZE', [round(hi[i] - lo[i], 3) for i in range(3)])
for row in report:
    print(f"{row['tris']:8d} {row['name'][:40]:40s} size={row['size']} lo={row['lo']} mats={row['materials']}")

for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    parts = []
    for vertex in bm.verts:
        if vertex.index in seen:
            continue
        stack = [vertex]
        seen.add(vertex.index)
        count = 0
        plo = Vector((1e9, 1e9, 1e9))
        phi = Vector((-1e9, -1e9, -1e9))
        while stack:
            current = stack.pop()
            count += 1
            co = obj.matrix_world @ current.co
            for i in range(3):
                plo[i] = min(plo[i], co[i])
                phi[i] = max(phi[i], co[i])
            for edge in current.link_edges:
                other = edge.other_vert(current)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        parts.append(dict(verts=count, lo=[round(v, 2) for v in plo], hi=[round(v, 2) for v in phi],
                          size=[round(phi[i] - plo[i], 2) for i in range(3)]))
    parts.sort(key=lambda p: -p['verts'])
    print('LOOSE PARTS', obj.name, len(parts))
    for part in parts[:30]:
        print('  ', part['verts'], part['size'], part['lo'])
    bm.free()
(OUT / 'inspect.json').write_text(json.dumps(report, indent=1), encoding='utf8')
