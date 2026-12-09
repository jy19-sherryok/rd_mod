"""Render an FBX for orientation checks."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

FBX = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX))
points = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
lo = Vector([min(p[i] for p in points) for i in range(3)])
hi = Vector([max(p[i] for p in points) for i in range(3)])
print('BOUNDS', [round(v, 4) for v in lo], [round(v, 4) for v in hi])
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.render.resolution_x = 1200
scene.render.resolution_y = 800
scene.world = bpy.data.worlds.new('W')
scene.world.color = (0.08, 0.08, 0.09)
camera = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
center = (lo + hi) / 2
span = max(hi - lo)
for name, direction in (('top', (0, 0, 1)), ('side', (0, -1, 0.05)), ('front', (-1, 0, 0.05))):
    camera.location = center + Vector(direction).normalized() * span * 3
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = span * 1.1
    scene.render.filepath = str(OUT / f'view-{name}.png')
    bpy.ops.render.render(write_still=True)
print('RENDERED')
