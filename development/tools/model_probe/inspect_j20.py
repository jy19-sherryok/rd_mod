"""Inspect the downloaded J-20 blend: objects, sizes, materials and images."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

BLEND = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(BLEND))

rows = []
lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for obj in bpy.data.objects:
    row = dict(name=obj.name, type=obj.type, parent=obj.parent.name if obj.parent else None,
               location=[round(v, 4) for v in obj.matrix_world.translation])
    if obj.type == 'MESH':
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        for i in range(3):
            lo[i] = min(lo[i], min(c[i] for c in corners))
            hi[i] = max(hi[i], max(c[i] for c in corners))
        row.update(tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                   verts=len(obj.data.vertices),
                   size=[round(max(c[i] for c in corners) - min(c[i] for c in corners), 4) for i in range(3)],
                   materials=[m.name if m else None for m in obj.data.materials])
    rows.append(row)

print('OBJECTS', len(rows), 'MESH_TRIS', sum(r.get('tris', 0) for r in rows))
print('BOUNDS', [round(v, 3) for v in lo], [round(v, 3) for v in hi],
      'SIZE', [round(hi[i] - lo[i], 3) for i in range(3)])
for row in sorted(rows, key=lambda r: -r.get('tris', 0))[:25]:
    print(f"{row.get('tris', 0):8d} {row['type']:8s} {row['name'][:40]:40s} parent={row['parent']} "
          f"size={row.get('size')} mats={row.get('materials')}")

materials = []
for mat in bpy.data.materials:
    images = []
    if mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image:
                images.append(dict(name=node.image.name, path=node.image.filepath,
                                   size=list(node.image.size), packed=bool(node.image.packed_file)))
    materials.append(dict(name=mat.name, images=images, blend=mat.blend_method))
print('MATERIALS', json.dumps(materials, ensure_ascii=False)[:3000])
print('IMAGES', [(i.name, i.filepath, list(i.size), bool(i.packed_file)) for i in bpy.data.images][:20])
print('ACTIONS', [a.name for a in bpy.data.actions][:10])
print('ARMATURES', [o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
(OUT / 'inspect.json').write_text(json.dumps(dict(rows=rows, materials=materials,
                                                   images=[(i.name, i.filepath, list(i.size), bool(i.packed_file))
                                                           for i in bpy.data.images]), indent=1), encoding='utf8')
