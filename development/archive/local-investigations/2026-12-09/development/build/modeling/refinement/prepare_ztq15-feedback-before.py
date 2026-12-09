"""Prepare the ZTQ-15 Armored Warfare model for Red Dragon.

Source: Sketchfab "ZTQ-15 (Armored Warfare)" by KojfDiscord (CC BY 4.0), OBJ
export. The OBJ is a whole-vehicle mesh split into named parts; this script
groups them into chassis / turret / gun, separates the twelve road wheels from
the suspension meshes, converts the running gear into game pivots and exports
an embedded-texture FBX.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

SOURCE, OUT = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(SOURCE), forward_axis='NEGATIVE_Z', up_axis='Y')
scene = bpy.context.scene
bpy.context.view_layer.update()


def bounds(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    return lo, hi


objects = [o for o in bpy.data.objects if o.type == 'MESH']
print('imported', len(objects), 'meshes', sum(len(o.data.polygons) for o in objects), 'polygons')


def pick(*tokens):
    return [o for o in objects if any(token in o.name for token in tokens)]


hull = pick('ztq-15--ztq-15_4', 'skirt_skinned', '_hull_')
turret = pick('_turret_ztq-15_7', 'aps_turret', 'smokecaps_turret', 'cage_turret', 'coaxgun',
              'antenna01', '_turret_ztq-15_1', '_turret_ztq-15_2')
gun = pick('cannon_zpl-151_9', 'cannonbase_zpl-151', 'cannonbase_skinned')
tracks = pick('tread_left', 'tread_right')
suspension = pick('suspension_left', 'suspension_right')
used = {o.name for o in hull + turret + gun + tracks + suspension}
for obj in objects:
    if obj.name not in used:
        # Remaining turret ERA blocks follow the turret.
        if 'era' in obj.name and 'turret' in obj.name:
            turret.append(obj)
        else:
            hull.append(obj)
print('groups hull', len(hull), 'turret', len(turret), 'gun', len(gun), 'tracks', len(tracks))

# The visible wheels are in the hull's wheel-atlas material. Suspension
# meshes contain the non-rotating arms and stay on Chassis.
wheel_source = next(o for o in hull if 'ztq-15--ztq-15_4' in o.name)
wheel_slots = {i for i, mat in enumerate(wheel_source.data.materials)
               if any(n.type == 'TEX_IMAGE' and n.image and '23e59469' in n.image.filepath
                      for n in mat.node_tree.nodes)}
assert wheel_slots
stations = [2.57, 1.81, 1.07, 0.34, -0.49, -1.42, -2.36, -2.96]
wheels = []
for side, sign in [('G', 1), ('D', -1)]:
    for index, station in enumerate(stations, 1):
        bpy.ops.object.select_all(action='DESELECT')
        wheel_source.select_set(True)
        bpy.context.view_layer.objects.active = wheel_source
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(wheel_source.data)
        for face in bm.faces:
            center = wheel_source.matrix_world @ face.calc_center_median()
            nearest = min(range(len(stations)), key=lambda i: abs(center.y - stations[i]))
            face.select_set(face.material_index in wheel_slots and center.x * sign > 1.05
                            and nearest == index - 1)
        bmesh.update_edit_mesh(wheel_source.data)
        before = set(bpy.data.objects)
        bpy.ops.mesh.separate(type='SELECTED')
        bpy.ops.object.mode_set(mode='OBJECT')
        separated = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        assert len(separated) == 1, (side, index)
        wheel = separated[0]
        wheel.name = f'Roue_{side}{index}'
        wheels.append((side, index, station, wheel))
        print('visible wheel', side, index, len(wheel.data.vertices))

# Harmonize the paint atlases while preserving their UV detail and shading.
import numpy as np
for image in bpy.data.images:
    if not image.has_data or 'id_diffuse_' not in image.name or '23e59469' in image.name or '813a5c13' in image.name:
        continue
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(-1, 4)
    light = pixels[:, :3] @ np.array([0.2126, 0.7152, 0.0722])
    eligible = light > 0.12
    median = float(np.median(light[eligible])) if eligible.any() else 0.3
    shade = np.clip(light / max(median, 0.01), 0, 2.0)
    pixels[:, :3] = np.clip(shade[:, None] * np.array([0.25, 0.31, 0.19]), 0, 1)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = str(OUT / (Path(image.name).stem + '-green.png'))
    image.file_format = 'PNG'
    image.save()
    image.pack()

# Rotate the whole vehicle so the nose points +X, then scale to game units.
rotation = Matrix.Rotation(math.pi / 2, 4, 'Z')
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    obj.matrix_world = rotation @ obj.matrix_world
bpy.context.view_layer.update()

all_points = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
lo = Vector([min(p[i] for p in all_points) for i in range(3)])
hi = Vector([max(p[i] for p in all_points) for i in range(3)])
length = hi.x - lo.x
scale = 20.0 / length
print('raw length', round(length, 3), 'scale', round(scale, 4))
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    obj.matrix_world = Matrix.Scale(scale, 4) @ obj.matrix_world
bpy.context.view_layer.update()
all_points = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
lo = Vector([min(p[i] for p in all_points) for i in range(3)])
hi = Vector([max(p[i] for p in all_points) for i in range(3)])
shift = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    obj.matrix_world = Matrix.Translation(shift) @ obj.matrix_world
bpy.ops.object.select_all(action='DESELECT')
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    obj.select_set(True)
bpy.context.view_layer.objects.active = [o for o in bpy.data.objects if o.type == 'MESH'][0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.context.view_layer.update()
all_points = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
lo = Vector([min(p[i] for p in all_points) for i in range(3)])
hi = Vector([max(p[i] for p in all_points) for i in range(3)])
print('FINAL BOUNDS', [round(v, 3) for v in lo], [round(v, 3) for v in hi])


def join(objects, name):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = name
    return joined


hull_mesh = join(hull + [o for o in suspension if o not in [w[3] for w in wheels]], 'Chassis_geometry')
turret_mesh = join(turret, 'Tourelle_01_geometry')
gun_mesh = join(gun, 'Canon_01_geometry')
track_left = next(o for o in tracks if 'left' in o.name)
track_right = next(o for o in tracks if 'right' in o.name)
track_left.name = 'Chenille_Gauche_01'
track_right.name = 'Chenille_Droite_01'

# Remove the untextured helper material slot list if any and keep the imported set.
for obj in (hull_mesh, turret_mesh, gun_mesh):
    obj.data.materials  # keep imported textures


def pivot(name, location, parent=None):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty.parent = parent
    empty.location = location - (parent.matrix_world.translation if parent else Vector())
    bpy.context.view_layer.update()
    return empty


def parent_keep(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    obj.matrix_world = world
    return obj


chassis = pivot('Chassis', Vector((0, 0, 0)))
parent_keep(hull_mesh, chassis)

# Turret ring centre and gun trunnion from the grouped geometry.
turret_lo, turret_hi = bounds(turret_mesh)
ring = Vector(((turret_lo.x + turret_hi.x) / 2, 0.0, turret_lo.z))
turret_pivot = pivot('Tourelle_01', ring, chassis)
parent_keep(turret_mesh, turret_pivot)
gun_lo, gun_hi = bounds(gun_mesh)
trunnion = Vector(((gun_lo.x + gun_hi.x) / 2, 0.0, (gun_lo.z + gun_hi.z) / 2))
axis = pivot('Axe_Canon_01', trunnion, turret_pivot)
canon = pivot('Canon_01', trunnion, axis)
parent_keep(gun_mesh, canon)
muzzle = pivot('Fx_Tourelle1_Tir_01', Vector((gun_hi.x, 0.0, (gun_lo.z + gun_hi.z) / 2)), canon)

# Tracks: the mesh itself carries the game's track node name.
parent_keep(track_left, chassis)
parent_keep(track_right, chassis)

# Wheels.
for side, index, raw_y, wheel in wheels:
    wheel_lo, wheel_hi = bounds(wheel)
    center = Vector(((wheel_lo.x + wheel_hi.x) / 2, (wheel_lo.y + wheel_hi.y) / 2,
                     (wheel_lo.z + wheel_hi.z) / 2))
    elevation = pivot(f'Roue_Elev_{side}{index}', center, chassis)
    parent_keep(wheel, elevation)
    world = wheel.matrix_world.copy()
    wheel.data.transform(world)
    wheel.matrix_world = Matrix.Translation(center)
    wheel.data.transform(Matrix.Translation(-center))

# Effect attachment points.
effects = {'Fx_Moteur': (-hi.x + 0.3, 0.0, 1.0), 'Fx_Incendie': (0.0, 0.0, 0.5),
           'Fx_Stress_01': (0.0, 0.4, 1.2), 'Fx_Stress_02': (0.0, -0.4, 1.2),
           'Fx_Fumee_Chenille_D1': (-hi.x + 0.4, -0.8, 0.1),
           'Fx_Fumee_Chenille_G1': (-hi.x + 0.4, 0.8, 0.1)}
for name, coordinates in effects.items():
    pivot(name, Vector(coordinates), chassis)

def decimate(obj, ratio):
    modifier = obj.modifiers.new('Reduce', 'DECIMATE')
    modifier.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


decimate(hull_mesh, 0.09)
decimate(turret_mesh, 0.09)
decimate(gun_mesh, 0.60)
decimate(track_left, 0.05)
decimate(track_right, 0.05)
for _, _, _, wheel in wheels:
    decimate(wheel, 0.25)

for obj in bpy.data.objects:
    if obj.type == 'MESH':
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()

scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.01
triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                for face in obj.data.polygons)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'ztq15.blend'))

to_fbx = axis_conversion(to_forward='-Z', to_up='Y').to_4x4()
to_blender = to_fbx.inverted()
bpy.context.view_layer.update()
objects = list(bpy.data.objects)
worlds = {obj: obj.matrix_world.copy() for obj in objects}
rebased = {obj: world @ to_blender for obj, world in worlds.items()}


def depth(obj):
    return 0 if obj.parent is None else 1 + depth(obj.parent)


for obj in sorted(objects, key=depth):
    if obj.type == 'MESH':
        obj.data.transform(to_fbx)
    obj.matrix_world = rebased[obj]
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(OUT / 'ztq15.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, path_mode='COPY', embed_textures=True)
print('EXPORTED', triangles, 'triangles')



