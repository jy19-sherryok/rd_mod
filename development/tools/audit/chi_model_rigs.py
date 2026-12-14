"""Blender 4.5 offline audit for locally supplied CHI models and Toolkit's saved FBX."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np

DEV=Path(__file__).resolve().parents[2]
WORK=DEV/'build/modeling/toolkit-workspace'
ART=WORK/'imports'
MOD=WORK/'mods/ztz99a_chi'
sys.path.insert(0,str(DEV/'tools/model_probe'))
from shared_liveries import library
from strip_pilots import strip_pilots


def geometry(imported):
    groups={}
    for obj in bpy.data.objects:
        if obj.type!='MESH':
            continue
        mesh=obj.data
        assert mesh.uv_layers.active and mesh.polygons
        if imported:
            group,=obj.vertex_groups
            name=group.name.removesuffix('_geometry')
            assert obj.find_armature() is not None
            assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in mesh.vertices)
        else:
            name=obj.parent.name
        assert name not in groups
        pts=np.array([obj.matrix_world@v.co for v in mesh.vertices])*(100 if imported else 1)
        assert np.isfinite(pts).all()
        mesh.calc_loop_triangles()
        idx=np.empty(3*len(mesh.loop_triangles),dtype='i')
        mesh.loop_triangles.foreach_get('vertices',idx)
        # Compare the covered surface independently of UV seams and
        # coincident triangle copies. Keep the raw count for the budget.
        indices=idx.reshape(-1,3)
        _,vertices=np.unique(pts,axis=0,return_inverse=True)
        _,unique=np.unique(np.sort(vertices[indices],axis=1),axis=0,return_index=True)
        a,b,c=pts[indices[unique]].transpose(1,0,2)
        area=np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()*.5
        groups[name]=(len(indices),np.stack((pts.min(0),pts.max(0))),area,len(unique))
    return groups


def check(i,key,source_only=False):
    base=ART/('chi-jets/'+key if i in (1,2) else 'c625/c625' if key=='C625E' else 'chi-ground/'+key+'/cargo')
    _,atlas=library(key)
    master=base.with_suffix('.fbx').read_bytes()
    assert atlas.name.encode() in master and b'\x89PNG' not in master
    assert atlas.read_bytes() in (base.parent/'bridge'/(base.name+'.fbx')).read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(base.with_suffix('.blend')),load_ui=False)
    img,=[img for img in bpy.data.images if img.source=='FILE']
    assert not img.packed_file and Path(bpy.path.abspath(img.filepath)).samefile(atlas)
    expected=geometry(False)
    anchors={o.name:o.parent.name for o in bpy.data.objects if o.type=='EMPTY' and o.parent}
    aa={name for name in anchors if name.startswith('AA_')}
    n=8 if i==49 else int(key=='DF17')
    assert aa=={f'AA_1_{j}' for j in range(1,n+1)}
    assert all(anchors[k]==('Canon_02' if n==8 else 'Canon_01') for k in aa)
    assert not aa.intersection(expected)
    if i in (1,2):
        assert abs(expected['Chassis'][1][0,2]+3.15514)<.04
        assert ('Canon_01' in expected)==(key in ('Z20H','Z8L'))
        for j in ('1','2'):
            rotor='Helice_LS_'+j
            center=np.array(bpy.data.objects[rotor].matrix_world.translation)
            lo,hi=expected[rotor][1]-center
            # A static half-rotor can still have the correct parent and axis.
            for axis in (0,1 if j=='1' else 2):
                assert min(-lo[axis],hi[axis])>.6*max(-lo[axis],hi[axis])
    elif key!='DF17LOAD':
        wheels={k for k in expected if k.startswith('Roue_')}
        assert len(wheels)>=4 and len(wheels)%2==0
        for name in wheels:
            assert anchors[name]==name.replace('Roue_','Roue_Elev_')
            assert abs(expected[name][1][0,2])<.13,(key,name,expected[name][1])
    else:
        assert set(expected)=={'Chassis','Tail'} and anchors=={'Tail':'Chassis'}
    total=sum(count for count,_,_,_ in expected.values())
    if source_only:
        return total
    wsd=(MOD/f'source/units/XJU9_{key}_CHI.unit.wsd').read_text(encoding='utf8')
    fbx=MOD/f'assets/meshes/xju9_{key.lower()}_chi.fbx'
    assert f'@mesh "{fbx.name}"' in wsd and not strip_pilots(wsd)[1]
    assert atlas.read_bytes() in fbx.read_bytes()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    rig,=[o for o in bpy.data.objects if o.type=='ARMATURE']
    bones=rig.data.bones
    assert not any('pilot' in b.name.lower() for b in bones)
    # Toolkit omits the unused cockpit helper on pilot-free aircraft.
    anchors.pop('Cockpit',None)
    for k,parent in anchors.items():
        assert k in bones and bones[k].parent.name==parent,(key,k,parent)
    for j in ('1','2') if i in (1,2) else ():
        blade=bones['Helice_LS_'+j]
        assert abs((blade.tail_local-blade.head_local).normalized()[1 if j=='1' else 2])>.999
    got=geometry(True)
    assert expected.keys()==got.keys(),(key,expected.keys(),got.keys())
    for name,(count,bounds,area,unique) in expected.items():
        actual,box,converted,covered=got[name]
        assert unique<=actual<=count and abs(unique-covered)<=2,(key,name,count,actual,unique,covered)
        assert abs(converted-area)<max(.001,area*.001),(key,name,area,converted)
        assert np.allclose(box,bounds,atol=.04),(key,name,box,bounds)
    return sum(t for t,_,_,_ in got.values())


if __name__=='__main__':
    keys=[k for k in sys.argv[sys.argv.index('--')+1:] if not k.startswith('--')] if '--' in sys.argv else []
    for i,s in json.loads((DEV/'mod/chi_models.json').read_bytes()).items():
        for k in s['models']:
            if not keys or k in keys:
                print('PASS',k,check(int(i),k,'--source-only' in sys.argv),flush=True)
