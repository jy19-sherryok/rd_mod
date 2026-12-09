"""Render the prepared model for visual checks."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

BLEND = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(BLEND))

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.render.resolution_x = 1200
scene.render.resolution_y = 800
scene.world = bpy.data.worlds.new('W') if not scene.world else scene.world
scene.world.color = (0.08, 0.08, 0.09)
camera = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
center = Vector((0.0, 0.0, 3.5))
for view, direction, scale in [('iso', (-0.9, -1, 0.5), 24.0), ('side', (0, -1, 0.06), 21.0),
                               ('front', (-1, 0, 0.06), 13.0), ('top', (0, 0, 1), 21.0)]:
    camera.location = center + Vector(direction).normalized() * 60
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = scale
    scene.render.filepath = str(OUT / f'model-{view}.png')
    bpy.ops.render.render(write_still=True)
print('RENDERED')
