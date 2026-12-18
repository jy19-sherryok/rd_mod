"""Blender 4.5 offline checks for CN001 including Toolkit's skinned copies."""
from pathlib import Path
import json

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DEV=Path(__file__).resolve().parents[2]
WORK=DEV/'build/modeling/toolkit-workspace'
ART=WORK/'imports/wz8'


def check_clearance():
    parts=np.load(WORK.parent/'chi-parts/1.npz')
    v,f,m=[parts['Chassis_'+s] for s in ('v','f','m')]
    assert 17 not in m
    # The whole cabin used to face inwards while rotors looked correct.
    a,b,c=v[f].transpose(1,0,2)
    cross=np.cross(b-a,c-a)
    assert np.einsum('ij,ij->',a,cross)/6>100
    lateral=cross[:,1]*(a+b+c)[:,1]
    for k in (41,44):
        side=lateral[(m==k)&(abs((a+b+c)[:,1])>3)]
        assert side.sum()>.8*abs(side).sum()>0
    # Retain thin double-sided sheets. Reject coincident faces with the
    # same winding or mismatched material assignments.
    for name in ('Chassis','Helice_LS_1','Helice_LS_2'):
        faces,ids=[parts[name+'_'+s] for s in ('f','m')]
        order=(faces.argmin(1)[:,None]+np.arange(3))%3
        oriented=np.take_along_axis(faces,order,axis=1)
        assert len(faces)==len(np.unique(oriented,axis=0))
        _,first,index=np.unique(np.sort(faces),axis=0,return_index=True,return_inverse=True)
        assert np.array_equal(ids,ids[first[index.reshape(-1)]])
    # Look for parallel faces near each stabilizer cap, and for the upper
    # cabin panels that had previously shared the body surface.
    tree=BVHTree.FromPolygons(v,f,all_triangles=True)
    skin={15,24}
    for i in np.flatnonzero(np.isin(m,list(skin))):
        a,b,c=v[f[i]]
        normal=Vector(np.cross(b-a,c-a)).normalized()
        for _,other,j,distance in tree.find_nearest_range(Vector((a+b+c)/3),.005):
            if m[j]==44 and abs(normal.dot(other))>.96:
                raise ValueError(f'CN001 overlapping panel {i}/{j}: {distance}')


def check(key):
    bpy.ops.wm.open_mainfile(filepath=str(ART/(key+'.blend')),load_ui=False)
    objs=bpy.data.objects
    images=[img for img in bpy.data.images if img.source=='FILE']
    img,=images
    assert not img.packed_file and Path(bpy.path.abspath(img.filepath)).samefile(ART/(key+'_paint.png'))
    weights={o.parent.name for o in objs if o.type=='MESH'}
    assert len({o.active_material.name for o in objs if o.type=='MESH'})==1
    assert all(o.data.uv_layers.active for o in objs if o.type=='MESH')
    shell=objs['Chassis_geometry'].data
    pts=[v.co for v in shell.vertices if abs(v.co.z+3.15514)<.0125]
    assert min(v.co.z for v in shell.vertices)>-3.16
    assert max(v.co.x for v in shell.vertices)>8
    assert all(.01<uv.uv.y<.99 for uv in shell.uv_layers.active.data)
    assert min(p.x for p in pts)<0<max(p.x for p in pts)
    assert min(p.y for p in pts)<-1<1<max(p.y for p in pts)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=WORK/'mods/wz8_chi/assets/meshes'/('xju9_'+key.lower()+'_chi.fbx')
    bpy.ops.import_scene.fbx(filepath=str(path))
    rig,=[o for o in bpy.data.objects if o.type=='ARMATURE']
    bones=rig.data.bones
    assert not any('pilot' in b.name.lower() for b in bones)
    for i in (1,2):
        b=bones[f'Helice_LS_{i}']
        assert b.parent.name==f'Bloc_Moteur_{i}' and b.parent.parent.name=='Chassis'
        assert abs((b.tail_local-b.head_local).normalized()[i])>.999
    guns={'Z20SUP':0,'Z20TR':2,'Z20AA':0,'Z20AT':1}[key]
    for n in range(1,guns+1):
        gun=bones[f'Fx_Tourelle{n}_Tir_01'].parent
        assert gun.name==f'Canon_{n:02}' and gun.parent.name==f'Axe_Canon_{n:02}'
        assert gun.parent.parent.name==f'Tourelle_{n:02}'
    if key=='Z20TR':
        assert bones['Tourelle_01'].head_local.z>0>bones['Tourelle_02'].head_local.z
        for i in (1,2):
            muzzle=bones[f'Fx_Tourelle{i}_Tir_01']
            assert (muzzle.head_local-muzzle.parent.head_local).x>1.5
    sockets={b.name for b in bones if b.name.startswith(('AA_','AS_'))}
    expected={'Z20AA':{f'AA_1_{n}' for n in range(1,9)},
              'Z20AT':{f'AS_{i}_{n}' for n in (1,2) for i in (1,2)}}
    assert sockets==expected.get(key,set())
    if sockets:
        span=max(abs(bones[k].head_local.z) for k in sockets)
        assert 3.8<span<4.25
    for o in bpy.data.objects:
        if o.type!='MESH':
            continue
        group,=o.vertex_groups
        if group.name=='Chassis':
            # Recheck after Toolkit axis conversion and skinning, in FBX units.
            shell=bmesh.new()
            shell.from_mesh(o.data)
            assert shell.calc_volume(signed=True)>190 and o.matrix_world.determinant()>0
            shell.free()
        assert o.find_armature()==rig and o.data.uv_layers.active
        assert all(len(v.groups)==1 and v.groups[0].weight>.999 for v in o.data.vertices)
        weights.remove(group.name.removesuffix('_geometry'))
    assert not weights
    print('PASS',key,'skinning, sockets, pilots, rotors, material and ground contacts')


check_clearance()
for row in json.loads((DEV/'mod/weapon_targets.json').read_bytes())['z20']['airframes']:
    check(row['key'])
