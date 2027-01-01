"""Blender 4.5, after y20_livery.py. Assemble the local print model in flight pose."""
import math
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as scene
from model_sources import CHI

ROOT=Path(__file__).resolve().parents[3]
scene.OUT=ROOT/'development/build/modeling/toolkit-workspace/imports/wz8'
# Positive solid IDs only. The stand, spacers, pegs and cutter meshes are print aids.
BUDGET={1:5400,5:2000,7:1050,9:1800,11:1050,13:850,18:1020,20:1020}
FLOOR=-4.46
SCALE=1.20


def components():
    with ZipFile(CHI / "运20.3mf") as z:
        settings=ET.fromstring(z.read('Metadata/model_settings.config'))
        offset={o.get('object_id'):np.fromstring(o.get('offset'),sep=' ') for o in settings.find('assemble')}
        root=ET.fromstring(z.read('3D/3dmodel.model'))
        for obj in root.findall('.//{*}object'):
            link=obj.find('.//{*}component')
            part=int(link.get('objectid'))
            if part not in BUDGET:
                continue
            path=next(v for k,v in link.attrib.items() if k.endswith('path'))
            raw=z.read(path.lstrip('/')).split(f'<object id="{part}"'.encode())[1].split(b'</object>')[0]
            coords=np.array(re.findall(b' x="([^"]*)" y="([^"]*)" z="([^"]*)"',raw),float)
            faces=np.array(re.findall(b' v1="([0-9]+)" v2="([0-9]+)" v3="([0-9]+)"',raw),int)
            assert len(faces)==raw.count(b'<triangle ')
            # The build items are laid out across four print beds. Use their
            # unscaled assembly offsets, then level the whole fuselage once.
            x,y,h=(coords+offset[obj.get('id')]).T
            c,s=math.cos(math.radians(13)),math.sin(math.radians(13))
            xyz=np.stack((-y*c+(h-3)*s-.70,x+.026,(h-3)*c+y*s+.8),axis=1)*1.45
            if part in (7,11):
                xyz[:,1]-=np.sign(xyz[:,1])*.095
            # Close the slicer's saw cuts without moving the root or pods.
            if part==9:
                xyz[:,0]-=.17
            if part==13:
                xyz[:,0]+=.036*(xyz[:,0]+7)
                # The forward saw cut sits 0.28 above the centre section
                # on both the dorsal and ventral edges. Match it while
                # keeping the tail joint and its tangent fixed.
                t=np.clip((xyz[:,0]+9.56)/5.50,0.,1.)
                xyz[:,2]-=.28*t*t*(3.-2.*t)
            yield part,xyz,faces


def swatch(index,n):
    return tuple(((index+.5)/8+.004*math.cos(i*math.tau/n),
                  .012+.006*math.sin(i*math.tau/n)) for i in range(n))


def projection(part,points):
    x,y,z=points.mean(0)
    # Engine faces and rims use a dedicated group of swatches.
    if part in (18,20) or (part==1 and abs(y)>5.2 and z<1.7):
        lip=9.78 if part in (18,20) else 12.34
        return swatch(7 if x<lip-4.55 else 3,3)
    if part in (7,11) or (part==1 and abs(y)>3.75) or (part==5 and abs(y)>1.1 and z>6):
        uv=[((2048+80*a)/4096,1-(3980-54*abs(b))/4096) for a,b,_ in points]
    else:
        side=int(y>0)
        uv=[((2048+(1-2*side)*80*a)/4096,1-(1280*side+960-80*h)/4096) for a,_,h in points]
    raw=np.array(uv,dtype='f')
    flip=raw.copy()
    flip[:,1]=1-flip[:,1]
    for a,b,c in (raw,raw.astype('f2').astype(float),flip.astype('f2').astype(float)):
        if abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))<2e-9:
            return swatch(3,3)
    return tuple(uv)


def build():
    seen=set()
    for part,xyz,faces in components():
        mesh=bpy.data.meshes.new('shell')
        mesh.from_pydata(xyz.tolist(),[],faces.tolist())
        mesh.update()
        obj=bpy.data.objects.new('component',mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active=obj
        if part in (1,7,11,18,20):
            # Rebuild print sockets and coincident internal walls as one skin.
            obj.select_set(True)
            mesh.remesh_voxel_size=.055 if part in (1,7,11) else .036
            bpy.ops.object.voxel_remesh()
            mesh=obj.data
            mesh.calc_loop_triangles()
        mod=obj.modifiers.new('reduce','DECIMATE')
        mod.ratio=BUDGET[part]/sum(len(p.vertices)-2 for p in mesh.polygons)
        mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        # The slicer leaves zero-length slivers and pinched edges in the
        # sockets. Close each part separately so adjacent skins stay distinct.
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.dissolve_degenerate(bm,dist=.00035,edges=list(bm.edges))
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        for _ in range(4):
            bad={f for e in bm.edges if len(e.link_faces)>2 for f in e.link_faces}
            bad.update(f for f in bm.faces if f.calc_area()<=1e-6)
            if not bad:
                break
            bmesh.ops.delete(bm,geom=list(bad),context='FACES')
            bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
            bmesh.ops.triangulate(bm,faces=list(bm.faces))
        print('repair',part,sum(not e.is_manifold for e in bm.edges),flush=True)
        bm.to_mesh(obj.data)
        bm.free()
        base=len(scene.v)
        data=np.array([tuple(v.co) for v in obj.data.vertices])
        scene.v.extend(data.tolist())
        for poly in obj.data.polygons:
            ids=list(poly.vertices)
            scene.face([i+base for i in ids],projection(part,data[ids]))
        seen.add(part)
        bpy.data.objects.remove(obj,do_unlink=True)
    assert seen==BUDGET.keys()
    # Thin metal intake surrounds with a recessed dark fan and hub.
    for x,y,z in [(12.32,6.36,.78),(9.79,11.45,.55)]:
        for sign in (-1,1):
            def ring(dx,r):
                return [(x+dx,sign*y+r*math.cos(a*math.tau/32),z+r*math.sin(a*math.tau/32)) for a in range(32)]
            scene.shell([ring(-.075,.89),ring(.075,.88),ring(.09,.786),ring(.016,.77)],2)
            scene.shell([ring(.012,.775),ring(.022,.775)],4)
            for j in range(16):
                a=math.tau*j/16
                scene.slab([(x+.024,sign*y+r*math.cos(a+t),z+r*math.sin(a+t))
                            for r,t in ((.13,0),(.75,.14),(.74,.25),(.16,.18))],(.006,0,0),7)
            scene.shell([ring(.023,.186),ring(.19,.072)],6)
    # Triangulate the convex fan caps before assigning small swatches to
    # avoid collapsing neighbouring UVs in the half-precision game buffer.
    for i in range(len(scene.inks)):
        v,face=scene.inks[i],scene.faces[i]
        if isinstance(v,int):
            scene.faces[i]=face[:3]
            scene.inks[i]=swatch(v,3)
            for j in range(2,len(face)-1):
                scene.face((face[0],face[j],face[j+1]),swatch(v,3))


def gear():
    # Independent, fixed showroom assembly. Use a lower radial count for
    # the paired wheels to keep the packed index and vertex buffers small.
    def wheel(x,y,r,w):
        z=FLOOR+r
        def ring(d,s):
            return [(x+r*s*math.cos(a*math.tau/16),y+w*d,z+r*s*math.sin(a*math.tau/16)) for a in range(16)]
        scene.shell([ring(d,s) for d,s in ((-.5,.72),(-.35,1),(.35,1),(.5,.72))],4)
        for k in (-1,1):
            scene.tube((x,y+k*.47*w,z),(x,y+k*.56*w,z),r*.6,6,16)
            scene.tube((x,y+k*.55*w,z),(x,y+k*.6*w,z),r*.32,9,12)
    for s in (-1,1):
        wheel(16,s*.236,.50,.37)
        for x in (-2.41,-.98,.45):
            y=s*2.72
            for off in (-.28,.28):
                wheel(x,y+off,.622,.46)
            scene.link((x,s*2.43,-1.10),(x,y,FLOOR+.622),.12)
            scene.link((x-.57,s*1.7,-1.65),(x,y,FLOOR+1.1),.07)
        scene.tube((-2.63,s*2.66,-3.1),(.63,s*2.66,-3.1),.095,6)
    scene.link((15.81,0,-1.02),(16,0,FLOOR+.50),.126)
    scene.link((14.67,0,-1.28),(15.94,0,-3.46),.081)


def preview():
    bpy.ops.wm.open_mainfile(filepath=str(scene.OUT/'Y20.blend'))
    with bpy.data.libraries.load(str(scene.OUT/'LGY20.blend')) as (src,dst):
        dst.objects=src.objects
    for obj in dst.objects:
        bpy.context.collection.objects.link(obj)
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('Sky')
    sc.world.color=(.68,.75,.89)
    sc.render.engine='CYCLES'
    sc.cycles.samples=4
    sc.cycles.max_bounces=2
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    bpy.ops.object.light_add(type='SUN',location=(10,-18,36))
    sun=bpy.context.object
    sun.data.energy=3
    sun.rotation_euler=(Vector((0,0,0))-sun.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    sc.camera=cam
    cam.data.type='ORTHO'
    for label,angle,w,h,scale in [('side',(0,-85,3),1080,385,51),('front',(64,-42,22),1080,590,49)]:
        cam.location=angle
        cam.rotation_euler=(Vector((0,0,2.8))-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale=scale*SCALE
        sc.render.resolution_x=w
        sc.render.resolution_y=h
        sc.render.filepath=str(scene.OUT/('Y20-'+label+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    scene.floor=FLOOR*SCALE
    scene.export('Y20',build,(7.2,6.36,-4.6,23.85),stations=(),texture=scene.OUT/'Y20_paint.png',
                 smooth_angle=.64,gun_anchors=False,model_scale=SCALE)
    scene.export('LGY20',gear,axle=(16,0,FLOOR+.50),smooth_angle=.64,model_scale=SCALE)
    if '--preview' in sys.argv:
        preview()
