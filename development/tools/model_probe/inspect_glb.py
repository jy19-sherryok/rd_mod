"""Import the downloaded MakerWorld GLB plates and report objects."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(plate))
    added = [o for o in bpy.data.objects if o not in before]
    print('PLATE', plate.name, 'objects', len(added))

rows = []
for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    rows.append(dict(name=obj.name, parent=obj.parent.name if obj.parent else None,
                     verts=len(obj.data.vertices), tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                     mats=[m.name if m else None for m in obj.data.materials],
                     lo=[round(v, 3) for v in lo], hi=[round(v, 3) for v in hi],
                     size=[round(hi[i] - lo[i], 3) for i in range(3)]))
rows.sort(key=lambda r: -r['tris'])
(OUT / 'glb-objects.json').write_text(json.dumps(rows, indent=2), encoding='utf8')
print('MESHES', len(rows), 'TRIS', sum(r['tris'] for r in rows))
for r in rows[:80]:
    print(f"{r['tris']:7d} {r['name'][:40]:40s} size={r['size']} lo={r['lo']} hi={r['hi']} mats={r['mats']}")
