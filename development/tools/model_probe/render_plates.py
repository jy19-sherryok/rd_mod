"""Render each MakerWorld GLB plate from above and report its objects."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

report = {}
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(plate))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    rows = []
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for obj in meshes:
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        for i in range(3):
            lo[i] = min(lo[i], min(c[i] for c in corners))
            hi[i] = max(hi[i], max(c[i] for c in corners))
        rows.append(dict(name=obj.name, parent=obj.parent.name if obj.parent else None,
                         verts=len(obj.data.vertices),
                         tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                         mats=[m.name if m else None for m in obj.data.materials]))
    for obj in meshes:
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        rows[[r['name'] for r in rows].index(obj.name)].update(
            lo=[round(min(c[i] for c in corners), 4) for i in range(3)],
            hi=[round(max(c[i] for c in corners), 4) for i in range(3)])
    report[plate.name] = dict(objects=rows, lo=[round(v, 4) for v in lo], hi=[round(v, 4) for v in hi])

    # Orthographic top view framed on the plate bounds.
    center = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2]))
    span = max(hi[0] - lo[0], hi[1] - lo[1]) * 1.15
    bpy.ops.object.camera_add(location=(center.x, center.y, hi[2] + span))
    camera = bpy.context.object
    camera.rotation_euler = (0, 0, 0)
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = span
    bpy.context.scene.camera = camera
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_shadows = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new('PlateWorld')
    scene.world.color = (0.05, 0.05, 0.06)
    scene.render.filepath = str(OUT / (plate.stem + '.png'))
    bpy.ops.render.render(write_still=True)

(OUT / 'plates.json').write_text(json.dumps(report, indent=2), encoding='utf8')
for name, data in report.items():
    tris = sum(r['tris'] for r in data['objects'])
    print('PLATE', name, 'objects', len(data['objects']), 'tris', tris,
          'bounds', data['lo'], data['hi'])
