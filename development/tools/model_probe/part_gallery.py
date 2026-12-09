"""Render every sizable kit part in isolation for identification."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.render.resolution_x = 420
scene.render.resolution_y = 420
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new('GalleryWorld')
scene.world.color = (0.06, 0.06, 0.07)

camera_data = bpy.data.cameras.new('GalleryCamera')
camera = bpy.data.objects.new('GalleryCamera', camera_data)
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera

parts = []
for obj in sorted((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: o.name):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    size = hi - lo
    if max(size) < 0.018 and len(obj.data.polygons) < 1500:
        continue
    index = len(parts)
    parts.append(dict(index=index, name=obj.name,
                      plate=obj.name.split('.')[-1],
                      tris=sum(len(p.vertices) - 2 for p in obj.data.polygons),
                      lo=[round(v, 4) for v in lo], hi=[round(v, 4) for v in hi],
                      size=[round(v, 4) for v in size]))
    center = (lo + hi) / 2
    radius = max(size.length, 0.02)
    direction = Vector((-0.55, -0.75, 0.62)).normalized()
    camera.location = center + direction * radius * 2.4
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = radius * 1.25
    for other in bpy.data.objects:
        if other.type == 'MESH':
            other.hide_render = other is not obj
    scene.render.filepath = str(OUT / f'{index:03d}.png')
    bpy.ops.render.render(write_still=True)

(OUT / 'parts.json').write_text(json.dumps(parts, indent=2), encoding='utf8')
print('PARTS', len(parts))
