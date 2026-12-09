"""Raise the authored airframe, controls and anchors above the donor gear.

Run in Blender. Keep the independently rendered native landing gear unchanged.
Translate mesh vertices and armature rest joints together, preserving all local
axes, skin weights, dimensions, materials and topology.
"""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / 'development/build/modeling/toolkit-workspace'
OUT = WORK / 'imports/j20-ground-clearance'
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = WORK / 'mods/ztz99a_chi/assets/meshes/xju9_j20_chi.fbx'
TARGET_ROOT_HEIGHT = 0.025
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE))
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
assert len(rigs) == 1
points_before = {o: [o.matrix_world @ v.co for v in o.data.vertices] for o in meshes}
weights_before = {o: [[(g.group, g.weight) for g in v.groups] for v in o.data.vertices] for o in meshes}
rig = rigs[0]
root_bone = rig.data.bones.get('Chassis')
assert root_bone is not None and root_bone.parent is None
root_height = (rig.matrix_world @ root_bone.matrix_local).translation.z
assert min(abs(root_height), abs(root_height - TARGET_ROOT_HEIGHT)) < 1e-6
# A second run must not raise an already corrected saved model again.
DELTA = Vector((0, 0, TARGET_ROOT_HEIGHT - root_height))
bones_before = {b.name: rig.matrix_world @ b.matrix_local for b in rig.data.bones}
for obj in meshes:
    local_delta = obj.matrix_world.inverted().to_3x3() @ DELTA
    obj.data.transform(Matrix.Translation(local_delta))
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
joint_delta = rig.matrix_world.inverted().to_3x3() @ DELTA
for bone in rig.data.edit_bones:
    bone.head += joint_delta
    bone.tail += joint_delta
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()
for obj in meshes:
    for point, vertex in zip(points_before[obj], obj.data.vertices):
        assert (obj.matrix_world @ vertex.co - point - DELTA).length < 1e-7
    assert weights_before[obj] == [[(g.group, g.weight) for g in v.groups] for v in obj.data.vertices]
for bone in rig.data.bones:
    before = bones_before[bone.name]
    after = rig.matrix_world @ bone.matrix_local
    assert (after.translation - before.translation - DELTA).length < 1e-7
    assert max(abs(after[r][c] - before[r][c]) for r in range(3) for c in range(3)) < 1e-6
for material in bpy.data.materials:
    if 'WrdMaterialSpec' in material:
        spec = json.loads(material['WrdMaterialSpec'])
        for texture in spec['_textures']:
            if texture['_role'] == 'diffuseTextureNoAlpha':
                texture['_role'] = 'CombinedDSTexture'
        material['WrdMaterialSpec'] = json.dumps(spec, separators=(',', ':'))
output = OUT / 'j20-ground.fbx'
bpy.ops.export_scene.fbx(filepath=str(output), object_types={'MESH', 'ARMATURE'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False,
                         use_custom_props=True,
                         path_mode='COPY', embed_textures=True)
(OUT / 'lift-audit.json').write_text(json.dumps(dict(source=str(SOURCE), output=str(output),
    world_translation=list(DELTA), vertices=sum(len(o.data.vertices) for o in meshes),
    joints=len(rig.data.bones), axes_weights_and_topology_preserved=True), indent=2))

# Combine the new airframe with only the native train for an offline preview.
before_objects = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(WORK / 'imports/j20/original_j7c.fbx'))
native = set(bpy.data.objects) - before_objects
train = [o for o in native if o.type == 'MESH' and any(g.name == 'train' for g in o.vertex_groups)]
assert len(train) == 1
for obj in native:
    if obj.type == 'MESH' and obj not in train:
        bpy.data.objects.remove(obj, do_unlink=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.background_type = 'WORLD'
scene.world = bpy.data.worlds.new('PreviewWorld')
scene.world.color = (0.16, 0.16, 0.16)
scene.render.resolution_x = 1400
scene.render.resolution_y = 620
camera = bpy.data.objects.new('PreviewCamera', bpy.data.cameras.new('PreviewCamera'))
bpy.context.collection.objects.link(camera)
scene.camera = camera
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 0.38
center = Vector((0, 0, 0.004))
camera.location = center + Vector((0, -0.8, 0.08))
camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = str(OUT / 'gear-side.png')
bpy.ops.render.render(write_still=True)
print('Lifted airframe and anchors together:', output)
