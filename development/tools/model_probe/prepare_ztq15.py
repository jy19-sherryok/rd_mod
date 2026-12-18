"""Prepare the ZTQ-15 Armored Warfare model for Red Dragon.

Source: Sketchfab "ZTQ-15 (Armored Warfare)" by KojfDiscord (CC BY 4.0), OBJ
export. The OBJ is a whole-vehicle mesh split into named parts; this script
groups them into chassis / turret / guns, separates sixteen wheel meshes from
the chassis wheel material, fits wheel pivots to their rims and exports
an embedded-texture FBX.
"""

import math
import numpy as np
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

private = '--armor' in sys.argv
SOURCE, OUT = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:] if path!='--armor')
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
stations = [2.5925, 2.0015, 1.269, 0.535, -0.296, -1.228, -2.17, -2.984]
wheel_heights = [0.6925, 0.3655, 0.3655, 0.3655, 0.3655, 0.3655, 0.3655, 0.686]
wheel_radii = [0.309, 0.294, 0.294, 0.294, 0.294, 0.294, 0.294, 0.248]

# The same atlas also covers small upper rollers. Assign whole connected
# components inside each wheel's circular envelope. A face-by-face nearest
# station split made upper rollers orbit a road-wheel axle and cut fragments
# from neighbouring wheels. Unmatched geometry remains on the chassis.
bm = bmesh.new()
bm.from_mesh(wheel_source.data)
assignment = bm.faces.layers.int.new('wheel_assignment')
unseen = {face for face in bm.faces if face.material_index in wheel_slots}
static_components = []
while unseen:
    stack = [unseen.pop()]
    component = set(stack)
    while stack:
        face = stack.pop()
        for vertex in face.verts:
            for adjacent in vertex.link_faces:
                if adjacent in unseen:
                    unseen.remove(adjacent)
                    component.add(adjacent)
                    stack.append(adjacent)
    vertices = {vertex for face in component for vertex in face.verts}
    points = np.array([wheel_source.matrix_world @ vertex.co for vertex in vertices])
    center = (points.min(axis=0) + points.max(axis=0)) / 2
    candidates = []
    if abs(center[0]) > 0.95:
        for index, (station, height, radius) in enumerate(zip(stations, wheel_heights, wheel_radii)):
            distances = np.linalg.norm(points[:, [1, 2]] - [station, height], axis=1)
            if distances.max() <= radius + 0.025:
                candidates.append((np.linalg.norm(center[[1, 2]] - [station, height]), index))
    if candidates:
        index = min(candidates)[1]
        key = (index + 1) * (1 if center[0] > 0 else -1)
        for face in component:
            face[assignment] = key
    else:
        static_components.append({'faces': len(component), 'center': center.tolist(),
                                  'min': points.min(axis=0).tolist(), 'max': points.max(axis=0).tolist()})
bm.to_mesh(wheel_source.data)
bm.free()
import json
(OUT / 'static-wheel-atlas-parts.json').write_text(json.dumps(static_components, indent=2))
wheels = []
for side, sign in [('G', 1), ('D', -1)]:
    for index, station in enumerate(stations, 1):
        bpy.ops.object.select_all(action='DESELECT')
        wheel_source.select_set(True)
        bpy.context.view_layer.objects.active = wheel_source
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(wheel_source.data)
        assignment = bm.faces.layers.int['wheel_assignment']
        for face in bm.faces:
            face.select_set(face[assignment] == sign * index)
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
for image in list(bpy.data.images):
    texture = SOURCE.parent / 'textures' / Path(image.filepath).name
    if texture.is_file():
        image.filepath = str(texture)
        image.reload()
    if image.size[0] == 0:
        raise RuntimeError('Missing texture ' + image.filepath)
    if private:
        continue
    image.pixels[0]  # Force lazy image loading before packing.
    image.pack()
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
    # pack() on an already packed image retains its old embedded bytes even
    # after pixels/save() changed the external file. Load a fresh datablock so
    # the FBX embeds the newly written paint rather than the original cache.
    painted = bpy.data.images.load(image.filepath_raw, check_existing=False)
    painted.pack()
    for material in bpy.data.materials:
        if material.use_nodes:
            for node in material.node_tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image == image:
                    node.image = painted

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
machineguns = [o for o in turret if 'coaxgun' in o.name]
assert machineguns
for obj in machineguns:
    turret.remove(obj)
machinegun_mesh = join(machineguns, 'Canon_02_geometry')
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

mg_lo, mg_hi = bounds(machinegun_mesh)
mg_center = Vector((mg_lo.x, (mg_lo.y+mg_hi.y)/2, (mg_lo.z+mg_hi.z)/2))
mg_turret = pivot('Tourelle_02', mg_center, turret_pivot)
mg_axis = pivot('Axe_Canon_02', mg_center, mg_turret)
mg_canon = pivot('Canon_02', mg_center, mg_axis)
parent_keep(machinegun_mesh, mg_canon)
pivot('Fx_Tourelle2_Tir_01', Vector((mg_hi.x, mg_center.y, mg_center.z)), mg_canon)

# Tracks: the mesh itself carries the game's track node name.
parent_keep(track_left, chassis)
parent_keep(track_right, chassis)

# Fit the circular wheel rims. A bounding-box centre shifts when triangles
# are split at neighbouring stations or the rim contains asymmetric detail.
wheel_audit = []
verified_pivots = json.loads(Path(__file__).with_name('ztq15_verified_pivots.json').read_text())
for side, index, raw_y, wheel in wheels:
    points = np.array([wheel.matrix_world @ v.co for v in wheel.data.vertices])
    planar = points[:, [0, 2]]
    expected = np.array((rotation @ Vector((0, raw_y, wheel_heights[index-1]))) * scale + shift)[[0, 2]]
    rng = np.random.default_rng(1500 + index)
    best = None
    best_count = 0
    for _ in range(600):
        sample = planar[rng.choice(len(planar), 3, replace=False)]
        matrix = 2 * (sample[1:] - sample[0])
        if abs(np.linalg.det(matrix)) < 1e-8:
            continue
        fitted = np.linalg.solve(matrix, (sample[1:]**2).sum(axis=1) - (sample[0]**2).sum())
        radius = np.linalg.norm(sample[0] - fitted)
        if not 0.12 * scale < radius < 0.6 * scale or np.linalg.norm(fitted - expected) > 0.32 * scale:
            continue
        mask = np.abs(np.linalg.norm(planar - fitted, axis=1) - radius) < 0.005 * scale
        if int(mask.sum()) > best_count:
            best_count = int(mask.sum())
            best = (fitted, radius, mask)
    assert best is not None, (side, index)
    fitted, radius, mask = best
    ring_points = planar[mask]
    fit, *_ = np.linalg.lstsq(np.column_stack((2*ring_points, np.ones(len(ring_points)))),
                            (ring_points**2).sum(axis=1), rcond=None)
    center = Vector((float(fit[0]), float((points[:,1].min()+points[:,1].max())/2), float(fit[1])))
    # The user has verified the existing axes. Keep those exact positions
    # while removing stray components; changes in available rim samples must
    # not move an already accepted pivot.
    if wheel.name in verified_pivots:
        accepted = Vector(verified_pivots[wheel.name])
        assert (accepted - center).length < 0.2, (wheel.name, list(center), list(accepted))
        center = accepted
    elevation = pivot(f'Roue_Elev_{side}{index}', center, chassis)
    world = wheel.matrix_world.copy()
    wheel.data.transform(world)
    wheel.data.transform(Matrix.Translation(-center))
    wheel.parent = elevation
    wheel.matrix_parent_inverse = Matrix.Identity(4)
    wheel.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    wheel_audit.append({'wheel': wheel.name, 'center': list(center), 'ring_inliers': best_count})
import json
(OUT / 'wheel-centers.json').write_text(json.dumps(wheel_audit, indent=2))

# Effect attachment points.
effects = {'Fx_Moteur': (-hi.x + 0.3, 0.0, 1.0), 'Fx_Incendie': (0.0, 0.0, 0.5),
           'Fx_Stress_01': (0.0, 0.4, 1.2), 'Fx_Stress_02': (0.0, -0.4, 1.2),
           'Fx_Fumee_Chenille_D1': (-hi.x + 0.4, -0.8, 0.1),
           'Fx_Fumee_Chenille_G1': (-hi.x + 0.4, 0.8, 0.1)}
for name, coordinates in effects.items():
    pivot(name, Vector(coordinates), chassis)


def consolidate_materials(obj):
    """Give the importer one active material and one correct diffuse per mesh.

    The Toolkit keeps one diffuse for a rigid part. Unused material slot zero
    made the turret use a dark helper texture and wheels use a chassis atlas.
    Preserve every used material by compositing tiles and remapping its UVs.
    """
    used = sorted({face.material_index for face in obj.data.polygons})
    if len(used) == 1:
        material = obj.data.materials[used[0]]
        obj.data.materials.clear()
        obj.data.materials.append(material)
        for face in obj.data.polygons:
            face.material_index = 0
        return
    grid = 1 << math.ceil(math.log2(math.ceil(math.sqrt(len(used)))))
    tile = 512
    padding = 2
    size = grid * tile
    atlas = np.zeros((size, size, 4), dtype=np.float32)
    uv_layer = obj.data.uv_layers.active.data
    for tile_index, material_index in enumerate(used):
        material = obj.data.materials[material_index]
        shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        images = [link.from_node.image for link in shader.inputs['Base Color'].links
                  if link.from_node.type == 'TEX_IMAGE' and link.from_node.image]
        assert len(images) == 1, (obj.name, material.name, len(images))
        texture = images[0]
        pixels = np.array(texture.pixels[:], dtype=np.float32).reshape(texture.size[1], texture.size[0], 4)
        loops = [loop for face in obj.data.polygons if face.material_index == material_index
                 for loop in face.loop_indices]
        coordinates = np.array([uv_layer[loop].uv[:] for loop in loops])
        minimum = np.floor(coordinates.min(axis=0))
        maximum = np.ceil(coordinates.max(axis=0))
        extent = np.maximum(maximum - minimum, 1)
        # Repeat over the full source UV domain, including negative coordinates.
        sample = (np.arange(tile) - padding + 0.5) / (tile - 2 * padding)
        u = (minimum[0] + sample * extent[0]) % 1
        v = (minimum[1] + sample * extent[1]) % 1
        x = np.minimum((u * texture.size[0]).astype(int), texture.size[0]-1)
        y = np.minimum((v * texture.size[1]).astype(int), texture.size[1]-1)
        col, row = tile_index % grid, tile_index // grid
        atlas[row*tile:(row+1)*tile, col*tile:(col+1)*tile] = pixels[y[:, None], x[None, :]]
        mapped = ((coordinates - minimum) / extent * (tile - 2 * padding)
                  + np.array([col*tile+padding, row*tile+padding])) / size
        for loop, uv in zip(loops, mapped):
            uv_layer[loop].uv = uv
    texture = bpy.data.images.new(obj.name + '_atlas', width=size, height=size, alpha=True)
    texture.pixels.foreach_set(atlas.ravel())
    texture.update()
    texture.filepath_raw = str(OUT / (obj.name + '_atlas.png'))
    texture.file_format = 'PNG'
    texture.save()
    texture.pack()
    material = bpy.data.materials.new(obj.name + '_paint')
    material.use_nodes = True
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = texture
    shader = material.node_tree.nodes.get('Principled BSDF')
    material.node_tree.links.new(node.outputs['Color'], shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = 0.8
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        face.material_index = 0


for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
    if not private:
        consolidate_materials(obj)

def decimate(obj, ratio):
    modifier = obj.modifiers.new('Reduce', 'DECIMATE')
    modifier.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


decimate(hull_mesh, 0.135 if private else 0.09)
decimate(turret_mesh, 0.15 if private else 0.09)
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
if private:
    # Keep each original UV island and its repeat range. The atlas builder
    # bakes the matching occlusion and normal detail for each source sheet.
    groups = {}
    for obj in (o for o in bpy.data.objects if o.type=='MESH'):
        uv=obj.data.uv_layers.active.data
        for f in obj.data.polygons:
            mat=obj.data.materials[f.material_index]
            shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            img=shader.inputs['Base Color'].links[0].from_node.image
            groups.setdefault(Path(img.filepath).name,[]).extend(uv[i] for i in f.loop_indices)
    layout={}
    assert len(groups)<=16
    for tile,(name,coords) in enumerate(sorted(groups.items())):
        a=np.array([c.uv[:] for c in coords])
        lo=np.floor(a.min(0))
        span=np.maximum(np.ceil(a.max(0))-lo,1)
        layout[name]=[tile,*span.tolist()]
        for c,point in zip(coords,((a-lo)/span*(1008/1024)+8/1024+[tile%4,3-tile//4])/4):
            c.uv=point
    (OUT/'tiles.json').write_text(json.dumps(layout))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ZTQ.blend'))
    sys.exit(0)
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



