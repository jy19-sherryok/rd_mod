"""Inspect the prepared ZTZ-100 blend: hierarchy, bounds and triangle counts."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

BLEND = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
bpy.ops.wm.open_mainfile(filepath=str(BLEND))
rows = []
lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    for i in range(3):
        lo[i] = min(lo[i], min(c[i] for c in corners))
        hi[i] = max(hi[i], max(c[i] for c in corners))
    rows.append(dict(name=obj.name, parent=obj.parent.name if obj.parent else None,
                     tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                     lo=[round(min(c[i] for c in corners), 4) for i in range(3)],
                     hi=[round(max(c[i] for c in corners), 4) for i in range(3)]))
print('MESHES', len(rows), 'TRIS', sum(r['tris'] for r in rows))
print('BOUNDS', [round(v, 4) for v in lo], [round(v, 4) for v in hi],
      'SIZE', [round(hi[i] - lo[i], 4) for i in range(3)])
for name in ('Chassis', 'Tourelle_01', 'Axe_Canon_01', 'Canon_01', 'Tourelle_02', 'Axe_Canon_02',
             'Canon_02', 'Fx_Tourelle1_Tir_01', 'Fx_Tourelle2_Tir_01'):
    obj = bpy.data.objects.get(name)
    print(name, 'parent=', obj.parent.name if obj and obj.parent else None,
          'loc=', [round(v, 4) for v in obj.matrix_world.translation] if obj else None)
for row in sorted(rows, key=lambda r: -r['tris'])[:12]:
    print(f"{row['tris']:6d} {row['name'][:35]:35s} parent={row['parent']} size="
          f"{[round(row['hi'][i] - row['lo'][i], 4) for i in range(3)]}")
(OUT / 'build-inspect.json').write_text(json.dumps(dict(rows=rows, bounds=[list(lo), list(hi)]), indent=1),
                                        encoding='utf8')
