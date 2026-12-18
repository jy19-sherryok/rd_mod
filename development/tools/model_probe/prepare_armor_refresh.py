"""Blender: -b -P prepare_armor_refresh.py -- --preview [keys...]."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as sc
sc.OUT=sc.OUT.parent/'wz8'
BASE=sc.OUT.parents[2]/'armor'
GROUND=sc.OUT.parent/'chi-ground'
args=sys.argv[sys.argv.index('--')+1:]
keys=[a for a in args if not a.startswith('--')]


def build(key):
    if key in ('Z96B','ZTL11','ZTD05'):
        import assault_rigs
        assault_rigs.build(key)
    elif key.startswith('Z99'):
        import ztz99
        ztz99.build(key)
    else:
        if key=='Q15':
            file=BASE/'ZTQ.blend'
        elif key in ('Z100','Z100FS','ZBD04A'):
            file=GROUND/key/'cargo.blend'
        else:
            file=sc.OUT/(key+'.blend')
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False)
    if key in ('Q15','Z100','Z100FS','ZBD04A'):
        from armor_fit import fit
        fit(key)
    tex=sc.OUT/(key+'_paint.png')
    img=bpy.data.images.load(str(tex),check_existing=False)
    mat=bpy.data.materials.new('RD_Private_'+key)
    mat.use_nodes=True
    t=mat.node_tree.nodes.new('ShaderNodeTexImage')
    t.image=img
    mat.node_tree.links.new(t.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH':
            obj.data.materials.clear()
            obj.data.materials.append(mat)
            for p in obj.data.polygons:
                p.material_index=0
            assert obj.data.uv_layers.active
    obj=bpy.data.objects['Chassis_geometry']
    sc.publish(key,obj.data,obj,img,tex)
    if '--preview' in args:
        sc.preview(key,None,.34 if key.startswith(('WZ','GJ')) else .355,backface_culling=True)


for key in keys or ['Z99A','Z99B','Q15','Z100','Z100FS','ZBD04A','WZ8','GJ11AT','GJ11LB']:
    build(key)
