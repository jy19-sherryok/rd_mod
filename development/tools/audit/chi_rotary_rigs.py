"""Offline geometry, rig and texture checks for Blender 4.5."""
import sys
from pathlib import Path
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model_probe'))
from prepare_rotary import profiles
from chi_air_rigs import ART, WORK, faces

ATLAS = WORK/'imports/shared/CHI/coastal.png'


def check(key,source_only):
    if key in ('Z20H','Z8L'):
        from chi_model_rigs import check as external
        i,log=(1,'Z20L') if key=='Z20H' else (2,'Z8LOG')
        for variant in (key,log):
            print('PASS',variant,external(i,variant,source_only))
        return
    master = (ART/(key+'.fbx')).read_bytes()
    assert b'coastal.png' in master and b'\x89PNG' not in master
    assert ATLAS.read_bytes() in (ART/'bridge'/(key+'.fbx')).read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(ART/(key+'.blend')),load_ui=False)
    for image in bpy.data.images:
        if image.source=='FILE':
            assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(ATLAS)
    naval = key in ('Z20F','Z18F')
    tandem = key in ('Z10H','Z10AH','Z19H','Z21H')
    expected = {'Chassis','Helice_LS_1','Helice_LS_2'}
    if not naval:
        expected.update(('Tourelle_01','Canon_01'))
    mounts = set()
    if naval or tandem:
        for k,n in ([(1,2)] if naval else [(1,8),(2,4)]):
            mounts.update(f'AA_{k}_{i+1}' for i in range(n))
    objs = bpy.data.objects
    assert {o.parent.name for o in objs if o.type=='MESH'}==expected
    assert {o.name for o in objs if o.name.startswith('AA_')}==mounts
    for n in ('1','2'):
        blade = objs['Helice_LS_'+n]
        assert blade.parent.name=='Bloc_Moteur_'+n and blade.parent.parent==objs['Chassis']
        assert blade.location.length<.001
        axis = blade.matrix_world.to_3x3().col[2]
        assert abs(axis[2 if n=='1' else 1])>.999
    ground = [v.co for v in objs['Chassis_geometry'].data.vertices if abs(v.co.z+3.15514)<.002]
    assert min(p.x for p in ground)<0<max(p.x for p in ground)
    assert min(p.y for p in ground)<-1<1<max(p.y for p in ground)
    count = faces()
    if not source_only:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = WORK/'mods/ztz99a_chi/assets/meshes'/('xju9_'+key.lower()+'_chi.fbx')
        bpy.ops.import_scene.fbx(filepath=str(path))
        assert faces()==count
        rig, = [o for o in bpy.data.objects if o.type=='ARMATURE']
        bones = rig.data.bones
        assert not any('pilot' in b.name.lower() for b in bones)
        assert {b.name for b in bones if b.name.startswith('AA_')}==mounts
        for n in ('1','2'):
            blade = bones['Helice_LS_'+n]
            assert blade.parent.name=='Bloc_Moteur_'+n and blade.parent.parent.name=='Chassis'
            assert abs((blade.tail_local-blade.head_local).normalized()[1 if n=='1' else 2])>.999
        if not naval:
            assert bones['Canon_01'].parent.name=='Axe_Canon_01'
            assert bones['Axe_Canon_01'].parent.name=='Tourelle_01'
        for o in bpy.data.objects:
            if o.type=='MESH':
                assert o.find_armature()==rig and o.data.uv_layers.active
                group, = o.vertex_groups
                parent = group.name.removesuffix('_geometry')
                if parent!=group.name:
                    assert bones[group.name].parent.name==parent
                expected.remove(parent)
                assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in o.data.vertices)
        assert not expected
    print('PASS',key,count,'source' if source_only else 'import')


if __name__=='__main__':
    for name in profiles:
        check(name,'--source-only' in sys.argv)
