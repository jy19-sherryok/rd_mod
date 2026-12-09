"""Prepare the downloaded J-20 blend as a Red Dragon aircraft model.

The source is the CC-BY Sketchfab model "Chengdu J-20 Fighter" by andertan
(original .blend, 5k base triangles plus subdivision modifiers).  The aircraft
uses separate flight controls, a cockpit anchor, twin exhausts and internal bays.
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

BLEND, OUT = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:])
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
scene = bpy.context.scene

# Remove the long display rail that is not part of the aircraft.
for obj in list(bpy.data.objects):
    if obj.type != 'MESH':
        continue
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    extent = max(max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3))
    if extent > 18:
        print('removing', obj.name, 'extent', round(extent, 2))
        bpy.data.objects.remove(obj, do_unlink=True)

# Apply modifiers at a game-appropriate subdivision level.
for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    for modifier in obj.modifiers:
        if modifier.type == 'SUBSURF':
            modifier.levels = min(modifier.levels, 1)
            modifier.render_levels = min(modifier.render_levels, 1)
    dg = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(evaluated)
    obj.modifiers.clear()
    old = obj.data
    obj.data = mesh
    bpy.data.meshes.remove(old)

# Join every aircraft part into one body mesh.
bpy.ops.object.select_all(action='DESELECT')
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
body = bpy.context.object
body.name = 'J20_geometry'
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Keep the canopy transparent and everything else in the airframe material.
glass_slots = {index for index, material in enumerate(body.data.materials)
               if material and 'glass' in material.name.lower()}
print('material slots', len(body.data.materials), 'glass slots', sorted(glass_slots))


def make_material(name, color, roughness, metallic=0.0, alpha=1.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = (*color, alpha)
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, alpha)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Alpha'].default_value = alpha
    if alpha < 1.0:
        material.blend_method = 'BLEND'
    return material


image = bpy.data.images.new('j20_airframe', width=512, height=512, alpha=False)
rng = random.Random(17)
pixels = []
for y in range(512):
    for x in range(512):
        base = 0.20 + 0.03 * rng.random()
        if x % 64 < 2 or y % 64 < 2:
            base *= 0.72
        if (x // 8 + y // 8) % 97 == 0:
            base *= 0.85
        pixels.extend((base * 0.92, base, base * 1.04, 1.0))
image.pixels.foreach_set(pixels)
image.filepath_raw = str(OUT / 'j20_airframe.png')
image.file_format = 'PNG'
image.save()
image.pack()

airframe = make_material('j20_airframe', (0.21, 0.22, 0.24), 0.55, 0.35)
node = airframe.node_tree.nodes.new('ShaderNodeTexImage')
node.image = image
airframe.node_tree.links.new(node.outputs['Color'],
                             airframe.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
canopy = make_material('j20_canopy', (0.08, 0.12, 0.14), 0.15, 0.0, 0.55)
body.data.materials.clear()
body.data.materials.append(airframe)
body.data.materials.append(canopy)
for polygon in body.data.polygons:
    polygon.material_index = 1 if polygon.material_index in glass_slots else 0
# Box UVs so the generated airframe texture has something to sample.
uv = body.data.uv_layers.new(name='UVMap').data
for polygon in body.data.polygons:
    axis = max(range(3), key=lambda index: abs(polygon.normal[index]))
    u, v = [index for index in range(3) if index != axis]
    for loop_id in polygon.loop_indices:
        point = body.data.vertices[body.data.loops[loop_id].vertex_index].co
        uv[loop_id].uv = (point[u] * 2.0, point[v] * 2.0)

# Normalize the scale and orientation: nose towards +X, wings along Y.
bpy.context.view_layer.update()
corners = [body.matrix_world @ Vector(c) for c in body.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)])
hi = Vector([max(c[i] for c in corners) for i in range(3)])
length = hi.x - lo.x
target = 0.3323  # donor J-7C length in the exported FBX units
scale = target / length
body.scale = (scale, scale, scale)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.context.view_layer.update()
corners = [body.matrix_world @ Vector(c) for c in body.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)])
hi = Vector([max(c[i] for c in corners) for i in range(3)])
center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0.0))
body.location -= Vector((center.x, center.y, lo.z + 0.0316))
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.context.view_layer.update()
corners = [body.matrix_world @ Vector(c) for c in body.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)])
hi = Vector([max(c[i] for c in corners) for i in range(3)])
print('FINAL BOUNDS', [round(v, 4) for v in lo], [round(v, 4) for v in hi])


def pivot(name, location, parent=None):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty.parent = parent
    empty.location = location - (parent.matrix_world.translation if parent else Vector())
    bpy.context.view_layer.update()
    return empty


def box(name, parent, center, extents, material):
    data = bpy.data.meshes.new(name)
    dx, dy, dz = (value / 2 for value in extents)
    points = [center + Vector((sx * dx, sy * dy, sz * dz))
              for sy in (-1, 1) for sz in (-1, 1) for sx in (-1, 1)]
    data.from_pydata(points, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3),
                                  (0, 4, 6, 2), (1, 3, 7, 5)])
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    data.materials.append(material)
    return obj


# Keep independent movable rigid surfaces and named engine/bay anchors.
chassis = pivot('Chassis', Vector((0, 0, 0)))
body.parent = chassis
body.name = 'Chassis_geometry'


def split_surface(name, predicate, location):
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(body.data)
    for v in bm.verts:
        v.select_set(False)
    count = 0
    for face in bm.faces:
        match = predicate(face.calc_center_median())
        face.select_set(match)
        count += match
    bmesh.update_edit_mesh(body.data)
    if not count:
        bpy.ops.object.mode_set(mode='OBJECT')
        raise RuntimeError('Missing control surface ' + name)
    before = set(bpy.data.objects)
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    part = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH')
    part.name = name
    part.parent = chassis
    part.data.transform(Matrix.Translation(-Vector(location)))
    part.location = location
    print('CONTROL', name, count, list(location))
    return part

# Rear wing trailing edges, canards, and two all-moving vertical tails.
for side, sign in [('G', 1), ('D', -1)]:
    split_surface('Roulis_' + side,
                  lambda p, sign=sign: p.y * sign > 0.045 and -0.115 < p.x < -0.065 and p.z < 0.005,
                  (-0.065, sign * 0.065, -0.015))
    split_surface('Tangage_' + side,
                  lambda p, sign=sign: p.y * sign > 0.022 and 0.015 < p.x < 0.075,
                  (0.045, sign * 0.024, -0.015))
split_surface('Lacet', lambda p: p.x < -0.075 and p.z > 0.005,
              (-0.105, 0, 0.003))
# Retain the template's logical weapon pivots for skeletal import.
# They carry no gun geometry and the final weapon list contains missiles only.
weapon_root = pivot('Tourelle_01', Vector((0, 0, 0)), chassis)
weapon_pitch = pivot('Axe_Canon_01', Vector((0, 0, 0)), weapon_root)
logical_weapon = pivot('Canon_01', Vector((0, 0, 0)), weapon_pitch)
# Tiny internal mounting block keeps the donor's rigid weapon joint explicit.
box('Canon_01_geometry', logical_weapon, Vector((0, 0, 0)), (0.0001, 0.0001, 0.0001), airframe)
pivot('Pilot', Vector((0.102, 0.0, 0.001)), chassis)
pivot('Cockpit', Vector((0.102, 0.0, 0.015)), chassis)
for name, coordinates in {
        'Fx_Reacteur': (-0.146, -0.0125, -0.019),
        'Fx_Reacteur_02': (-0.146, 0.0125, -0.019),
        'Fx_Stress_01': (0.0, 0.02, 0.0),
        'Fx_Stress_02': (0.0, -0.02, 0.0),
        'Fx_Vortex_D': (-0.04, -0.097, -0.012),
        'Fx_Vortex_G': (-0.04, 0.097, -0.012),
        'Fx_Leurre': (-0.11, 0, -0.022),
        'AA_1_1': (0.035, -0.022, -0.015),
        'AA_1_2': (0.035, 0.022, -0.015),
        'AA_2_1': (-0.008, -0.010, -0.021),
        'AA_2_2': (-0.008, 0.010, -0.021),
        'AA_2_3': (-0.025, -0.010, -0.021),
        'AA_2_4': (-0.025, 0.010, -0.021),
        'Fx_Tourelle1_Tir_01': (0.035, -0.022, -0.015),
        'Fx_Tourelle2_Tir_01': (-0.008, 0, -0.021)}.items():
    pivot(name, Vector(coordinates), chassis)

# The normalization above used the donor's wheel-bottom height for the belly.
# The train is an independent subdepiction in the game; raise the complete
# airframe and its control/FX joints together, leaving the donor train intact.
chassis.location.z += 0.025
bpy.context.view_layer.update()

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
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'j20.blend'))

# The exporter applies the 1 cm scene scale, so author at 100x the metre size.
for obj in bpy.data.objects:
    obj.location *= 100.0
    if obj.type == 'MESH':
        obj.data.transform(Matrix.Scale(100.0, 4))
bpy.context.view_layer.update()

to_fbx = axis_conversion(to_forward='-Z', to_up='Y').to_4x4()
to_blender = to_fbx.inverted()
bpy.context.view_layer.update()
objects = [obj for obj in bpy.data.objects if obj.type in {'MESH', 'EMPTY'}]
worlds = {obj: obj.matrix_world.copy() for obj in objects}
rebased = {obj: world @ to_blender for obj, world in worlds.items()}


def depth(obj):
    return 0 if obj.parent is None else 1 + depth(obj.parent)


for obj in sorted(objects, key=depth):
    if obj.type == 'MESH':
        obj.data.transform(to_fbx)
    obj.matrix_world = rebased[obj]
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(OUT / 'j20.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, use_custom_props=True,
                         path_mode='COPY', embed_textures=True)
print('EXPORTED', triangles, 'triangles')



