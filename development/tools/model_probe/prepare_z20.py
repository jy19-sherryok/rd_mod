"""Blender 4.5. Run segment_chi.py 1 2 and z20_paint.py first."""
import hashlib
import json
import sys
from math import pi
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_showroom as sc
from prepare_rotary import node

DEV = Path(__file__).resolve().parents[2]
sc.OUT = DEV/'build/modeling/toolkit-workspace/imports/wz8'


from rotary_scale import FLOOR, GROUND, blade_factor, scale, oriented_ids


def geometry(parent, verts, faces, inks, mat, large=False):
    mesh=bpy.data.meshes.new(parent.name+'_geometry')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=.62)
    uv=mesh.uv_layers.new()
    for face,c in zip(mesh.polygons,inks,strict=True):
        for loop in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[loop].vertex_index].co
            if c<0:
                u=(x+20)/32 if large else (x+14)/21
                side=face.center.y>0
                height=112*(3.7-z) if large else 144*(1.8-z)
                v=(768*side+max(32,min(735,height)))/2048
                if side:
                    u=1-u
            elif c==3:
                t=(1.65-z)/2.3 if large else (.12-z)/1.9
                u,v=.4375,(1810+215*max(0,min(1,t)))/2048
            else:
                u,v=(c+.5)/8,.94
            uv.data[loop].uv=(u,1-v)
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(mesh.name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=parent
    return obj


def finish(parent,mat):
    geometry(parent,sc.v,sc.faces,sc.inks,mat)
    sc.v.clear()
    sc.faces.clear()
    sc.inks.clear()


def box(x,y,z,l,w,h,c):
    sc.slab([(x+i*l/2,y+j*w/2,z-h/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],(0,0,h),c)


def gun(root,mat,n,side=0):
    # Neutral geometry points down local X. The native turret's base angle
    # turns each door gun outboard, with independent aim and firing events.
    airframe=scale(False)
    door=bool(side)
    at=(.72,side*1.96,-.97) if door else (5.56,0,-2.23)
    if door:
        sc.tube((.72,side*1.48,-1.45),(.72,side*1.96,-1.35),.07,2)
        sc.tube((.72,side*1.96,-1.35),at,.057,1)
    else:
        sc.tube((5.56,0,-1.91),at,.30,6,18)
    finish(node('Mount_'+str(n),root),mat)
    yaw=node(f'Tourelle_{n:02}',root,at)
    drop=.1 if door else .33/airframe
    r=.105 if door else .32/airframe
    sc.tube((0,0,.04),(0,0,-drop*.6),r,1,16)
    for s in (-1,1):
        box(0,s*r*.74,-drop*.62,r*1.14,r*.34,drop*1.08,2)
    finish(yaw,mat)
    pitch=node(f'Axe_Canon_{n:02}',yaw,(0,0,-drop))
    barrel=node(f'Canon_{n:02}',pitch)
    size=1 if door else 1.65/airframe
    box(0,0,0,.55*size,.135*size,.16*size,1)
    box(-.26*size,0,.068*size,.22*size,.15*size,.05*size,2)
    if door:
        box(-.04,-side*.16,-.07,.25,.18,.24,6)
        box(-.38,0,-.04,.2,.08,.09,0)
        sc.tube((-.3,0,0),(-.4,0,-.2),.032,2)
        box(.29,0,.1,.032,.025,.075,2)
    for x,xx,radius,tone in ((.23,.67,.061,1),(.65,1.18,.033,0),(1.13,1.24,.049,2)):
        sc.tube((x*size,0,0),(xx*size,0,0),radius*size,tone,10)
    for j in range(5):
        x=(.34+j*.056)*size
        sc.tube((x,0,0),(x+.019,0,0),.066*size,0,10)
    node(f'Fx_Tourelle{n}_Tir_01',barrel,(1.24*size,0,0))
    finish(barrel,mat)


def racks(root,mat,aa):
    airframe=scale(False)
    # WZ_9_TY90: paired sockets alternate sides, then inner rail, then lower row.
    frame=node('Rack',root)
    if aa:
        frame=node('Canon_01',node('Axe_Canon_01',node('Tourelle_01',frame)))
    for i,s in enumerate((-1,1),1):
        box(-.36,2.42*s,-.31,.84,1.98,.144,6)
        sc.tube((-.33,s*1.48,-1.45),(-.33,s*2.62,-.38),.061,1)
        # Reduce the rack about its wing root, sockets included.
        start=len(sc.v)
        def point(x,y,z):
            return (-.36+(x+.36)/airframe,s*(1.56+(abs(y)-1.56)/airframe),-.31+(z+.31)/airframe)
        box(-.36,s*3.49,-.55,.76,.19,.45,1)
        for j,y in enumerate((3.816,3.165)):
            box(-.36,s*y,-.72,1.4,.11,.085,2)
            if aa:
                box(-.36,s*y,-1.252,1.4,.11,.085,2)
                for level in (0,1):
                    node(f'AA_1_{i+2*j+4*level}',frame,point(-.36,s*y,-.88-.532*level))
        box(-.36,s*3.49,-.72,.57,.84,.12,1)
        if aa:
            box(-.36,s*3.49,-1.25,.57,.84,.12,1)
            box(-.36,s*3.49,-.99,.45,.09,.55,1)
        else:
            box(-.36,s*2.47,-.5,.74,.17,.28,1)
            node(f'AS_1_{i}',root,point(-.36,s*2.47,-.64))
            node(f'AS_2_{i}',root,point(-.36,s*3.49,-.76))
        sc.v[start:]=[point(*v) for v in sc.v[start:]]
    finish(frame,mat)


def make(key):
    large=key.startswith('Z8L')
    airframe=scale(large)
    index='2' if large else '1'
    prefix='CN00'+index
    source=next((DEV.parent/'model resources/CHI').glob(prefix+'_*.glb'))
    expected=json.loads((DEV/'mod/chi_models.json').read_bytes())[index]['hash']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
    parts=np.load(DEV/f'build/modeling/chi-parts/{index}.npz')
    meta=json.loads(str(parts['meta']))
    assert meta['original']==(42846 if large else 59533)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    atlas=sc.OUT/(key+'_paint.png')
    image=bpy.data.images.load(str(atlas))
    mat=bpy.data.materials.new(prefix+'_'+key)
    mat.use_nodes=True
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    root=node('Chassis')
    for name in meta['parts']:
        v,f,m=[parts[name+'_'+suffix] for suffix in ('v','f','m')]
        if large and not name.startswith('Helice'):
            if name=='Wheels' or (name=='Rack' and key=='Z8LSUP'):
                continue
            if name=='Chassis':
                # The showroom uses Chassis for the grounded silhouette.
                # Bake all three fixed wheel sets into that bone, including
                # the scale correction that was previously on a parent node.
                f=np.vstack((f,parts['Wheels_f']+len(v)))
                v=np.vstack((v,parts['Wheels_v']))
                m=np.r_[m,parts['Wheels_m']]
            parent=root if name=='Chassis' else node(name,root)
            scene_v=v.astype('f')*airframe
            scene_v[:,2]+=FLOOR*(1-airframe)
            keep=oriented_ids((scene_v*(100/GROUND))[f])
            f,m=f[keep],m[keep]
            obj=geometry(parent,v.tolist(),f.tolist(),m,mat,True)
            if parent==root:
                main=obj
        elif name=='Chassis':
            ink=np.select([m==41,np.isin(m,[14,31,39]),np.isin(m,[22,23]),m==43],[3,0,1,2],default=-1)
            assert not np.any(m==17)
            if key=='Z20TR':
                ink[(m==41)&(v[f].mean(1)[:,0]<1.4)]=0
            main=geometry(root,v.tolist(),f.tolist(),ink,mat)
        else:
            hub=node('Bloc_Moteur_'+name[-1],root,meta['pivots'][name])
            if name.endswith('2'):
                hub.rotation_euler[0]=-pi/2
            blade=node(name,hub)
            bpy.context.view_layer.update()
            local=(v-np.array(hub.location))@np.array(hub.matrix_world.to_3x3())
            ink=np.where(np.linalg.norm(local[f].mean(1),axis=1)>(2.08 if name.endswith('2') else 9.74),4,5)
            local[:,:2]*=blade_factor(large,int(name[-1]))
            geometry(blade,local.tolist(),f.tolist(),m if large else ink,mat)
    if large:
        node('Cockpit',root,(8.3,0,.7))
        node('Fx_Leurre',root,(-6,0,-.55))
        for i,(x,y) in enumerate(((2.03,-1.48),(2.03,1.48),(-1.76,1.48)),1):
            node(f'FX_Chaleur_{i:02}',root,(x,y,2.18))
        if key=='Z8LTR':
            for i,(x,y) in enumerate(((2.66,2.37),(2.35,4.48)),1):
                for j,s in enumerate((-1,1),1):
                    node(f'Fx_Tourelle{i}_Tir_{j:02}',root,(x,s*y,-2.35))
    else:
        node('Cockpit',root,(4,0,-.66))
        node('Fx_Leurre',root,(-4,0,-.95))
    for i,s in enumerate((-1,1),1):
        if not large:
            node(f'FX_Chaleur_{i:02}',root,(-3.64,s*1.48,.73))
        node(f'Fx_Stress_{i:02}',root,(-1,s*1.54,.63))
        if key=='Z20TR':
            gun(root,mat,i,s)
    if key in ('Z20AA','Z20AT'):
        racks(root,mat,key=='Z20AA')
    if key=='Z20AT':
        gun(root,mat,1)
    # Bake uniform scale on the wheel plane. Keep bind scales at one so
    # turret, rotor and store operators do not inherit a second transform.
    for obj in scene.objects:
        if obj==root:
            continue
        obj.location*=airframe
        if obj.type=='MESH':
            obj.data.transform(Matrix.Scale(airframe,4))
        if obj.parent==root:
            if obj.type=='MESH':
                obj.data.transform(Matrix.Translation((0,0,FLOOR*(1-airframe))))
            else:
                obj.location.z+=FLOOR*(1-airframe)
    sc.publish(key,main.data,main,image,atlas)
    if '--preview' in sys.argv:
        sc.preview(key,None,.52 if large else .36,backface_culling=True)


if __name__=='__main__':
    for key in ('Z20SUP','Z20TR','Z20AA','Z20AT','Z8LSUP','Z8LTR'):
        if '--z8l-only' not in sys.argv or key.startswith('Z8L'):
            make(key)
