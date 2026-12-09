"""Assemble Xdhsqj's CC BY 4.0 ZTZ-99A STL files for Red Dragon.

Run in Blender with the extracted STL directory and output directory after --.
The printing assembly includes a solid molded track. Game tracks and individual
wheel meshes replace those pieces so the native wheel pivots can drive them.
"""

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Vector


SOURCE, OUT = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

# STL coordinates have length on X, height on Y and width on Z. The turret
# faces negative X. Convert to Blender's Z-up scene with the nose at positive X.
# A hull approximately 15 FBX authoring units long agrees with the M1 probe.
SCALE = 0.19


def position(x, height, lateral):
    return Vector(((38.6 - x) * SCALE, (lateral - 17.7) * SCALE, height * SCALE))


def material(name, colors, patterned=False):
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
    shader.inputs['Roughness'].default_value = 0.76
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    node.interpolation = 'Closest'
    mat.node_tree.links.new(node.outputs['Color'], shader.inputs['Base Color'])
    return mat


paint = material('ztz99a_camo', [(0.31, 0.36, 0.24), (0.50, 0.48, 0.32), (0.19, 0.25, 0.17)], True)
metal = material('ztz99a_track_steel', [(0.23, 0.24, 0.21)])
rubber = material('ztz99a_tire', [(0.14, 0.15, 0.14)])
glass = material('ztz99a_optics', [(0.11, 0.20, 0.22)])


def pivot(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location - parent.matrix_world.translation if parent else location
    bpy.context.view_layer.update()
    return obj


def mesh(name, parent, points, faces, mat):
    data = bpy.data.meshes.new(name)
    origin = parent.matrix_world.translation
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


def part(stem, parent, offset=(0, 0, 0), ratio=1.0, slot=paint):
    path = SOURCE / f'ZTZ_99A_{stem}.STL'
    bpy.ops.wm.stl_import(filepath=str(path))
    source = bpy.context.object
    vertices = [position(*(Vector(v.co) + Vector(offset))) for v in source.data.vertices]
    faces = [tuple(p.vertices) for p in source.data.polygons]
    bpy.data.objects.remove(source, do_unlink=True)
    obj = mesh(stem + '_geometry', parent, vertices, faces, slot)
    if ratio < 1:
        modifier = obj.modifiers.new('Reduce triangles', 'DECIMATE')
        modifier.ratio = ratio
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def ring(name, parent, x, height, lateral, radius, width, mat, segments=20):
    points = [position(x + radius * math.cos(tau * i / segments),
                       height + radius * math.sin(tau * i / segments), side)
              for side in (lateral - width / 2, lateral + width / 2)
              for i in range(segments)]
    faces = [(i, i + segments, (i + 1) % segments + segments, (i + 1) % segments)
             for i in range(segments)]
    faces.extend([tuple(range(segments)), tuple(reversed(range(segments, 2 * segments)))])
    return mesh(name, parent, points, faces, mat)


def box(name, parent, x, height, lateral, extents, mat):
    dx, dh, dl = (value / 2 for value in extents)
    points = [position(x + sx * dx, height + sy * dh, lateral + sz * dl)
              for sy in (-1, 1) for sz in (-1, 1) for sx in (-1, 1)]
    return mesh(name, parent, points,
                [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3),
                 (0, 4, 6, 2), (1, 3, 7, 5)], mat)


def join_rigid_parts(node):
    # Toolkit creates the game bone from the named rigid mesh. Keep the moving
    # parts on the wheel/belt bone itself, as with the tested M1 import.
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
part('Body_1', chassis, offset=(0, 2.55, 0), ratio=0.84)
part('Body_2', chassis, offset=(40.357, 2.55, 0), ratio=0.84)
part('Skirt_L', chassis, offset=(0, 5.3, 0))
part('Skirt_R', chassis, offset=(0, 5.3, 17.1))

turret = pivot('Tourelle_01', position(37.5, 16.05, 17.7), chassis)
part('Turret', turret, ratio=0.77)
part('Extra_Armor', turret, ratio=0.84)
gun_axis = pivot('Axe_Canon_01', position(28, 19.65, 17.9), turret)
gun = pivot('Canon_01', position(28, 19.65, 17.9), gun_axis)
part('Canon', gun, offset=(-24.2, 0, 0), ratio=0.63)
pivot('Fx_Tourelle1_Tir_01', position(-24.45, 18.6, 17.9), gun)
secondary = pivot('Tourelle_02', position(43, 26.3, 11.5), turret)
secondary_axis = pivot('Axe_Canon_02', position(43, 26.75, 11.5), secondary)
secondary_gun = pivot('Canon_02', position(43, 26.75, 11.5), secondary_axis)
box('Machinegun_receiver', secondary_gun, 42, 26.75, 11.5, (4.6, 0.65, 0.65), metal)
box('Machinegun_barrel', secondary_gun, 37.8, 26.75, 11.5, (4.0, 0.26, 0.26), metal)
pivot('Fx_Tourelle2_Tir_01', position(35.75, 26.75, 11.5), secondary_gun)
box('Sight_glass', turret, 35.0, 26.45, 22.1, (0.35, 0.85, 1.1), glass)

# Rebuild only the running gear from the original molded silhouettes. The
# wheels occupy separate game pivots, and the belt can use the track material.
tau = math.tau
wheel_layout = [(3.1, 7.3, 2.5), (11.4, 4.7, 4.1), (20.7, 4.7, 4.1),
                (30.8, 4.7, 4.1), (41.0, 4.7, 4.1), (51.4, 4.7, 4.1),
                (61.0, 4.7, 4.1), (70.0, 7.1, 3.9)]
outline = [(0.1, 7.3), (3.0, 11.6), (70.4, 11.6), (73.4, 10.1), (74.1, 7.1),
           (72.3, 4.15), (62.4, 0.2), (10.3, 0.2), (1.0, 5.1)]
for side, track_name, lateral, outer in [('D', 'Chenille_Droite_01', 3.1, -1),
                                         ('G', 'Chenille_Gauche_01', 32.3, 1)]:
    belt = pivot(track_name, Vector((0, 0, 0)), chassis)
    center = (37.3, 5.9)
    inner = [(x + (center[0] - x) * 0.024, y + (center[1] - y) * 0.13) for x, y in outline]
    points = [position(x, y, z) for ring_points in (outline, inner)
              for z in (lateral - 2.88, lateral + 2.88) for x, y in ring_points]
    count = len(outline)
    faces = []
    for i in range(count):
        j = (i + 1) % count
        faces.extend([(i, j, j + count, i + count), (i + 2 * count, i + 3 * count, j + 3 * count, j + 2 * count),
                      (i, i + 2 * count, j + 2 * count, j), (i + count, j + count, j + 3 * count, i + 3 * count)])
    mesh(f'{track_name}_geometry', belt, points, faces, metal)
    for x in range(11, 63, 2):
        box(f'Tread_{side}_{x}', belt, x, 0.35, lateral, (1.25, 0.42, 6.0), metal)
    join_rigid_parts(belt)
    for index, (x, height, radius) in enumerate(wheel_layout, 1):
        loc = position(x, height, lateral)
        elevation = pivot(f'Roue_Elev_{side}{index}', loc, chassis)
        spin = pivot(f'Roue_{side}{index}', loc, elevation)
        ring(f'Tire_{side}{index}', spin, x, height, lateral, radius, 4.6, rubber)
        ring(f'Rim_{side}{index}', spin, x, height, lateral + outer * 2.32, radius * 0.77, 0.33, paint, 16)
        ring(f'Hub_{side}{index}', spin, x, height, lateral + outer * 2.56, radius * 0.31, 0.30, metal, 12)
        join_rigid_parts(spin)

for name, coordinates in {'Fx_Moteur': (72, 15.5, 17.7), 'Fx_Incendie': (43, 14, 17.7),
                          'Fx_Stress_01': (30, 16, 17.7), 'Fx_Stress_02': (51, 16, 17.7),
                          'Fx_Fumee_Chenille_D1': (70, 2, 3.1), 'Fx_Fumee_Chenille_G1': (70, 2, 32.3)}.items():
    pivot(name, position(*coordinates), chassis)

# Mesh-local vertices have been authored against the pivot. Correct face
# orientation before export so the belt and wheel rims render on both sides.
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
triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                for face in obj.data.polygons)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'ztz99a.blend'))

# Use the M1 game's verified FBX pivot basis while leaving the resting model
# in the same place. Bake the coordinate basis into each rigid object and mesh.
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
bpy.ops.export_scene.fbx(filepath=str(OUT / 'ztz99a.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, path_mode='COPY', embed_textures=True)

# Render the card from the authoring model, with a transparent background.
for obj in sorted(objects, key=depth):
    if obj.type == 'MESH':
        obj.data.transform(to_blender)
    obj.matrix_world = worlds[obj]
bpy.context.view_layer.update()
bpy.ops.object.camera_add(location=(18, -17, 11))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 2.4)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 19.2
scene.camera = camera
for xyz, watts, size in [((10, -8, 15), 4300, 12), ((-6, 7, 11), 3100, 10), ((-7, -4, 6), 900, 9)]:
    bpy.ops.object.light_add(type='AREA', location=xyz)
    lamp = bpy.context.object
    lamp.rotation_euler = (Vector((0, 0, 2)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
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
scene.render.filepath = str(OUT / 'ztz99a-card.png')
bpy.ops.render.render(write_still=True)
(OUT / 'probe_asset.json').write_text(json.dumps({'author': 'Xdhsqj', 'license': 'CC BY 4.0',
    'source': 'https://www.thingiverse.com/thing:4324227', 'triangles': triangles,
    'wheel_pivots_per_side': len(wheel_layout), 'authoring_scale': SCALE}, indent=2), encoding='utf-8')
print(f'Exported {triangles} triangles to {OUT}')
