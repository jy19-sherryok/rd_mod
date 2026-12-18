"""Blender: -b -P prepare_armor_refresh.py -- --preview [keys...]."""
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as sc
sc.OUT=sc.OUT.parent/'wz8'
BASE=sc.OUT.parents[2]/'armor'
GROUND=sc.OUT.parent/'chi-ground'
args=sys.argv[sys.argv.index('--')+1:]
keys=[a for a in args if not a.startswith('--')]


def kit(key):
    sys.argv[sys.argv.index('--')+1:]=['Z99B']
    import vehicle_art as va
    from vehicle_art import pivot,plate,disk,bind,rod
    import prepare_carriers as body
    # Reuse the project's wheel and track articulations. Replace the
    # placeholder vehicle_art material before writing either FBX.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    va.scene=bpy.context.scene
    va.scene.unit_settings.system='METRIC'
    va.scene.unit_settings.scale_length=.01
    va.paint=bpy.data.materials.new(key)
    va.woodland_hd=True
    va.source_paint=False
    pack=np.load(BASE/'kit.npz')
    def part(i,p,c=0,scale=(1,1,1)):
        v=pack['v'+str(i)]*scale+p
        f=pack['f'+str(i)]+len(va.verts)
        if np.prod(scale)<0:
            f=f[:,::-1]
        va.verts.extend(v.tolist())
        va.faces.extend(f.tolist())
        va.inks.extend([c]*len(f))
    chassis=body.configure((8.8,4.04,3.96,.91,(5.76,3.45,1.14,-1.14,-3.45,-5.76),0,'low'))
    part(32,(3.56,0,2.66))
    bind(chassis)
    part(36,(-5.35,0,2.435))
    bind(pivot('RearHull',(0,0,0),chassis))
    plate(-.2,0,2.23,14.82,5.16,2.31,1,.35)
    for s in (-1,1):
        plate(-.31,3.28*s,2.87,15.84,1.44,.65,1,.08)
        for i in range(10):
            plate(-7.98+i*.25,s*1.54,3.954,.13,2.05,.059,3)
        for y in (2.82,3.32):
            disk(8.13,y*s,3.13,.19,.34,0,4)
            disk(8.301,y*s,3.13,.138,.045,0,8)
        for x in (-7.92,-6.6,-5.28,-3.96,-2.64,-1.32,0,1.32,2.64,3.96,5.28,6.6,7.92):
            plate(x,4.11*s,3.59,1.285,.12,.32,0,.036)
    def wheel(x,y,z,r,s):
        disk(x,y,z,r,.70,1,4,24)
        disk(x,y+s*.43,z,r*.82,.17,1,1,20)
        disk(x,y+s*.53,z,r*.59,.055,1,0,20)
        disk(x,y+s*.56,z,r*.27,.11,1,1,14)
        for a in np.arange(8)*np.pi/4:
            disk(x+r*.42*np.cos(a),y+s*.57,z+r*.42*np.sin(a),.052,.075,1,6,6)
        if r>.8:
            part(117,(x,y+s*.37,z),0,(.94,s*.62,.94))
        else:
            part(112,(x,y+s*.4,z),6,(.95,s*.5,.95))
    body.wheel_disc=wheel
    body.finish_chassis()
    for s,i in [(1,40),(-1,34)]:
        part(i,(0,s*4.07,2.62))
        bind(pivot('Skirt_'+str(i),(0,0,0),chassis))
        mesh=bpy.data.objects['Skirt_'+str(i)+'_geometry'].data
        for loop in mesh.loops:
            x,y,z=mesh.vertices[loop.vertex_index].co
            mesh.uv_layers.active.data[loop.index].uv=(.5-s*x/17.95,1-(1696-(z-2.62)*77)/2048)
    turn=pivot('Tourelle_01',(.83,0,3.87),chassis)
    disk(.83,0,3.92,2.11,.36,2,1,36)
    part(89,(-.24,0,4.88))
    bind(turn)
    part(100,(-.85,0,7.01))
    bind(pivot('TurretRoof',(.83,0,3.87),turn))
    part(85,(-2.53,0,5.20),1)
    for s,n in [(1,26),(-1,10)]:
        part(n,(-1.47,3.71*s,5.27),1)
        for j in range(4):
            x=-3.97+j*.75
            plate(x,3.655*s,5.24,.687,.086,.994,0,.042)
            plate(x,3.70*s,5.51,.226,.042,.085,3)
        for z in (4.86,5.62):
            rod((-4.51,s*3.77,z),(-1.31,s*3.77,z),.036,1)
        for j in range(5):
            plate(.76+j*.455,s*(3.10-.078*j),5.10,.45,.21,1.47,0,.048)
        for j in range(3):
            plate(-3.78+j*.64,s*3.24,5.49,.58,.56,.73,1,.09)
        rod((-3.49,2.45*s,5.68),(-3.67,2.45*s,8.96),.029,4)
        plate(-2.17,1.63*s,6.31,.59,.68,.55,0,.05)
        plate(-1.87,1.63*s,6.33,.048,.52,.26,7)
    bind(pivot('TurretTrim',(.83,0,3.87),turn))
    axis=pivot('Axe_Canon_01',(2.91,0,5.03),turn)
    gun=pivot('Canon_01',(2.91,0,5.03),axis)
    part(2,(5.5,0,5.38))
    part(22,(11.52,0,5.03))
    disk(14.36,0,5.03,.242,.62,0,1,24)
    disk(14.677,0,5.03,.167,.026,0,4,24)
    for i in (1,2):
        pivot('Fx_Tourelle1_Tir_0'+str(i),(14.69,0,5.03),gun)
    bind(gun)
    # The separate kit part 81 is the roof gun. Only 99A gets it.
    u,v,t=.23,1.03,6.38
    if key=='Z99A':
        station=pivot('Tourelle_02',(u,v,t),turn)
        disk(u,v,t,.406,.45,2,1,16)
        disk(u,v,t+.27,.131,.62,2,4,12)
        bind(station)
        axis=pivot('Axe_Canon_02',(u,v,t+.79),station)
        cannon=pivot('Canon_02',(u,v,t+.79),axis)
        part(81,(u+1.12,v+.258,t+.79),4)
        pivot('Fx_Tourelle2_Tir_01',(u+2.87,v,t+.79),cannon)
        bind(cannon)
    else:
        # Reuse the complete SCV AGL assembly. Its local mesh coordinates
        # and both axes are unchanged, only the ring moves to the new roof.
        with bpy.data.libraries.load(str(GROUND/'Z100FS/cargo.blend')) as (_,dest):
            dest.meshes=['Tourelle_02_geometry','Canon_02_geometry']
        station=pivot('Tourelle_02',(u,v,t),turn)
        axis=pivot('Axe_Canon_02',(u,v,t+.46),station)
        cannon=pivot('Canon_02',(u,v,t+.46),axis)
        for mesh,parent in zip(dest.meshes,[station,cannon]):
            obj=bpy.data.objects.new(parent.name+'_geometry',mesh)
            va.scene.collection.objects.link(obj)
            obj.parent=parent
        pivot('Fx_Tourelle2_Tir_01',(u+2.36,v,t+.46),cannon)
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH':
            continue
        mesh=obj.data
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=.65)


def build(key):
    if key.startswith('Z99'):
        kit(key)
    else:
        if key=='Q15':
            file=BASE/'ZTQ.blend'
        elif key in ('Z100','Z100FS','ZBD04A'):
            file=GROUND/key/'cargo.blend'
        else:
            file=sc.OUT/(key+'.blend')
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False)
    if key in ('Q15','Z100','Z100FS','ZBD04A','Z99A','Z99B'):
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
