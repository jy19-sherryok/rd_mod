"""Blender offline checks for the road vehicles after Toolkit import."""
import bpy
from pathlib import Path

WORK=Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace'
ART=WORK/'imports/wz8'


def check(key):
    bpy.ops.wm.open_mainfile(filepath=str(ART/(key+'.blend')),load_ui=False)
    image,=[img for img in bpy.data.images if img.source=='FILE']
    assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(ART/(key+'_paint.png'))
    parts=[o for o in bpy.data.objects if o.type=='MESH']
    assert len({obj.active_material.name for obj in parts})==1
    for o in parts:
        assert o.data.uv_layers.active
        if o.parent.name.startswith('Roue_'):
            assert abs(min((o.matrix_world@v.co).z for v in o.data.vertices))<.045
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=WORK/'mods/wz8_chi/assets/meshes'/('xju9_'+key.lower()+'_chi.fbx')
    bpy.ops.import_scene.fbx(filepath=str(path))
    rig,=[o for o in bpy.data.objects if o.type=='ARMATURE']
    bones=rig.data.bones
    assert not any('pilot' in b.name.lower() for b in bones)
    wheels=4 if key.startswith('Z') else 3
    for side in 'GD':
        for i in range(1,wheels+1):
            assert bones[f'Roue_{side}{i}'].parent.name==f'Roue_Elev_{side}{i}'
    if key!='SX2300':
        gun=bones['Fx_Tourelle1_Tir_01'].parent
        assert gun.name=='Canon_01' and gun.parent.name=='Axe_Canon_01'
        assert gun.parent.parent.name=='Tourelle_01'
        if key.startswith('PCL'):
            assert bones['Fx_Tourelle1_Tir_01'].head_local.y>7
    else:
        assert 'Tourelle_01' not in bones
    assert {b.name for b in bones if b.name.startswith('AA_')}==({'AA_1_1','AA_1_2'} if key=='Z09CMD' else set())
    if key=='Z09CMD':
        assert all(bones['AA_1_'+str(n)].parent.name=='Tourelle_01' for n in (1,2))
        assert bones['AA_1_1'].head_local.z>0>bones['AA_1_2'].head_local.z
    for obj in bpy.data.objects:
        if obj.type=='MESH':
            assert obj.find_armature()==rig and obj.data.uv_layers.active
            assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in obj.data.vertices)
    print('PASS',key,'wheel contacts, sockets, rigid bones, UV and external atlas')


for key in ('Z09CMD','ZBL09','SX2300','PCL161','PCL161L'):
    check(key)
