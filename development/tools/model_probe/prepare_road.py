"""Blender 4.5. Use road_art.py first."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare_rotary import node
import prepare_showroom as sc

DEV=Path(__file__).resolve().parents[2]
sc.OUT=DEV/'build/modeling/toolkit-workspace/imports/wz8'


def make(index,key):
    parts=np.load(DEV/f'build/modeling/chi-parts/road{index}.npz')
    meta=json.loads(str(parts['meta']))
    p=meta['pivots']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    atlas=sc.OUT/(key+'_paint.png')
    image=bpy.data.images.load(str(atlas))
    mat=bpy.data.materials.new('CHI_'+key)
    mat.use_nodes=True
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    root=node('Chassis')
    piv={'Chassis':root}
    for name,pos in p.items():
        if name.startswith('Roue_'):
            piv[name]=node(name,node(name.replace('Roue_','Roue_Elev_'),root,pos))
    if index not in (13,'13M'):
        turn=node('Tourelle_01',root,p['Tourelle_01'])
        tilt=node('Axe_Canon_01',turn,Vector(p['Canon_01'])-Vector(p['Tourelle_01']))
        gun=node('Canon_01',tilt)
        piv.update(Tourelle_01=turn,Canon_01=gun)
        muzzle='Fx_Tourelle1_Tir_01'
        node(muzzle,gun,Vector(p[muzzle])-Vector(p['Canon_01']))
        if key=='Z09CMD':
            piv['Rails']=node('Rails',turn)
            for n in (1,2):
                name='AA_1_'+str(n)
                node(name,turn,Vector(p[name])-Vector(p['Tourelle_01']))
    for side in 'GD':
        pos=list(p[sorted(x for x in p if x.startswith('Roue_'+side))[-1]])
        pos[2]=.12
        node('FX_Fumee_Roue_'+side+'1',root,pos)
    for name,pos in {'Fx_Moteur':(4,0,3),'Fx_Incendie':(0,0,4),'FX_Stress_01':(3,0,3),
                     'Fx_Stress_02':(-3,0,3)}.items():
        node(name,root,pos)
    for name in meta['names']:
        if name=='Rails' and key!='Z09CMD':
            continue
        parent=piv[name] if name in piv else node(name,root)
        bpy.context.view_layer.update()
        verts,faces,uv=[parts[name+'_'+suffix] for suffix in ('v','f','uv')]
        mesh=bpy.data.meshes.new(name+'_geometry')
        mesh.from_pydata((verts-np.array(parent.matrix_world.translation)).tolist(),[],faces.tolist())
        mesh.update()
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=.68)
        layer=mesh.uv_layers.new()
        layer.data.foreach_set('uv',uv.astype('f').ravel())
        mesh.materials.append(mat)
        obj=bpy.data.objects.new(mesh.name,mesh)
        scene.collection.objects.link(obj)
        obj.parent=parent
        if parent==root:
            main=obj
    if index==3:
        from armor_fit import fit
        fit(key)
    sc.publish(key,main.data,main,image,atlas)
    if '--preview' in sys.argv:
        sc.preview(key,None,.37,backface_culling=True)


if __name__=='__main__':
    if '--mengshi' in sys.argv:
        make(8,'MSAPC')
        make('13M','MSLOG')
        sys.exit(0)
    for i,key in [(3,'Z09CMD'),(3,'ZBL09'),(13,'SX2300'),(34,'PCL161'),(34,'PCL161L')]:
        if '--ifv' not in sys.argv or i==3:
            make(i,key)
