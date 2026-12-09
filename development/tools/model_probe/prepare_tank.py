"""Prepare a conservative rigid-part FBX from WARNO's official M1 example.

Run Blender with the example .blend open. This writes only the probe workspace.
Wheels/tracks are baked at rest; named pivots remain available to the game.
"""
import json
from pathlib import Path
import sys
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix

DEV = Path(__file__).resolve().parents[2]
SOURCE = Path(r'D:\SteamLibrary\steamapps\common\WARNO\Mods\ExampleAssets\Meshes\M1_Abrams')
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if args not in ([], ['--axis-probe']):
    raise ValueError('Expected --axis-probe or no arguments after --')
bake_axes = args == ['--axis-probe']
output_folder = 'ztz85iia-axis-probe' if bake_axes else 'ztz85iia-probe'
OUT = DEV / 'build/modeling/toolkit-workspace/imports' / output_folder
OUT.mkdir(parents=True, exist_ok=True)

# The shipped .blend still references the developer's E:/Meshes folder.
for image in bpy.data.images:
    local = SOURCE / image.name
    if local.is_file():
        image.filepath = str(local)
        image.reload()

materials = {}
for key, texture in [('body','M1_Abrams.png'),('tracks','M1_Abrams_tracks.png'),('machinegun','M240_tank.png')]:
    material = bpy.data.materials.new('rd_probe_' + key)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = 0.7
    shader.inputs['Metallic'].default_value = 0.15
    image = bpy.data.images.load(str(SOURCE/texture),check_existing=True)
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    material.node_tree.links.new(node.outputs['Color'],shader.inputs['Base Color'])
    materials[key] = material

dependency = bpy.context.evaluated_depsgraph_get()
# Explicit pivot empties avoid mesh names being mistaken for their parent's role.
# WARNO's extra guns remain static decoration; the RD donor has two turrets.
for obj in list(bpy.data.objects):
    if obj.name.lower().startswith('fx_tourelle') and not obj.name.lower().startswith(('fx_tourelle1_', 'fx_tourelle2_')):
        bpy.data.objects.remove(obj, do_unlink=True)

for obj in list(bpy.data.objects):
    if obj.type != 'MESH' or not obj.name.startswith(('Chassis', 'Tourelle_', 'Axe_Canon_', 'Canon_')):
        continue
    role, world, parent = obj.name, obj.matrix_world.copy(), obj.parent
    children = [(child, child.matrix_world.copy()) for child in obj.children]
    obj.name = role + '_geometry'
    pivot = bpy.data.objects.new(role, None)
    bpy.context.collection.objects.link(pivot)
    pivot.parent = parent
    pivot.matrix_world = world
    obj.parent = pivot
    obj.matrix_world = world
    for child, child_world in children:
        child.parent = pivot
        child.matrix_world = child_world

for obj in list(bpy.data.objects):
    if obj.type != 'MESH':
        continue
    old = ' '.join(m.name for m in obj.data.materials if m).lower()
    data = bpy.data.meshes.new_from_object(obj.evaluated_get(dependency))
    obj.modifiers.clear()
    obj.data = data
    obj.vertex_groups.clear()
    obj.data.materials.clear()
    key = 'tracks' if 'chenille' in obj.name.lower() else 'machinegun' if 'm240' in old else 'body'
    obj.data.materials.append(materials[key])
    for poly in obj.data.polygons:
        poly.material_index = 0

for obj in list(bpy.data.objects):
    if obj.type == 'ARMATURE':
        bpy.data.objects.remove(obj,do_unlink=True)
chassis = bpy.data.objects['Chassis']
for obj in bpy.data.objects:
    if obj != chassis and obj.parent is None and obj.type in ('MESH','EMPTY'):
        world = obj.matrix_world.copy()
        obj.parent = chassis
        obj.matrix_world = world

for name in ('Tourelle_01','Axe_Canon_01','Canon_01','Tourelle_02','Axe_Canon_02','Fx_Tourelle1_Tir_01'):
    assert name in bpy.data.objects, name
bpy.context.scene.unit_settings.system='METRIC'
# Retail mesh vertices and pivots use the same small authoring coordinate
# system. Meter-based FBX applied a 100x geometry conversion while the Toolkit
# retained meter-valued rigid pivots, making the mesh huge relative to its rig.
# Bake both geometry and translations to ~2 authoring units per source meter,
# then export centimetre metadata so no additional 100x conversion is needed.
model_scale = 2.0
worlds = {obj: obj.matrix_world.copy() for obj in bpy.data.objects}
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        obj.data.transform(Matrix.Scale(model_scale, 4))
def depth(obj):
    return 0 if obj.parent is None else 1 + depth(obj.parent)
for obj in sorted(bpy.data.objects, key=depth):
    world = worlds[obj]
    world.translation *= model_scale
    obj.matrix_world = world
bpy.context.view_layer.update()
bpy.context.scene.unit_settings.scale_length=0.01
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'m1_rigid_probe.blend'))

if bake_axes:
    # Re-express each mesh and pivot in the FBX basis before the exporter applies
    # its global axis conversion. Their positions in the exported scene agree
    # with V2, but the runtime operators see the retail rest orientation.
    to_fbx = axis_conversion(to_forward='-Z', to_up='Y').to_4x4()
    to_blender = to_fbx.inverted()
    objects = sorted(bpy.data.objects, key=depth)
    worlds = {obj: obj.matrix_world @ to_blender for obj in objects}
    for obj in objects:
        if obj.type == 'MESH':
            obj.data.transform(to_fbx)
        obj.matrix_world = worlds[obj]
    bpy.context.view_layer.update()

bpy.ops.export_scene.fbx(filepath=str(OUT/'m1_rigid_probe.fbx'),use_selection=False,
                         object_types={'MESH','EMPTY'},use_mesh_modifiers=True,
                         add_leaf_bones=False,bake_anim=False,path_mode='COPY',
                         embed_textures=True,axis_forward='-Z',axis_up='Y',
                         apply_unit_scale=True)
report = dict(source=str(SOURCE/'M1_Abrams.blend'),target_unit=20066,target_name='ZTZ-85-IIA',
              fbx=str(OUT/'m1_rigid_probe.fbx'), objects=len(bpy.data.objects),
              preserved_pivots=['Chassis','Tourelle_01','Axe_Canon_01','Canon_01','Tourelle_02','Axe_Canon_02'],
              tracks='static rest geometry for initial proof',materials='three simple diffuse materials',
              authoring_units_per_source_meter=model_scale,fbx_unit_scale=0.01,
              rebase_fbx_axes=bake_axes,
              target_binding='pending Toolkit model import',game_modified=False)
(OUT/'probe_asset.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('RIGID_PROBE_EXPORTED',str(OUT/'m1_rigid_probe.fbx'))
