"""Blender 4.5 offline audit of CHI airframes, propeller axes and separate landing gear."""
from pathlib import Path
import bpy
import bmesh
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_probe"))
from model_sources import CHI

WORK = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace'
ART = WORK/'imports/chi-jets'
FIGHTERS = ('J36','JXDS','J11B','J16','J16D','J15D','J15T','J35A')
PROPS = dict(KJ500=4,KJ600=2,KQ200=4,Y9EW=4,Y9EL=4,AG600=4,GJ2=1,BZK5=1,CH802=1,VTU=5)
MODELS = (*FIGHTERS,'GJ11','WZ8','WZ7','KJ2R','KJ3K','H6K','H6J',*PROPS)


def faces():
    return sum(len(f.vertices)-2 for obj in bpy.data.objects if obj.type=='MESH'
               for f in obj.data.polygons)


def check_uv(mesh):
    import numpy as np
    raw=np.array([tuple(v.uv) for v in mesh.uv_layers.active.data]).reshape(-1,3,2)
    assert raw.min()>=0 and raw.max()<=1
    flipped=raw.copy()
    flipped[:,:,1]=1-raw[:,:,1]
    for coords in (raw,flipped):
        rounded=coords.astype(np.float16).astype(np.float64)
        assert np.all(np.abs(np.linalg.det(rounded[:,1:]-rounded[:,:1]))>1e-9)


def check_skin(mesh):
    check_uv(mesh)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    bm.free()
    uv=mesh.uv_layers.active.data
    for f in mesh.polygons:
        a,b,c=[uv[i].uv for i in f.loop_indices]
        assert f.area>1e-6 and abs((b-a).cross(c-a))>1e-9


def inspect(key, source_only, cn135=False):
    gear = key.startswith(('LG','GEAR'))
    folder = WORK/'imports/wz8' if cn135 else ART
    gj = cn135 and 'GJ11' in key
    y20 = cn135 and key in ('Y20','LGY20')
    atlas = (CHI / "WZ-8/CN135_WZ-8wz-8_tex.png"
             if cn135 and key=='WZ8' else folder/(key+'_paint.png'))
    master = (folder/(key+'.fbx')).read_bytes()
    assert atlas.name.encode() in master and b'\x89PNG' not in master and b'coastal.png' not in master
    assert atlas.read_bytes() in (folder/'bridge'/(key+'.fbx')).read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(folder/(key+'.blend')),load_ui=False)
    image, = [img for img in bpy.data.images if img.source=='FILE']
    assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(atlas)
    geom = bpy.data.objects['Chassis_geometry']
    points = [geom.matrix_world @ v.co for v in geom.data.vertices]
    floor = -4.46*1.2 if y20 else -2.38 if gj else .285-3.508432/3 if cn135 else -3.15514
    if gear:
        assert abs(min(p.z for p in points)-floor)<.002
        if gj:
            assert abs(max(p.z for p in points)-floor-1.68059)<.002
        elif y20:
            assert abs(max(p.z for p in points)+1.01*1.2)<.01
        elif cn135:
            assert abs(max(p.z for p in points)-floor-3.508432/3)<.002
    elif cn135:
        check_skin(geom.data)
        if y20:
            assert abs(max(p.x for p in points)-min(p.x for p in points)-54.44)<.1
            assert abs(max(p.y for p in points)-min(p.y for p in points)-57.26)<.1
        assert min(p.z for p in points)>floor
    else:
        assert min(p.z for p in points)>-3
    shafts = {'Prop'+str(n) for n in range(1,PROPS.get(key,0)+1)}
    assert {obj.name for obj in bpy.data.objects if obj.name.startswith('Prop') and obj.type=='EMPTY'}==shafts
    for name in shafts:
        pivot = bpy.data.objects[name]
        assert pivot.parent.name=='Shaft'+name[4:] and pivot.parent.parent.name=='Chassis'
        blade, = pivot.children
        assert blade.type=='MESH' and min((blade.matrix_world@v.co).z for v in blade.data.vertices)>-3
    if gear:
        for name,sign in [('Train_Avant',1),('Train_Arriere',-1)]:
            contact=bpy.data.objects[name].location
            assert contact.x*sign>0 and abs(contact.z-floor)<.002
        # The three groups of wheels must touch the same showroom floor.
        ground = [p for p in points if abs(p.z-floor)<.002]
        assert all(any(test(p) for p in ground) for test in (
            lambda p:p.x>0 and abs(p.y)<.5,
            lambda p:p.x<0 and p.y>1,
            lambda p:p.x<0 and p.y<-1))
    total = faces()
    if not source_only:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mod = 'wz8_chi' if cn135 else 'ztz99a_chi'
        fbx = WORK/'mods'/mod/'assets/meshes'/('xju9_'+key.lower()+'_chi.fbx')
        assert atlas.read_bytes() in fbx.read_bytes()
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        assert faces()==total
        rig, = [o for o in bpy.data.objects if o.type=='ARMATURE']
        names = set(rig.data.bones.keys())
        assert not any('pilot' in name.lower() for name in names)
        expected = {'Chassis','FrontAxle' if gear else 'Airframe' if y20 else 'Canon_01_geometry'}
        if gear:
            for name,sign in [('Train_Avant',1),('Train_Arriere',-1)]:
                contact=rig.data.bones[name].head_local
                assert contact.x*sign>0 and abs(contact.y-floor)<.002
        expected.update(shafts)
        for name in shafts:
            bone = rig.data.bones[name]
            assert bone.parent.name=='Shaft'+name[4:] and bone.parent.parent.name=='Chassis'
            assert (bone.head_local-bone.parent.head_local).length<.001
            vertical = key=='VTU' and name!='Prop5'
            assert abs((bone.tail_local-bone.head_local).normalized()[1 if vertical else 0])>.999
        mounts = {f'AA_{g}_{i+1}' for g,n in ((1,2),(2,6)) for i in range(n)}
        expected_mounts=mounts if key in FIGHTERS else set()
        if gj and not gear:
            expected_mounts={'AA_1_1','AA_1_2'}
            clearance=.35921 if key=='GJ11AT' else .60559
            for n,side in [(1,-1),(2,1)]:
                mark=rig.data.bones[f'AA_1_{n}']
                x,z,y=mark.head_local
                assert mark.parent.name=='Chassis'
                assert abs(x-3.8)<.002 and abs(z-clearance-floor)<.002 and abs(y-side*7.4)<.002
        assert {b for b in names if b.startswith('AA_')}==expected_mounts
        for obj in bpy.data.objects:
            if obj.type!='MESH':
                continue
            assert obj.find_armature()==rig and obj.data.uv_layers.active
            group, = obj.vertex_groups
            if cn135 and not gear and group.name=='Chassis':
                check_uv(obj.data)
            expected.remove(group.name)
            assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in obj.data.vertices)
        assert not expected
    print('PASS',key,total,'source' if source_only else 'import')


if __name__=='__main__':
    cn135 = '--cn135' in sys.argv
    for aircraft in (('WZ8','GJ11AT','GJ11LB','Y20') if cn135 else MODELS):
        for key in (aircraft,'LG'+aircraft):
            inspect(key,'--source-only' in sys.argv,cn135)
    if not cn135:
        for key in ('GEAR10','GEAR20'):
            inspect(key,'--source-only' in sys.argv)
