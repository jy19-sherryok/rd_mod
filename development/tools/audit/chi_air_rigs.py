"""Blender 4.5 offline audit of the five CHI airframes and separate landing gear."""
from pathlib import Path
import bpy
import sys

WORK = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace'
ART = WORK/'imports/chi-jets'
ATLAS = WORK/'imports/shared/CHI/coastal.png'
MODELS = ('J36','JXDS','GJ11','WZ8','WZ7')


def faces():
    return sum(len(f.vertices)-2 for obj in bpy.data.objects if obj.type=='MESH'
               for f in obj.data.polygons)


def inspect(key, atlas, source_only):
    gear = key.startswith('LG')
    master = (ART/(key+'.fbx')).read_bytes()
    assert b'coastal.png' in master and b'\x89PNG' not in master
    assert atlas in (ART/'bridge'/(key+'.fbx')).read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(ART/(key+'.blend')),load_ui=False)
    image, = [img for img in bpy.data.images if img.source=='FILE']
    assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(ATLAS)
    geom = bpy.data.objects['Chassis_geometry']
    points = [geom.matrix_world @ v.co for v in geom.data.vertices]
    assert min(p.z for p in points)>-2 if not gear else min(p.z for p in points)<-3
    if gear:
        # The three groups of wheels must touch the same showroom floor.
        ground = [p for p in points if abs(p.z+3.15514)<.002]
        assert all(any(test(p) for p in ground) for test in (
            lambda p:p.x>0 and abs(p.y)<.5,
            lambda p:p.x<0 and p.y>1,
            lambda p:p.x<0 and p.y<-1))
    total = faces()
    if not source_only:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fbx = WORK/'mods/ztz99a_chi/assets/meshes'/('xju9_'+key.lower()+'_chi.fbx')
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        assert faces()==total
        rig, = [o for o in bpy.data.objects if o.type=='ARMATURE']
        names = set(rig.data.bones.keys())
        assert not any('pilot' in name.lower() for name in names)
        expected = {'Chassis','FrontAxle' if gear else 'Canon_01_geometry'}
        mounts = {f'AA_{g}_{i+1}' for g,n in ((1,2),(2,6)) for i in range(n)}
        assert {b for b in names if b.startswith('AA_')}==(mounts if key in MODELS[:2] else set())
        for obj in bpy.data.objects:
            if obj.type!='MESH':
                continue
            assert obj.find_armature()==rig and obj.data.uv_layers.active
            group, = obj.vertex_groups
            expected.remove(group.name)
            assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in obj.data.vertices)
        assert not expected
    print('PASS',key,total,'source' if source_only else 'import')


if __name__=='__main__':
    atlas = ATLAS.read_bytes()
    for aircraft in MODELS:
        for key in (aircraft,'LG'+aircraft):
            inspect(key,atlas,'--source-only' in sys.argv)
