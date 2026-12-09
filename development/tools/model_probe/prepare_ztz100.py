"""Assemble the ZTZ-100 print kit into a Red Dragon unit model.

Source: MakerWorld design 1775345 "ztz-100战车（百式）—沙漠迷彩皮肤版" by
wannawow (Standard Digital File License, personal use).  The kit is a 1:35
multi-part print layout; the hull tub, upper deck, rear engine deck, turret
and gun are recovered from the plate GLBs, while the running gear is rebuilt
as independent game pivots alongside the printed side skirts.

Run in Blender with the GLB directory and output directory after --.
"""

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

SOURCE, OUT = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:])
OUT.mkdir(parents=True, exist_ok=True)
PARTS = json.loads((OUT / 'parts.json').read_text(encoding='utf8'))
BY_INDEX = {part['index']: part for part in PARTS}
SCALE = 100.0

bpy.ops.wm.read_factory_settings(use_empty=True)
for plate in sorted(SOURCE.glob('input_plate_*.glb')):
    bpy.ops.import_scene.gltf(filepath=str(plate))


def object_of(index):
    return bpy.data.objects[BY_INDEX[index]['name']]


def bounds(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    return lo, hi


def move(index, delta):
    obj = object_of(index)
    obj.matrix_world = Matrix.Translation(Vector(delta)) @ obj.matrix_world
    bpy.context.view_layer.update()


def center_to(index, target):
    lo, hi = bounds(object_of(index))
    move(index, Vector(target) - (lo + hi) / 2)


def align(index, value, axis, use_hi=False):
    lo, hi = bounds(object_of(index))
    delta = [0.0, 0.0, 0.0]
    delta[axis] = value - (hi[axis] if use_hi else lo[axis])
    move(index, delta)


def align_center(index, value, axis):
    lo, hi = bounds(object_of(index))
    delta = [0.0, 0.0, 0.0]
    delta[axis] = value - (lo[axis] + hi[axis]) / 2
    move(index, delta)


# --- Assemble the printed hull ------------------------------------------------
center_to(53, (0, 0, 0.02065))
lower = bounds(object_of(53))
RIM = 0.0322

align_center(21, -0.0522 + 0.0745, 0)
align_center(21, 0, 1)
align(21, RIM, 2)

align(69, 0.0972, 0, use_hi=True)
align_center(69, 0, 1)
align(69, RIM + 0.0073, 2)

center_to(34, (0.008, 0, RIM + 0.0073 + 0.009))

FENDER_Y = lower[1][1] + 0.009
align(0, 0.0972, 0, use_hi=True)
align_center(0, FENDER_Y, 1)
align(0, RIM - 0.004, 2)
align(1, 0.0972, 0, use_hi=True)
align_center(1, -FENDER_Y, 1)
align(1, RIM - 0.004, 2)

for skirt, side in ((123, 1), (124, -1)):
    align(skirt, 0.0972, 0, use_hi=True)
    align_center(skirt, side * (lower[1][1] + 0.014), 1)
    align(skirt, RIM - 0.010, 2)

# Lift the hull so the running gear reaches the ground.
GROUND = 0.0105
HULL = [53, 21, 69, 34]
for index in HULL:
    move(index, (0, 0, GROUND))

KEEP = {BY_INDEX[index]['name'] for index in HULL}
for obj in list(bpy.data.objects):
    if obj.type == 'MESH' and obj.name not in KEEP:
        bpy.data.objects.remove(obj, do_unlink=True)

# Freeze the printed transforms into the meshes and join by role.
for name in KEEP:
    obj = bpy.data.objects[name]
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)


def join(names, target_name):
    objects = [bpy.data.objects[name] for name in names]
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = target_name
    return joined


hull = join([BY_INDEX[i]['name'] for i in (53, 21, 69)], 'Chassis_geometry')
turret = join([BY_INDEX[34]['name']], 'Turret_geometry')


def decimate(obj, ratio):
    modifier = obj.modifiers.new('Reduce triangles', 'DECIMATE')
    modifier.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


decimate(hull, 0.13)
decimate(turret, 0.58)

# Split the gun from the turret shell so it can elevate on its own pivot.
SPLIT_X = -0.0015
gun = turret.copy()
gun.data = turret.data.copy()
gun.name = 'Gun_geometry'
bpy.context.collection.objects.link(gun)
for obj, clear_inner, clear_outer in ((turret, True, False), (gun, False, True)):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bisect(plane_co=(SPLIT_X, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0),
                        clear_inner=clear_inner, clear_outer=clear_outer)
    bpy.ops.object.mode_set(mode='OBJECT')

gun_lo, gun_hi = bounds(gun)
TRUNNION = Vector((0.0, (gun_lo.y + gun_hi.y) / 2, (gun_lo.z + gun_hi.z) / 2))
MUZZLE = Vector((gun_lo.x, TRUNNION.y, TRUNNION.z))

# --- Running gear -------------------------------------------------------------
paint_colors = [(0.31, 0.36, 0.24), (0.50, 0.48, 0.32), (0.19, 0.25, 0.17)]


def material(name, colors, patterned=False, roughness=0.76):
    image = bpy.data.images.new(name, width=64, height=64, alpha=False)
    rng = random.Random(99)
    cells = [[rng.choices(colors, weights=[6, 3, 2])[0] if patterned else colors[0]
              for _ in range(8)] for _ in range(8)]
    pixels = []
    for y in range(64):
        for x in range(64):
            color = cells[(y // 8) % 8][((x + (y // 4) * 3) // 8) % 8]
            light = rng.uniform(0.91, 1.04)
            pixels.extend((*[min(1.0, channel * light) for channel in color], 1.0))
    image.pixels.foreach_set(pixels)
    image.filepath_raw = str(OUT / f'{name}.png')
    image.file_format = 'PNG'
    image.save()
    image.pack()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*colors[0], 1)
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = roughness
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    node.interpolation = 'Closest'
    mat.node_tree.links.new(node.outputs['Color'], shader.inputs['Base Color'])
    return mat


paint = material('ztz100_camo', paint_colors, True)
metal = material('ztz100_track_steel', [(0.23, 0.24, 0.21)])
rubber = material('ztz100_tire', [(0.14, 0.15, 0.14)])
glass = material('ztz100_optics', [(0.11, 0.20, 0.22)])

# Retexture the kit parts with the generated materials.
for obj in (hull, turret, gun):
    obj.data.materials.clear()
    obj.data.materials.append(paint)
    for polygon in obj.data.polygons:
        polygon.material_index = 0

bpy.context.view_layer.update()
hull_lo, hull_hi = bounds(hull)


def mesh_from(name, parent, points, faces, mat):
    data = bpy.data.meshes.new(name)
    origin = parent.matrix_world.translation if parent else Vector()
    data.from_pydata([v - origin for v in points], [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(mat)
    uv = data.uv_layers.new(name='UVMap').data
    for face in data.polygons:
        axis = max(range(3), key=lambda index: abs(face.normal[index]))
        u, v = [index for index in range(3) if index != axis]
        for loop_id in face.loop_indices:
            point = points[data.loops[loop_id].vertex_index]
            uv[loop_id].uv = (point[u] * 0.11, point[v] * 0.11)
    return obj


def ring(name, parent, center, radius, width, mat, segments=20, axis='Y'):
    points = []
    for side in (-width / 2, width / 2):
        for i in range(segments):
            angle = math.tau * i / segments
            if axis == 'Y':
                points.append(center + Vector((radius * math.cos(angle), side, radius * math.sin(angle))))
            else:
                points.append(center + Vector((radius * math.cos(angle), radius * math.sin(angle), side)))
    faces = [(i, i + segments, (i + 1) % segments + segments, (i + 1) % segments) for i in range(segments)]
    faces.extend([tuple(range(segments)), tuple(reversed(range(segments, 2 * segments)))])
    return mesh_from(name, parent, points, faces, mat)


def box(name, parent, center, extents, mat):
    dx, dy, dz = (value / 2 for value in extents)
    points = [center + Vector((sx * dx, sy * dy, sz * dz))
              for sy in (-1, 1) for sz in (-1, 1) for sx in (-1, 1)]
    return mesh_from(name, parent, points,
                     [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3),
                      (0, 4, 6, 2), (1, 3, 7, 5)], mat)


def pivot(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location - (parent.matrix_world.translation if parent else Vector())
    bpy.context.view_layer.update()
    return obj


def join_rigid(node):
    name, parent = node.name, node.parent
    children = list(node.children)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in children:
        obj.select_set(True)
    merged = children[0]
    bpy.context.view_layer.objects.active = merged
    bpy.ops.object.join()
    world = merged.matrix_world.copy()
    merged.parent = parent
    merged.matrix_world = world
    bpy.data.objects.remove(node, do_unlink=True)
    merged.name = name


chassis = pivot('Chassis', Vector((0, 0, 0)))


def parent_keep(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    obj.matrix_world = world
    return obj


parent_keep(hull, chassis)
hull.name = 'Chassis_geometry'

turret_lift = RIM + GROUND + 0.0073
turret_pivot = pivot('Tourelle_01', Vector((0.008, 0, turret_lift)), chassis)
parent_keep(turret, turret_pivot)
turret.name = 'Tourelle_01_geometry'
gun_axis = pivot('Axe_Canon_01', Vector((TRUNNION.x, TRUNNION.y, TRUNNION.z)), turret_pivot)
canon1 = pivot('Canon_01', Vector((TRUNNION.x, TRUNNION.y, TRUNNION.z)), gun_axis)
parent_keep(gun, canon1)
gun.name = 'Canon_01_geometry'
muzzle = pivot('Fx_Tourelle1_Tir_01', MUZZLE, canon1)

# Remote weapon station on the turret roof.
rws_center = Vector((0.006, 0.010, turret_lift + 0.0185))
tourelle2 = pivot('Tourelle_02', rws_center, turret_pivot)
axis2 = pivot('Axe_Canon_02', rws_center + Vector((0, 0, 0.003)), tourelle2)
canon2 = pivot('Canon_02', rws_center + Vector((0, 0, 0.003)), axis2)
box('RWS_receiver', canon2, rws_center + Vector((0.002, 0, 0.003)), (0.008, 0.008, 0.006), metal)
box('RWS_barrel', canon2, rws_center + Vector((-0.012, 0, 0.003)), (0.018, 0.0022, 0.0022), metal)
pivot('Fx_Tourelle2_Tir_01', rws_center + Vector((-0.021, 0, 0.003)), canon2)
box('Sight_glass', turret_pivot, rws_center + Vector((0.008, 0.014, -0.001)), (0.004, 0.006, 0.005), glass)

# Road wheels: six stations per side, matching the printed hull.
WHEEL_Y = 0.0335
RADIUS = 0.0095
wheel_stations = [0.078, 0.048, 0.018, -0.012, -0.042, -0.072]
for side, sign in (('D', -1), ('G', 1)):
    lateral = sign * WHEEL_Y
    for index, x in enumerate(wheel_stations, 1):
        center = Vector((x, lateral, GROUND + RADIUS - 0.0005))
        elevation = pivot(f'Roue_Elev_{side}{index}', center, chassis)
        spin = pivot(f'Roue_{side}{index}', center, elevation)
        ring(f'Tire_{side}{index}', spin, center, RADIUS, 0.010, rubber)
        ring(f'Rim_{side}{index}', spin, center + Vector((0, sign * 0.004, 0)), RADIUS * 0.78, 0.003, paint, 16)
        ring(f'Hub_{side}{index}', spin, center + Vector((0, sign * 0.006, 0)), RADIUS * 0.32, 0.003, metal, 12)
        join_rigid(spin)

# Drive sprockets and idlers.
for side, sign in (('D', -1), ('G', 1)):
    lateral = sign * WHEEL_Y
    for name, x, radius in ((f'Sprocket_{side}', 0.090, 0.0105), (f'Idler_{side}', -0.088, 0.0095)):
        center = Vector((x, lateral, GROUND + 0.012))
        elevation = pivot(f'Roue_Elev_{side}_{name}', center, chassis)
        spin = pivot(f'Roue_{side}_{name}', center, elevation)
        ring(name, spin, center, radius, 0.010, metal, 14)
        join_rigid(spin)

# Track belts around the wheels.
track_outline = [(0.098, 0.006), (0.095, 0.022), (0.070, 0.030), (-0.060, 0.030),
                 (-0.086, 0.024), (-0.100, 0.012), (-0.098, 0.0), (-0.070, 0.0),
                 (0.060, 0.0), (0.094, 0.002)]
for side, sign in (('D', -1), ('G', 1)):
    lateral = sign * WHEEL_Y
    belt = pivot(f'Chenille_{"Droite" if side == "D" else "Gauche"}_01', Vector((0, 0, 0)), chassis)
    center_x, center_z = 0.0, 0.012
    inner = [(x + (center_x - x) * 0.03, z + (center_z - z) * 0.10) for x, z in track_outline]
    points = []
    for ring_points, offset in ((inner, -0.0045), (track_outline, -0.0045),
                                (track_outline, 0.0045), (inner, 0.0045)):
        for x, z in ring_points:
            points.append(Vector((x, lateral + offset, z + GROUND)))
    count = len(track_outline)
    faces = []
    for band in range(3):
        for i in range(count):
            j = (i + 1) % count
            a, b = band * count, (band + 1) * count
            faces.append((a + i, a + j, b + j, b + i))
    faces.append(tuple(reversed(range(count))))
    faces.append(tuple(3 * count + i for i in range(count)))
    mesh_from(f'{belt.name}_geometry', belt, points, faces, metal)
    for x in range(-9, 10, 2):
        box(f'Tread_{side}_{x}', belt, Vector((x / 100.0, lateral, GROUND + 0.0)),
            (0.008, 0.009, 0.003), metal)
    join_rigid(belt)

for name, coordinates in {'Fx_Moteur': (0.088, 0.020, 0.030), 'Fx_Incendie': (0.050, 0.014, 0.0),
                          'Fx_Stress_01': (0.010, 0.018, 0.020), 'Fx_Stress_02': (0.040, 0.018, 0.020),
                          'Fx_Fumee_Chenille_D1': (0.080, 0.030, 0.004),
                          'Fx_Fumee_Chenille_G1': (0.080, -0.030, 0.004)}.items():
    pivot(name, Vector((coordinates[0], coordinates[1], coordinates[2] + GROUND)), chassis)

# --- Materials, normals and export -------------------------------------------
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()

scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.01

# Match the original Red Dragon model's authoring size: the FBX exporter
# applies the 1 cm scene scale, so a 0.19 m print model becomes 19 units.
chassis.matrix_world = Matrix.Scale(SCALE, 4) @ chassis.matrix_world
bpy.context.view_layer.update()

triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                for face in obj.data.polygons)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'ztz100.blend'))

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
bpy.ops.export_scene.fbx(filepath=str(OUT / 'ztz100.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, path_mode='COPY', embed_textures=True)

# Restore authoring coordinates and render the card.
for obj in sorted(objects, key=depth):
    if obj.type == 'MESH':
        obj.data.transform(to_blender)
    obj.matrix_world = worlds[obj]
bpy.context.view_layer.update()
bpy.ops.object.camera_add(location=(1.9, -1.7, 1.0))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 0.28)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 1.9
scene.camera = camera
for xyz, watts, size in [((1.0, -0.8, 1.5), 430, 1.2), ((-0.6, 0.7, 1.1), 310, 1.0), ((-0.7, -0.4, 0.6), 90, 0.9)]:
    bpy.ops.object.light_add(type='AREA', location=xyz)
    lamp = bpy.context.object
    lamp.rotation_euler = (Vector((0, 0, 0.2)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.data.energy = watts
    lamp.data.size = size
if scene.world:
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = 0.45
scene.render.engine = 'CYCLES'
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = 656
scene.render.resolution_y = 336
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = str(OUT / 'ztz100-card.png')
bpy.ops.render.render(write_still=True)

(OUT / 'probe_asset.json').write_text(json.dumps({
    'author': 'wannawow', 'license': 'Standard Digital File License (personal use)',
    'source': 'https://makerworld.com/zh/models/1775345', 'triangles': triangles,
    'wheel_pivots_per_side': len(wheel_stations), 'authoring_scale': SCALE}, indent=2), encoding='utf8')
print(f'Exported {triangles} triangles to {OUT}')





