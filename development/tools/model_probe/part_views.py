"""Render selected kit parts from four angles into one image per part."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
INDICES = [int(v) for v in sys.argv[sys.argv.index('--') + 3].split(',')]
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))
meta = json.loads((SOURCE.parents[1] / 'parts/parts.json').read_text(encoding='utf8'))
by_index = {p['index']: p for p in meta}

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.render.resolution_x = 460
scene.render.resolution_y = 460
scene.world = bpy.data.worlds.new('W')
scene.world.color = (0.07, 0.07, 0.08)
camera = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera

views = {
    'iso': Vector((-0.55, -0.75, 0.55)),
    'front': Vector((-1, 0, 0.12)),
    'side': Vector((0, -1, 0.12)),
    'top': Vector((0, 0, 1)),
}

for index in INDICES:
    info = by_index[index]
    obj = bpy.data.objects[info['name']]
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    size = hi - lo
    center = (lo + hi) / 2
    radius = max(size.length, 0.03)
    for other in bpy.data.objects:
        if other.type == 'MESH':
            other.hide_render = other is not obj
    for view, direction in views.items():
        camera.location = center + direction.normalized() * radius * 2.5
        camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
        camera.data.ortho_scale = radius * 1.15
        scene.render.filepath = str(OUT / f'{index:03d}-{view}.png')
        bpy.ops.render.render(write_still=True)
    print('PART', index, info['name'], info['size'])
