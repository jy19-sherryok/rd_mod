"""Place the deck at the tub rim height and render the hull with turret."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

SOURCE = Path(sys.argv[sys.argv.index('--') + 1])
OUT = Path(sys.argv[sys.argv.index('--') + 2])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))
parts = {p['index']: p for p in json.loads((SOURCE.parents[1] / 'parts/parts.json').read_text(encoding='utf8'))}


def obj(index):
    return bpy.data.objects[parts[index]['name']]


def bbox(index):
    o = obj(index)
    corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    return lo, hi


def move(index, delta):
    o = obj(index)
    o.matrix_world = Matrix.Translation(Vector(delta)) @ o.matrix_world
    bpy.context.view_layer.update()


def center_to(index, target):
    lo, hi = bbox(index)
    move(index, Vector(target) - (lo + hi) / 2)


def align(index, value, axis, use_hi=False):
    lo, hi = bbox(index)
    delta = [0.0, 0.0, 0.0]
    delta[axis] = value - (hi[axis] if use_hi else lo[axis])
    move(index, delta)


def align_center(index, value, axis):
    lo, hi = bbox(index)
    delta = [0.0, 0.0, 0.0]
    delta[axis] = value - (lo[axis] + hi[axis]) / 2
    move(index, delta)


center_to(53, (0, 0, 0.02065))
lower = bbox(53)
print('LOWER', [round(v, 4) for v in lower[0]], [round(v, 4) for v in lower[1]])

# Rim height of the tub walls in the deck region.
mesh = obj(53).data
matrix = obj(53).matrix_world
pts = np.array([matrix @ v.co for v in mesh.vertices])
region = pts[(np.abs(pts[:, 1]) > 0.020) & (pts[:, 0] > -0.04) & (pts[:, 0] < 0.09)]
rim = float(np.percentile(region[:, 2], 90))
print('RIM', round(rim, 4))

align_center(21, -0.0522 + 0.0745, 0)
align_center(21, 0, 1)
align(21, rim, 2)
print('DECK', [round(v, 4) for v in bbox(21)[0]], [round(v, 4) for v in bbox(21)[1]])

align(69, 0.0972, 0, use_hi=True)
align_center(69, 0, 1)
align(69, rim + 0.0073, 2)

center_to(34, (0.008, 0, rim + 0.009))

# Fenders: long stowage boxes mounted on the flanks, just below the deck.
align(0, 0.0972, 0, use_hi=True)
align_center(0, 0.0278 + 0.009, 1)
align(0, rim - 0.004, 2)
align(1, 0.0972, 0, use_hi=True)
align_center(1, -0.0278 - 0.009, 1)
align(1, rim - 0.004, 2)

keep = {53, 21, 69, 34, 0, 1}
for index, part in parts.items():
    bpy.data.objects[part['name']].hide_render = index not in keep

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.render.resolution_x = 1200
scene.render.resolution_y = 800
scene.world = bpy.data.worlds.new('W')
scene.world.color = (0.08, 0.08, 0.09)
camera = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
bpy.context.collection.objects.link(camera)
camera.data.type = 'ORTHO'
scene.camera = camera
center = Vector((0.0, 0.0, 0.03))
for view, direction, scale in [('iso', (-0.8, -1, 0.5), 0.28), ('side', (0, -1, 0.08), 0.24),
                               ('front', (-1, 0, 0.08), 0.2), ('top', (0, 0, 1), 0.24)]:
    camera.location = center + Vector(direction).normalized() * 0.6
    camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = scale
    scene.render.filepath = str(OUT / f'assembly-{view}.png')
    bpy.ops.render.render(write_still=True)
print('RENDERED')
