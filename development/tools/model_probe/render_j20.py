"""Render the raw J-20 blend for orientation and quality checks."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

BLEND = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(BLEND))

# Apply modifiers at viewport levels so the render matches the game budget.
dg = bpy.context.evaluated_depsgraph_get()
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    ev = obj.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(ev)
    obj.modifiers.clear()
    old = obj.data
    obj.data = mesh
    bpy.data.meshes.remove(old)

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.render.resolution_x = 1400
scene.render.resolution_y = 900
scene.world = bpy.data.worlds.new('W')
scene.world.color = (0.08, 0.08, 0.09)
camera = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
points = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == 'MESH' for c in o.bound_box]
lo = Vector([min(p[i] for p in points) for i in range(3)])
hi = Vector([max(p[i] for p in points) for i in range(3)])
center = (lo + hi) / 2
span = max(hi - lo)
print('BOUNDS', lo, hi)
for name, direction, scale in [('iso', (-1, -1, 0.5), span * 1.1), ('side', (0, -1, 0.05), span * 1.05),
                               ('top', (0, 0, 1), span * 1.05), ('front', (-1, 0, 0.05), span * 1.05)]:
    camera.location = center + Vector(direction).normalized() * span * 3
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = scale
    scene.render.filepath = str(OUT / f'j20-{name}.png')
    bpy.ops.render.render(write_still=True)
print('RENDERED')
