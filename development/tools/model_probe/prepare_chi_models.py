"""Blender 4.5. Export segmented models with shared external art and Toolkit bridges."""
import json
import sys
from pathlib import Path
from math import pi
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as sc
from prepare_rotary import node
from shared_liveries import library,texcoords

DEV=Path(__file__).resolve().parents[2]
ART=DEV/'build/modeling/toolkit-workspace/imports'
PARTS=DEV/'build/modeling/chi-parts'


def paint_mesh(parent,verts,faces,colors,material,spec):
    # Project on the dominant plane of each triangle, anchored in model
    # space so the same colour blocks continue across neighbouring pieces.
    tri=verts[faces]
    norms=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    axis=np.argmax(abs(norms),axis=1)
    u=np.where((axis==0)[:,None],tri[:,:,1],tri[:,:,0])
    v=np.where((axis==2)[:,None],tri[:,:,1],tri[:,:,2]-3.)
    uv=np.stack([.5+u/40,.75+v/36],axis=-1)
    np.clip(uv,[.004,.503],[.996,.996],out=uv)
    sel=colors>=0
    c=colors[sel]
    uv[sel]=np.stack([(c%4+.5)/4,.5-(c//4+.5)*192/2048],axis=1)[:,None,:]+np.array([[-.021,-.021],[.021,-.021],[0,.021]])
    name=parent.name+'_geometry'
    mesh=bpy.data.meshes.new(name)
    inv=parent.matrix_world.inverted()
    local=(verts-np.array(parent.matrix_world.translation))@np.array(inv.to_3x3()).T
    mesh.from_pydata(local.tolist(),[],faces.tolist())
    mesh.update()
    layer=mesh.uv_layers.new()
    layer.data.foreach_set('uv',uv.astype('f').ravel())
    mesh.materials.append(material)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=parent
    return obj


def add_markings(obj,spec):
    # Find a continuous side panel on each side. Skip a decal if the
    # surface is recessed, heavily faceted, or smaller than the glyphs.
    from mathutils.bvhtree import BVHTree
    m=obj.data
    tree=BVHTree.FromPolygons([v.co for v in m.vertices],[p.vertices[:] for p in m.polygons])
    from bmesh import new
    bm=new()
    bm.from_mesh(m)
    layer=bm.loops.layers.uv.active
    for s in (-1,1):
        def ray(x,z):
            return tree.ray_cast((x,s*20,z),(0,-s,0))[0]
        glyphs=spec['insignia']+' '+spec['number']
        for size in (.43,.32,.23):
            found=False
            for z in np.linspace(4.5,1.1,11):
                for x in (0,-3,3,-5,5,-7,7,-1.5,1.5,4,-4):
                    row=[glyphs.split()[0],*spec['number']]
                    pts=[]
                    for j,char in enumerate(row):
                        cx=x-s*size*(j-len(row)/2)*.89
                        pts.extend(ray(cx-s*a*size*.43,z+b*size*.5) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)])
                    if any(p is None for p in pts) or np.ptp([p.y for p in pts])>.035 or abs(pts[0].y)<1.18:
                        continue
                    if any((p:=ray((a.x+b.x)/2,z)) is None or abs(p.y-a.y)>.021 for a,b in zip(pts[::4],pts[1::4])):
                        continue
                    for j,char in enumerate(row):
                        face=bm.faces.new([bm.verts.new(p+Vector((0,s*.022,0))) for p in pts[j*4:j*4+4]])
                        for loop,uv in zip(face.loops,texcoords(char,'CHI')):
                            loop[layer].uv=uv
                    found=True
                    break
                if found:break
            if found:break
    bm.to_mesh(m)
    bm.free()
    m.update()


def make(i,key):
    a=np.load(PARTS/f'{i}.npz')
    meta=json.loads(str(a['meta']))
    p=meta['pivots']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    spec,atlas=library(key)
    image=bpy.data.images.load(str(atlas))
    mat=bpy.data.materials.new('CHI_'+spec['scheme'])
    mat.use_nodes=True
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    root=node('Chassis')
    piv={'Chassis':root}
    air=i in (1,2)
    store=key=='DF17LOAD'
    def attach(name,parent,xyz):
        bpy.context.view_layer.update()
        child=node(name,parent,parent.matrix_world.inverted()@Vector(xyz))
        piv[name]=child
        return child
    if air:
        for j in ('1','2'):
            n='Helice_LS_'+j
            mount=node('Bloc_Moteur_'+j,root,p[n])
            if j=='2':
                mount.rotation_euler[0]=-pi/2
            piv[n]=node(n,mount)
        for name,pos in {'Cockpit':(4,0,0),'Fx_Leurre':(-4,0,.6),'Fx_Chaleur_1':(-2,1,1),
                         'Fx_Chaleur_2':(-2,-1,1),'Fx_Stress_01':(1,1,1),'Fx_Stress_02':(1,-1,1)}.items():
            node(name,root,pos)
        if key in ('Z20H','Z8L'):
            # Only armed transport cards keep the small native side mount.
            cabin=(1.9,-1.86,-.66) if i==1 else (2.26,-2.04,-.26)
            turn=node('Tourelle_01',root,cabin)
            aim=node('Axe_Canon_01',turn)
            gun=node('Canon_01',aim)
            for parent,dims,center in [(turn,(.34,.34,.42),(-.1,.12,0)),(gun,(1.64,.13,.13),(.72,0,0))]:
                bpy.ops.mesh.primitive_cube_add(size=1)
                obj=bpy.context.object
                obj.name=parent.name+'_geometry'
                obj.parent=parent
                obj.location=center
                obj.scale=dims
                obj.data.materials.append(mat)
                for l in obj.data.uv_layers.active.data:
                    l.uv=(.125,.36)
            node('Fx_Tourelle1_Tir_01',gun,(1.54,0,0))
    elif not store:
        for name,pos in p.items():
            if name.startswith('Roue_'):
                track=node(name.replace('Roue_','Roue_Elev_'),root,pos)
                piv[name]=node(name,track)
        for j in ('1','2'):
            n='Tourelle_0'+j
            if n not in p:continue
            turn=attach(n,root,p[n])
            name='Canon_0'+j
            tilt=attach('Axe_Canon_0'+j,turn,p[name])
            geo=node(name,tilt)
            piv[name]=geo
            end='Fx_Tourelle'+j+'_Tir_01'
            for k in (1,2):
                xyz=list(p[end])
                if k==2:xyz[1]*=-1
                attach(end[:-1]+str(k),geo,xyz)
        if 'radar' in p:attach('radar',piv['Tourelle_01'],p['radar'])
        for name,pos in p.items():
            if name.startswith('AA_'):
                attach(name,piv['Canon_02' if i==49 else 'Canon_01'],pos)
        for name,pos in {'Fx_Moteur':(4,0,3),'Fx_Incendie':(0,0,4),'FX_Stress_01':(3,0,3),
                         'Fx_Stress_02':(-3,0,3)}.items():
            node(name,root,pos)
        for side in 'GD':
            pos=list(p[sorted(x for x in p if x.startswith('Roue_'+side))[-1]])
            pos[2]=.12
            node('FX_Fumee_Roue_'+side+'1',root,pos)
    bpy.context.view_layer.update()
    for name,count in meta['parts'].items():
        if (name=='Load')!=store:continue
        v,f,m=[a[name+'_'+suffix] for suffix in ('v','f','m')]
        if i==50 and name=='Chassis':
            # The two roof details on this artwork float above the cab.
            # Extend only the two bottom rings into the roof at z=5.95.
            bases=(v[:,0]>9)&(v[:,2]>6.8)&(v[:,2]<6.9)
            assert len(np.intersect1d(np.flatnonzero(bases),f))==24
            v[bases,2]=5.91
        if store:
            v-=np.array(p['AA_1_1'])
            name='Chassis'
        x,y,z=v[f].mean(1).T
        color=np.full(count,-1)
        if name.startswith('Roue_'):
            pos=p[name]
            r=np.hypot(x-pos[0],z-pos[2])/pos[2]
            color[:]=np.select([r>.63,r>.53,r<.22],[4,5,6],default=1)
        elif name.startswith('Helice'):
            color[:]=5
        elif name=='Chassis' and not store:
            if not air:color[z<1.98]=5
            if i==1:
                color[m==17]=7
                color[np.isin(m,[14,31,39])]=4
            if i==2:
                color[np.isin(m,[7,9,10])]=7
                color[z<-2.58]=4
            if i==8:
                color[m==0]=7
                color[m==2]=5
            if i==13:
                color[m==15]=7
            if i==49:color[m==0]=7
            if i in (7,12,31,32,34,38,50):
                start,bottom,top={7:(3.7,4.28,6.08),12:(5.8,4.99,6.87),31:(10,5.16,6.5),
                  32:(10,5.16,6.5),34:(3.2,4.28,5.8),38:(7.8,4.8,6.35),50:(9,4.18,5.81)}[i]
                glass=v[f][:,:,2]
                color[(x>start)&(glass.min(1)>bottom-.08)&(glass.max(1)<top+.08)&(np.ptp(glass,axis=1)>.4)]=7
        if store:
            # A single unrigged mesh breaks Toolkit's LOD table. Two
            # rigid groups move together under one external socket.
            aft=x<-5
            tail=node('Tail',root,(-5,0,0))
            bpy.context.view_layer.update()
            idx,ix=np.unique(f[aft],return_inverse=True)
            paint_mesh(tail,v[idx],ix.reshape(-1,3),color[aft],mat,spec)
            idx,ix=np.unique(f[~aft],return_inverse=True)
            v,f,color=v[idx],ix.reshape(-1,3),color[~aft]
        obj=paint_mesh(piv[name],v,f,color,mat,spec)
        if name=='Chassis' and not store:
            main=obj
            add_markings(obj,spec)
        if store:main=obj
    sc.OUT=ART/('chi-jets' if air else 'c625' if key=='C625E' else 'chi-ground/'+key)
    (sc.OUT/'bridge').mkdir(parents=True,exist_ok=True)
    stem=key if air else 'c625' if key=='C625E' else 'cargo'
    sc.publish(stem,main.data,main,image,atlas)
    if '--preview' in sys.argv:
        sc.preview(stem,None,.44 if i in (31,32,33) else .36 if air or i in (38,50) else .275)
        if not air:
            (sc.OUT/'preview.png').write_bytes((sc.OUT/(stem+'-front.png')).read_bytes())


if __name__=='__main__':
    keys=[s for s in sys.argv[sys.argv.index('--')+1:] if not s.startswith('--')] if '--' in sys.argv else []
    for i,entry in json.loads((DEV/'mod/chi_models.json').read_bytes()).items():
        for key in entry['models']:
            if not keys or key in keys:
                make(int(i),key)
