"""Reduce a CC0 quadcopter to five rigid meshes for Red Dragon.

Blender background script. Input GLB and output directory follow --.
Only the four propeller meshes move. The simplified visual mortar round is
part of the single body mesh, rather than a separate gameplay projectile.
"""
import hashlib
import functools
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector

SOURCE, OUT = [Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:]]
DISPLAY_SCALE = 2.5  # Gameplay visibility relative to the original installed quad.
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SOURCE))
original = [o for o in bpy.data.objects if o.type == 'MESH']
original_triangles = sum(len(p.vertices)-2 for o in original for p in o.data.polygons)

# Verified M1/vehicle workflow: a metre of real length maps to two authoring
# units, then 0.02 in a Blender readback of the game-basis FBX. Enlarge the
# five-inch reference by 1.4 to a seven-inch-class quadcopter.
AUTHORING_PER_METRE = 2.0
SOURCE_ENLARGEMENT = 1.4
transform = Matrix.Scale(AUTHORING_PER_METRE*SOURCE_ENLARGEMENT, 4) @ Matrix.Rotation(math.pi/2, 4, 'Z')
bpy.context.view_layer.update()
for obj in original:
    world = transform @ obj.matrix_world
    obj.parent = None
    obj.matrix_world = world
bpy.context.view_layer.update()
frame = next(o for o in original if o.name.startswith('Frame ('))
bottom = min((frame.matrix_world @ v.co).z for v in frame.data.vertices)
for obj in original:
    obj.location.z -= bottom
bpy.context.view_layer.update()


def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


chassis = empty('Chassis')
rotors = []
body_parts = []
for obj in original:
    world = obj.matrix_world.copy()
    # Bake imported transforms before joining so every rotor keeps its own hub.
    obj.data.transform(world)
    obj.matrix_world = Matrix.Identity(4)
    if obj.name.startswith('Propeller '):
        index = len(rotors)+1
        center = world.translation.copy()
        motor = empty(f'FPV_Motor_{index}', center, chassis)
        spinner = empty(f'FPV_Rotor_{index}', parent=motor)
        obj.data.transform(Matrix.Translation(-center))
        obj.parent = spinner
        obj.location = (0, 0, 0)
        obj.name = f'FPV_Propeller_{index}'
        rotors.append(obj)
    else:
        obj.parent = chassis
        body_parts.append(obj)
assert len(rotors) == 4


def plain(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    return mat


olive = plain('FPV_visual_round_olive', (0.18, 0.23, 0.11))
band = plain('FPV_visual_round_marking', (0.58, 0.44, 0.10))
steel = plain('FPV_visual_round_tail', (0.16, 0.17, 0.14))
# Generic visual silhouette only: 0.30 m overall, 0.06 m body diameter.
# It is an authored approximation because the retail 60 mm ammunition has
# ballistic effects but no dedicated TResourceMultiMaterialMesh attachment.
profile = [(-.150, .009), (-.103, .009), (-.088, .020), (-.058, .030),
           (.065, .030), (.110, .024), (.143, .010), (.150, .003)]
points, faces, mats = [], [], []
segments = 16
for x, radius in profile:
    for i in range(segments):
        angle = math.tau*i/segments
        points.append((x*2, radius*math.cos(angle)*2, radius*math.sin(angle)*2))
for j in range(len(profile)-1):
    for i in range(segments):
        faces.append((j*segments+i, j*segments+(i+1)%segments,
                      (j+1)*segments+(i+1)%segments, (j+1)*segments+i))
        mats.append(1 if j == 5 else 0)
faces.extend((tuple(reversed(range(segments))), tuple((len(profile)-1)*segments+i for i in range(segments))))
mats.extend((2, 0))
for i in range(4):
    angle = math.tau*i/4 + math.pi/4
    base = len(points)
    for x, r, offset in [(-.146, .008, -.0015), (-.146, .036, -.0015),
                         (-.106, .036, -.0015), (-.102, .008, -.0015),
                         (-.146, .008, .0015), (-.146, .036, .0015),
                         (-.106, .036, .0015), (-.102, .008, .0015)]:
        points.append((x*2, (r*math.cos(angle)-offset*math.sin(angle))*2,
                       (r*math.sin(angle)+offset*math.cos(angle))*2))
    for face in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        faces.append(tuple(base+n for n in face)); mats.append(2)
mesh = bpy.data.meshes.new('FPV_visual_60mm_round')
mesh.from_pydata(points, [], faces)
mesh.update()
shell = bpy.data.objects.new('FPV_visual_60mm_round', mesh)
bpy.context.collection.objects.link(shell)
shell.parent = chassis
for mat in (olive, band, steel): mesh.materials.append(mat)
for poly, index in zip(mesh.polygons, mats): poly.material_index = index
# Touch the underside of the frame (2 mm visual clearance).
shell.location.z = -.004-max(v.co.z for v in mesh.vertices)
body_parts.append(shell)


def join(parts, name):
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts: part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    result = bpy.context.object
    result.name = name
    return result


antenna = next(o for o in body_parts if o.name.startswith('Lollipop antenna'))
# Preserve the narrow antenna stem and the round's silhouette independently;
# a global collapse can erase the stem while leaving a floating antenna cap.
core = join([o for o in body_parts if o not in (antenna, shell)], 'FPV_Body')
for obj, budget in [(core, 4400), (antenna, 500), (shell, 300)] + [(r, 240) for r in rotors]:
    triangles = sum(len(p.vertices)-2 for p in obj.data.polygons)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new('FPV_game_budget', 'DECIMATE')
    mod.ratio = min(1.0, budget/triangles)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
body = join([core, antenna, shell], 'FPV_Body')

# Collapse the source's 44 flat PBR colours into one 64px palette atlas.
# This preserves material colours without dozens of draw calls/material slots.
parts = [body]+rotors
colors = []
@functools.lru_cache(maxsize=None)
def material_color(mat):
    if mat and mat.use_nodes:
        shader = next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'), None)
        if shader:
            links = shader.inputs['Base Color'].links
            if links and links[0].from_node.type=='TEX_IMAGE':
                img=links[0].from_node.image
                if img and img.size[0] and img.size[1]:
                    # The source uses flat swatch images. Sample their centre.
                    offset=((img.size[1]//2)*img.size[0]+img.size[0]//2)*4
                    return tuple(img.pixels[offset:offset+3])
            return tuple(shader.inputs['Base Color'].default_value[:3])
    return tuple(mat.diffuse_color[:3]) if mat else (.1, .1, .1)

for obj in parts:
    for mat in obj.data.materials:
        color = material_color(mat)
        if color not in colors: colors.append(color)
assert len(colors) <= 64
atlas = bpy.data.images.new('fpv_palette', width=64, height=64, alpha=False)
pixels = []
for y in range(64):
    for x in range(64):
        c = colors[min((y//8)*8+x//8, len(colors)-1)]
        pixels.extend((*[max(0,min(1,v)) for v in c], 1))
atlas.pixels.foreach_set(pixels)
atlas.filepath_raw = str(OUT/'fpv_palette.png'); atlas.file_format='PNG'; atlas.save(); atlas.pack()
material = bpy.data.materials.new('FPV_atlas')
material.use_nodes = True
bsdf = material.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Roughness'].default_value = .7
tex = material.node_tree.nodes.new('ShaderNodeTexImage'); tex.image=atlas
tex.interpolation='Closest'
material.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
for obj in parts:
    uv = obj.data.uv_layers.active or obj.data.uv_layers.new(name='UVMap')
    for poly in obj.data.polygons:
        old = obj.data.materials[poly.material_index]
        color = material_color(old)
        index = colors.index(color)
        point = ((index%8+.5)/8, (index//8+.5)/8)
        for loop in poly.loop_indices: uv.data[loop].uv=point
        poly.material_index=0
    obj.data.materials.clear(); obj.data.materials.append(material)
    for poly in obj.data.polygons: poly.use_smooth=True

scene = bpy.context.scene
scene.unit_settings.system='METRIC'; scene.unit_settings.scale_length=.01
for obj in bpy.context.scene.objects:
    if obj.type=='MESH': obj.data.transform(Matrix.Scale(DISPLAY_SCALE,4))
    obj.location *= DISPLAY_SCALE
bpy.context.view_layer.update()
report = {'source': 'https://www.innerscene.com/tools/library/3d-parts/fpv-quadcopter-5-in-freestyle-assembled-8b538f52',
          'author':'Innerscene', 'license':'CC0-1.0', 'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
          'source_triangles':original_triangles, 'source_scale':SOURCE_ENLARGEMENT,
          'real_quad_dimensions_m':[.26686*1.4, .28282*1.4, .09365*1.4],
          'display_scale':DISPLAY_SCALE,
          'display_quad_dimensions_m':[.26686*1.4*DISPLAY_SCALE,.28282*1.4*DISPLAY_SCALE,.09365*1.4*DISPLAY_SCALE],
          'payload':'authored simplified visual 60mm mortar round, fixed in body',
          'payload_body_diameter_m':.06, 'payload_length_m':.30,
          'parts': [{'name':o.name, 'triangles':sum(len(p.vertices)-2 for p in o.data.polygons),
                     'parent':o.parent.name, 'pivot':list(o.matrix_world.translation)} for o in parts]}
report['triangles']=sum(p['triangles'] for p in report['parts'])
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'fpv.blend'))

# Same rest-basis conversion as the verified tank workflow.
objects=list(bpy.context.scene.objects)
worlds={o:o.matrix_world.copy() for o in objects}
conversion=axis_conversion(to_forward='-Z',to_up='Y').to_4x4()
def depth(o): return 0 if not o.parent else 1+depth(o.parent)
for obj in sorted(objects,key=depth):
    if obj.type=='MESH': obj.data.transform(conversion)
    obj.matrix_world=worlds[obj]@conversion.inverted()
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=str(OUT/'fpv.fbx'),object_types={'MESH','EMPTY'},
    axis_forward='-Z',axis_up='Y',apply_unit_scale=True,add_leaf_bones=False,bake_anim=False,
    path_mode='COPY',embed_textures=True)
for obj in sorted(objects,key=depth):
    if obj.type=='MESH': obj.data.transform(conversion.inverted())
    obj.matrix_world=worlds[obj]
bpy.context.view_layer.update()

scene.render.engine='CYCLES'; scene.cycles.samples=20; scene.cycles.use_denoising=True
scene.render.film_transparent=True
scene.render.resolution_x=1100;scene.render.resolution_y=850;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new('FPV_world');scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.6
bpy.ops.object.camera_add(); camera=bpy.context.object;scene.camera=camera;camera.data.type='ORTHO'
center=Vector((0,0,0))
for loc,power,size in [((1,-1,2),90,2),((-1,1,1),65,2),((-1,-1,.4),30,1)]:
    bpy.ops.object.light_add(type='AREA', location=Vector(loc)*DISPLAY_SCALE)
    lamp=bpy.context.object;lamp.data.energy=power*DISPLAY_SCALE**2;lamp.data.size=size*DISPLAY_SCALE
    lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
for name, direction in [('iso',(1,-1,.8)),('underside',(1,-1,-.6)),('top',(0,0,1))]:
    camera.location=Vector(direction).normalized()*3*DISPLAY_SCALE
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=1.15*DISPLAY_SCALE
    scene.render.filepath=str(OUT/f'fpv-{name}.png')
    bpy.ops.render.render(write_still=True)
(OUT/'asset.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
