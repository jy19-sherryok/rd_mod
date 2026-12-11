"""Create a private five-times FPV FBX; preserve the infantry drone asset."""
import bpy,json,sys
from pathlib import Path
from mathutils import Matrix
source,dest=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source))
def bounds():
    points=[o.matrix_world@v.co for o in bpy.data.objects if o.type=='MESH' for v in o.data.vertices]
    return [max(p[a] for p in points)-min(p[a] for p in points) for a in range(3)]
before=bounds()
# Saved Toolkit FBX uses a 1/100 authored rest basis that the compiler strips.
# Once rest transforms are baked, restore that conversion explicitly. Final
# SPK bounds, not this intermediate file's numeric units, prove display x5.
bake_factor=5*100
for o in bpy.data.objects:
    if o.parent is None:o.matrix_world=Matrix.Scale(bake_factor,4)@o.matrix_world
bpy.context.view_layer.update();after=bounds()
assert all(abs(b/a-bake_factor)<.01 for a,b in zip(before,after))
# Toolkit normalizes object scales while compiling. Bake scale into vertex and
# armature rest data, retaining world poses rather than relying on a root node.
worlds={o:o.matrix_world.copy() for o in bpy.data.objects}
for o in bpy.data.objects:
    o.parent=None;o.matrix_world=worlds[o]
bpy.ops.object.select_all(action='SELECT');bpy.context.view_layer.objects.active=next(o for o in bpy.data.objects if o.type=='MESH')
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
bpy.context.view_layer.update();assert all(abs(b/a-bake_factor)<.01 for a,b in zip(before,bounds()))
dest.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(dest),object_types={'MESH','ARMATURE'},add_leaf_bones=False,bake_anim=False,
    axis_forward='-Z',axis_up='Y',apply_unit_scale=True,path_mode='AUTO')
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(dest))
readback=bounds();assert all(abs(b/a-bake_factor)<.01 for a,b in zip(before,readback))
dest.with_suffix('.scale.json').write_text(json.dumps({'source':str(source),'before':before,'after':readback,'factor':5,'baked_fbx_factor':bake_factor,'toolkit_rest_basis':100},indent=2))
print('PASS private FPV x5',before,readback)
