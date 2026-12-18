"""Original static game art and two separately selectable showroom meshes.
Blender 4.5: -b --factory-startup --python-exit-code 1 -P prepare_showroom.py
All dimensions are in the local illustration grid. No physical simulation.
"""
from pathlib import Path
from math import sin, cos, pi, copysign
import sys

import bpy
import bmesh
from mathutils import Vector
from bpy_extras.io_utils import axis_conversion

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_liveries import library, texcoords

OUT = Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports/chi-jets'
(OUT/'bridge').mkdir(parents=True, exist_ok=True)
row, _ = library('J20R')
v, faces, inks = [], [], []
skin, light, dark, seam = -1, -2, -3, -4
floor = -3.15514


def face(ids, ink):
    faces.append(tuple(ids))
    inks.append(ink)


def surface(points, ink):
    face(range(len(v),len(v)+len(points)), ink)
    v.extend(points)


def shell(loops, ink, ends=True):
    n = len(loops[0])
    if ends:
        face(reversed(range(len(v),len(v)+n)),ink)
    for j, loop in enumerate(loops):
        assert len(loop)==n
        k = len(v)
        v.extend(loop)
        if j:
            for i in range(n):
                a,b = k+i,k+(i+1)%n
                face((a-n,b-n,b,a),ink)
    if ends:
        face(range(k,k+n),ink)


def tube(a,b,r,ink,n=12):
    a,b=Vector(a),Vector(b)
    direction=(b-a).normalized()
    p=direction.orthogonal().normalized()*r
    q=direction.cross(p)
    shell([[x+p*cos(i*2*pi/n)+q*sin(i*2*pi/n) for i in range(n)] for x in (a,b)],ink)


def frame(points,r,ink):
    for a,b in zip(points,points[1:]):
        tube(a,b,r,ink,8)


def slab(corners,delta,ink):
    shell([corners,[Vector(p)+Vector(delta) for p in corners]],ink)


def tire(x,y,z,r,w):
    def ring(d,t):
        return [(x+r*t*cos(i*pi/24),y+w*d,z+r*t*sin(i*pi/24)) for i in range(48)]
    shell([ring(d,t) for d,t in [(-.5,.72),(-.49,.84),(-.39,.95),(-.23,1),
          (-.12,1),(-.10,.98),(-.08,1),(.08,1),(.10,.98),(.12,1),(.23,1),
          (.39,.95),(.49,.84),(.5,.72)]],4)
    for s in (-1,1):
        for a,b,t,c in ((.48,.53,.618,6),(.53,.56,.55,9),(.56,.57,.49,5),
                        (.57,.59,.426,6),(.59,.64,.21,9),(.64,.67,.15,5)):
            tube((x,y+s*a*w,z),(x,y+s*b*w,z),t*r,c,36)
        for i in range(10):
            xx,zz=x+.33*r*cos(i*pi/5),z+.33*r*sin(i*pi/5)
            tube((xx,y+s*.59*w,zz),(xx,y+s*.615*w,zz),.061*r,4,8)


def link(a,b,r):
    a,b=Vector(a),Vector(b)
    tube(a,b,r,9)
    tube(a,a.lerp(b,.61),1.27*r,6)
    for t in (.02,.52,.59,.92):
        tube(a.lerp(b,t),a.lerp(b,t+.052),1.47*r,9)


def gear(j10):
    # Independent front fork and left/right assemblies. All tires meet the same plane.
    x,z,r=(5.37,.16,.517) if j10 else (8.17,-.55,.466)
    h=floor+r
    for s in (-1,1):
        tire(x,s*.195,h,r,.27)
        link((x+.15,s*.07,h+.64),(x,s*.053,h),.064)
    link((x+.28,0,z),(x+.15,0,h+.59),.106)
    link((x-1.3,0,z+.07),(x+.21,0,h+1.28),.063)
    frame([(x-.04,0,h+.59),(x-.31,0,h+.93),(x+.03,0,h+1.29)],.058,6)
    for j in (-1,1):
        tube((x+.21,j*.124,h+1.45),(x+.45,j*.124,h+1.45),.113,6)
        tube((x+.45,j*.124,h+1.45),(x+.49,j*.124,h+1.45),.089,9)
    slab([(x+.68,.48,z),(x+.41,.65,z-1.12),(x-1.47,.65,z-.91),(x-1.72,.48,z)],
         (0,.058,0),skin)
    for s in (-1,1):
        x,y,r=(-3.28,2.96,.753) if j10 else (-3.84,3.18,.67)
        y*=s
        h=floor+r
        top=Vector((x+.68,s*(1.11 if j10 else 2.16),.236 if j10 else -.33))
        axle=Vector((x,y-s*.36,h))
        tire(x,y,h,r,.48)
        tube(axle,(x,y,h),.115,6)
        link(top,axle,.138)
        link((x-1.31,top.y,top.z),top.lerp(axle,.65),.077)
        link((x+1.95,top.y,top.z),top.lerp(axle,.49),.062)
        mid=top.lerp(axle,.72)
        frame([top.lerp(axle,.48),mid+Vector((.44,0,0)),axle],.057,6)
        boot=top.y+s*.52
        tip=boot+s*(.67 if j10 else .82)
        slab([(x-.99,boot,top.z+.31),(x+1.41,boot,top.z+.31),
              (x+1.25,tip,top.z-.9),(x+.48,tip,top.z-1.14),(x-.91,tip,top.z-.71)],
              (0,s*.056,0),light)
        for j in (-.53,.73):
            tube((x+j,boot,top.z+.22),(x+j,tip,top.z-.74),.042,6)


def oval(x,y,z,w,h,p=1,n=48):
    def power(a):
        return copysign(abs(a)**p,a)
    return [(x,y+w*power(cos(i*2*pi/n)),z+h*power(sin(i*2*pi/n))) for i in range(n)]


def jet():
    # Softly bevel the faceted chines by lofting across close cross sections.
    profile=[(16.615,.024,.72,.027),(16.37,.244,.76,.217),(15.6,.62,.83,.49),
             (14.61,.94,.87,.747),(13.48,1.20,.87,.99),(12.10,1.37,.86,1.20),
             (10.47,1.49,.79,1.39),(8.8,1.57,.72,1.5),(7.45,1.69,.66,1.56),
             (5.8,1.88,.64,1.61),(4.61,2.12,.64,1.55),(2,2.41,.62,1.53),
             (-1,2.55,.63,1.49),(-6.07,2.54,.61,1.45),(-9.42,2.47,.58,1.28),
             (-12.60,2.21,.55,1.12),(-14.32,1.73,.63,.63),(-15.38,.69,.67,.24)]
    def hull(t):
        x,w,z,h=t
        return [(x,y,z+dz*(1 if dz>0 else 1.06)) for _,y,dz in oval(x,0,0,w,h,.92)]
    shell([hull(t) for t in profile[:5]],dark)
    shell([hull(t) for t in profile[4:]],skin)
    line=hull(profile[4])
    frame(line+line[:1],.017,seam)
    # Canopy, sill, frame and dorsal fairing.
    shell([oval(x,0,z,w,h) for x,w,z,h in [(10.21,.31,1.86,.21),(8.6,.91,2,.75),
           (6.1,1.01,2.09,.73),(4.35,1.21,1.94,.61),(1.26,1.54,1.75,.48),(-3,1.62,1.57,.39)]],skin)
    outline=[(12.03,.06,1.98,.03),(11.69,.39,2.01,.31),(11.18,.71,2.06,.67),
             (10.56,.86,2.13,.92),(9.62,.91,2.18,1.06),(8.7,.86,2.18,1.01),
             (7.98,.76,2.2,.82),(7.4,.61,2.24,.52),(7.01,.27,2.24,.14)]
    def bubble(t,k):
        x,w,z,h=t
        return [(x,k*w*cos(i*pi/32),z+k*h*sin(i*pi/32)) for i in range(33)]
    shell([bubble(t,1) for t in outline],7)
    frame(bubble(outline[3],1.007),.039,5)
    frame(bubble(outline[-2],1.002),.047,dark)
    for s in (-1,1):
        frame([(x,w*s,z) for x,w,z,h in outline],.066,dark)
        frame([(x,w*s*.98,z+.047) for x,w,z,h in outline],.018,6)
        # Main wing and canard sections, separate constant-width edge bands.
        def foil(stations):
            def section(t):
                y,f,b,z,h=t
                return [(b+(f-b)*u,y*s,z+h*q) for u,q in
                        [(1,0),(.969,.42),(.89,.71),(.66,1),(.32,.7),(.04,.22),
                         (0,0),(.04,-.17),(.48,-.58),(.79,-.54),(.98,-.22)]]
            shell([section(t) for t in stations],skin)
            for t,u in zip(stations,stations[1:]):
                a,b=section(t),section(u)
                slab([a[0],a[1],b[1],b[0]],(0,0,.014),light)
                frame([a[4],b[4]],.016,seam)
                frame([a[5],b[5]],.015,light)
        wing=[(1.37,4.2,-13.73,1.05,.68),(3.2,2.31,-13.58,1.09,.47),
              (6.08,-1.95,-12.31,.91,.34),(8.69,-5.74,-11.36,.71,.21),
              (10.68,-8.67,-10.62,.58,.095)]
        foil(wing)
        foil([(1.28,8.15,2.06,1.82,.21),(3.23,6.80,2.41,1.97,.156),(5.78,4.58,2.9,1.98,.058)])
        for idx in [1,2,3]:
            y,f,b,z,h=wing[idx]
            pts=[(b+u*(f-b),s*y,z+q*h) for u,q in [(0,0),(.04,.22),(.32,.7),(.66,1),(.89,.71),(.969,.42)]]
            frame(pts,.012,dark)
        for j in range(2):
            tube((-10.48,s*(10.68-.11*j),.58),(-8.35,s*(10.68-.11*j),.58),.056,dark)
        # Painted wing mark follows the upper camber.
        def wp(y,t):
            a,b=wing[2:4]
            _,f,r,z,h=(i+(j-i)*(y-a[0])/(b[0]-a[0]) for i,j in zip(a,b))
            return (r+(f-r)*t,s*y,z+h*(.70+(t-.32)*.30/.34)+.016)
        def decal(x,y):
            a,b=wing[2:4]
            _,f,r,_,_=(i+(j-i)*(y-a[0])/(b[0]-a[0]) for i,j in zip(a,b))
            return wp(y,(x-r)/(f-r))
        mark=[decal(x,y) for x,y in [(-8.51,6.24),(-7.16,6.24),(-7.16,7.59),(-8.51,7.59)]]
        surface(mark if s>0 else mark[::-1],row['insignia'])
        # Side inlets, boundary lip, shoulder and nacelle.
        def duct(x,w,h,t):
            return [(x+dx*t,s*(1.28+y*w),.6+h*z) for y,z,dx in
                    [(0,.74,0),(.29,1,.2),(.94,.94,.97),(1,.81,1),(.79,-.89,.37),
                     (.71,-1,.33),(.04,-.92,0),(-.03,-.43,0)]]
        mouth=duct(6.52,1.69,1.32,1.0)
        shell([mouth,duct(5.62,1.89,1.36,.72),duct(3.75,2.04,1.42,.31),
               duct(.08,2,1.46,0),duct(-6.5,1.96,1.36,0),duct(-11.32,1.79,1.11,0),
               duct(-14.88,1.6,.59,0)],skin,False)
        surface(duct(-14.88,1.6,.59,0),dark)
        center=Vector((6.82,s*2.14,.6))
        inner=[center.lerp(Vector(p),.91)+Vector((.05,0,0)) for p in mouth]
        shell([mouth,inner],4,False)
        surface(inner if s<0 else inner[::-1],4)
        frame(mouth+mouth[:1],.069,light)
        frame(inner+inner[:1],.04,5)
        def panel(x,t):
            stations=[(6.2,1.89,1.36),(3.85,2.04,1.42),(.08,2,1.46),(-6.5,1.96,1.36)]
            a,b=next((a,b) for a,b in zip(stations,stations[1:]) if a[0]>=x>=b[0])
            _,w,h=[p+(q-p)*(x-a[0])/(b[0]-a[0]) for p,q in zip(a,b)]
            return (x,s*(1.30+w*(1-.21*t)),.6+h*(.81-1.7*t))
        for left,right in [(5.6,3.99),(3.66,.38),(-.07,-2.48),(-2.66,-5.82)]:
            frame([panel(left,.16),panel(left-.25,.65),panel(right,.65),
                   panel(right+.25,.16),panel(left,.16)],.013,seam)
            for n in range(6):
                t=.22+.073*n
                tube(panel(right+.42,t),panel(right+.62,t),.014,6,6)
        frame([panel(x,.80) for x in (5.76,3.85,.08,-6.5)],.021,light)
        # A thin, angular side chine blends into the canopy sill.
        ridge=[(14.6,s*.94,.87),(13.48,s*1.20,.87),(12.1,s*1.37,.86),
               (10.47,s*1.49,.79),(8.8,s*1.57,.72),(7.46,s*1.69,.66)]
        frame(ridge,.024,light)
        for a,b in zip(ridge,ridge[1:]):
            slab([a,b,(b[0],b[1]+s*.085,b[2]),(a[0],a[1]+s*.069,a[2])],(0,0,-.026),dark)
        shell([oval(x,s*y,.61,w,h) for x,y,w,h in [(-3,1.57,1.26,1.27),
               (-6.6,1.47,1.48,1.42),(-11.2,1.36,1.34,1.31),(-14.85,1.26,1.17,1.12)]],skin)
        # Faceted metallic exhaust with a recessed centre.
        def rim(x,r,a):
            return (x,s*1.26+r*cos(a),.61+r*sin(a))
        for j in range(24):
            a=j*pi/12
            b=a+pi/12
            pts=[rim(-14.39,1.16,a),rim(-14.39,1.16,b),rim(-15.21,1.09,b),
                 rim(-16.45,.947,b),rim(-16.6,.942,(a+b)*.5),rim(-16.45,.947,a),rim(-15.21,1.09,a)]
            slab(pts,(0,-.058*cos(a),-.058*sin(a)),5 if j%2 else 6)
            tube(pts[0],pts[-1],.015,4,6)
            tube(rim(-15.33,1.076,a),pts[-2],.019,6,6)
        tube((-14.39,s*1.26,.61),(-14.97,s*1.26,.61),1.08,4,48)
        for j in range(30):
            a=j*pi/15
            tube(rim(-14.98,.79,a),rim(-14.98,.33,a+.22),.043,5,6)
        # Canted vertical tails, roots, panel edges and low dorsal marks.
        def tail(x,z,t=0):
            return (x,s*(2.69+.49*(z-1.29)+t),z)
        profile_tail=[(-7.66,1.1),(-12.42,6.25),(-14.49,6.25),(-13.77,1.01)]
        slab([tail(x,z) for x,z in profile_tail],(0,s*.15,0),dark)
        slab([tail(x,z,.151) for x,z in [(-8.53,1.51),(-12.57,5.91),(-14.25,5.91),(-13.55,1.51)]],
             (0,s*.018,0),skin)
        frame([tail(-12.66,1.27,.18),tail(-13.96,5.96,.18)],.016,seam)
        frame([tail(-12.33,6.14,.17),tail(-14.44,6.14,.17)],.037,light)
        for j,ch in enumerate(row['number']):
            x=-12.08-s*(j-1.5)*.27
            surface([tail(x-s*xx,z,.193) for xx,z in [(-.131,3.78),(.131,3.78),(.131,4.17),(-.131,4.17)]],ch)
        slab([(-8.66,s*2.59,-.18),(-11.75,s*3.16,-1.93),(-14.71,s*3.16,-1.96),
              (-13.11,s*2.59,-.24)],(0,s*.086,0),dark)
        for j in range(11):
            x=-6.1-j*.169
            tube((x,s*1.48,2.042-j*.004),(x-.062,s*1.93,1.973-j*.004),.026,6,8)
        for j in range(4):
            x=.6-j*1.36
            slab([(x,s*.85,-.97),(x+.25,s*.55,-.97),(x-.81,s*.55,-.97),(x-1.07,s*.85,-.97)],(0,0,.16),dark)
    shell([oval(x,0,z,w,h,1,8) for x,z,w,h in [(12.12,-.14,.09,.13),(11.46,-.44,.37,.41),
           (10.9,-.42,.36,.38),(10.63,-.31,.23,.21)]],7)



def export(key, builder=None, aircraft=None, axle=None, *, props=(), stations=None, texture=None, displays=(),
           smooth_angle=None, gun_anchors=True, model_scale=1.):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    def anchor(name,parent=None,pos=(0,0,0)):
        obj=bpy.data.objects.new(name,None)
        scene.collection.objects.link(obj)
        obj.parent=parent
        obj.location=pos
        return obj
    base=anchor('Chassis')
    is_body=key=='J20R' or aircraft is not None
    if is_body:
        (builder or jet)()
        tail,offset,tip,half=aircraft or (-16.42,1.26,-9.7,10.57)
        # Reuse only the names expected by the existing game effects.
        if gun_anchors:
            mount=anchor('Canon_01',anchor('Axe_Canon_01',anchor('Tourelle_01',base)))
            anchor('Fx_Tourelle1_Tir_01',mount,(5.5,0,1))
            anchor('Fx_Tourelle2_Tir_01',base)
        else:
            mount=anchor('Airframe',base)
        anchor('Cockpit',base,(9.5,0,2.7))
        for name,pos in displays:
            anchor(name,base,pos)
        anchor('Fx_Reacteur',base,(tail,-offset,.61))
        anchor('Fx_Reacteur_02',base,(tail,offset,.61))
        anchor('Fx_Leurre',base,(-11,0,.5))
        for s,side in ((1,'G'),(-1,'D')):
            anchor('Fx_Vortex_'+side,base,(tip,s*half,.6))
            anchor('Fx_Stress_0'+str(1 if s==1 else 2),base,(0,s*2.4,1.8))
        if stations is None:
            stations=() if key in ('WZ7','WZ8','GJ11') else ((1,2),(2,6 if aircraft else 4))
        for n,count in stations:
            for i in range(count):
                anchor(f'AA_{n}_{i+1}',base,(3-3*n,(-1)**i*(2+1.6*(i//2)),0))
    else:
        if builder:
            builder()
        else:
            gear(key=='GEAR10')
        # The importer needs two weighted nodes to emit a rigid skeleton.
        # Keep a separate front axle, rigid relative to the rest of the gear.
        mount=anchor('FrontAxle',base,axle or ((5.37,0,floor+.517) if key=='GEAR10' else (8.17,0,floor+.466)))
    atlas=texture or aircraft_texture(OUT,key)
    obj,mat,image = painted_mesh(base,atlas,smooth_angle)
    mesh=obj.data
    if is_body:
        bpy.ops.mesh.primitive_cube_add(size=.01)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.084,depth=.50,rotation=(pi/2,0,0))
        bpy.ops.object.transform_apply(location=False,rotation=True,scale=False)
    part=bpy.context.object
    part.name=mount.name+'_geometry'
    part.parent=mount
    part.data.materials.append(mat)
    # Orient a local vertical axis along the prop shaft. Only blades rotate.
    for i,(pos,radius,count,direction) in enumerate(props,1):
        hub=anchor(f'Shaft{i}',base,pos)
        hub.rotation_euler[1]=direction*pi/2
        pivot=anchor(f'Prop{i}',hub)
        v.clear()
        faces.clear()
        inks.clear()
        for j in range(count):
            a=j*2*pi/count
            for root,end,col in [(.115,.92,4),(.92,.968,9),(.968,1,11)]:
                rings=[]
                for u in (root,(root+end)*.5,end):
                    cx=u*radius
                    cy=radius*(.09*u*u-.022)
                    w=radius*(.046+.042*sin(pi*u)-.017*u)
                    rings.append([((cx*cos(a)-(cy+v0*w)*sin(a)),cx*sin(a)+(cy+v0*w)*cos(a),
                                   (v0*(.68-.59*u)+t)*w)
                                  for v0,t in [(-1,0),(-.6,.17),(.16,.16),(1,.025),(.76,-.078),(-.72,-.081)]])
                shell(rings,col)
        blade=bpy.data.meshes.new(pivot.name+'_geometry')
        blade.from_pydata(v,[],faces)
        blade.update()
        layer=blade.uv_layers.new()
        for f,c in zip(blade.polygons,inks,strict=True):
            for idx in f.loop_indices:
                layer.data[idx].uv=((c%4+.5)/4,.5-(c//4+.5)*192/2048)
        bm=bmesh.new()
        bm.from_mesh(blade)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bm.to_mesh(blade)
        bm.free()
        blade.materials.append(mat)
        spinner=bpy.data.objects.new(blade.name,blade)
        scene.collection.objects.link(spinner)
        spinner.parent=pivot
    if model_scale!=1.:
        # Bake scale after UV projection. Rigid child offsets and mesh
        # coordinates must use the same units, including the second node.
        from mathutils import Matrix
        for node in scene.objects:
            node.location*=model_scale
            if node.type=='MESH':
                node.data.transform(Matrix.Scale(model_scale,4))
                node.data.update()
    publish(key,mesh,obj,image,atlas)


def aircraft_texture(out,key):
    """Private finish for procedural fixed wings. Only glyph and insignia stencils are reused."""
    import hashlib
    import numpy as np
    from shared_liveries import ROOT, PALETTE
    seed=hashlib.sha256(key.encode()).digest()
    gear=key.startswith(('LG','GEAR'))
    tint=np.array(list(seed[:3]),dtype=float)/255
    base=(.18 if gear else .33)+.17*tint
    pixels=np.ones((512,512,4),dtype=np.float32)
    pixels[:,:,:3]=base
    for j,scale in enumerate((1.,1.42,.76,.45)):
        pixels[256:,128*j:128*(j+1),:3]=base*scale
    for i,hexcolor in enumerate(PALETTE):
        color=np.array(list(bytes.fromhex(hexcolor)))/255
        if i in (4,5,6,12,13,14,15):
            color=color*.74+base*.26
        y=256-(i//4+1)*48
        pixels[y:y+48,i%4*128:i%4*128+128,:3]=color
    if not gear:
        for path,x in [(ROOT/'alphabet.png',0),(ROOT/'CHI/insignia.png',436)]:
            mask=bpy.data.images.load(str(path))
            w,h=mask.size
            raw=np.array(mask.pixels[:]).reshape(h,w,4)[2::4,2::4]
            dest=pixels[:64,x:x+w//4,:3]
            if x:
                dest[:]=dest*(1-raw[:,:,3:])+raw[:,:,:3]*raw[:,:,3:]
            else:
                dest[:]=dest*(1-raw[:,:,:1])+.9*raw[:,:,:1]
            bpy.data.images.remove(mask)
    image=bpy.data.images.new(key,512,512,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    path=out/(key+'_paint.png')
    image.filepath_raw=str(path)
    image.file_format='PNG'
    image.save()
    bpy.data.images.remove(image)
    return path


def painted_mesh(base,atlas,smooth_angle=None):
    scene=bpy.context.scene
    mesh=bpy.data.meshes.new(base.name+'_geometry')
    mesh.from_pydata(v,[],faces)
    mesh.update()
    uv=mesh.uv_layers.new()
    image=bpy.data.images.load(str(atlas))
    import numpy as np
    w,h=image.size
    pixels=np.array(image.pixels[:]).reshape(h,w,4)
    uvpaint={}
    for ink,tone in zip([-1,-2,-3,-4],['607e87','8ea6a7','446572','35474e']):
        target=np.array(list(bytes.fromhex(tone)))/255.
        if atlas.stem.endswith('_paint'):
            uvpaint[ink]=((abs(ink)-.5)/4,.75)
            continue
        block=pixels[h//2+8::16,8::16,:3]
        i,j=np.unravel_index(np.argmin(np.linalg.norm(block-target,axis=2)),block.shape[:2])
        uvpaint[ink]=((j*16+8)/w,(i*16+h//2+8)/h)
    for poly,c in zip(mesh.polygons,inks,strict=True):
        for j,idx in enumerate(poly.loop_indices):
            if isinstance(c,tuple):
                uv.data[idx].uv=c[j]
            elif isinstance(c,str):
                uv.data[idx].uv=texcoords(c,'CHI')[j]
            elif c<0:
                u,t=uvpaint[c]
                a=2*pi*j/len(poly.vertices)
                uv.data[idx].uv=u+.001*cos(a),t+.001*sin(a)
            else:
                uv.data[idx].uv=((c%4+.5)/4,.5-(c//4+.5)*192/2048)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=[f for f in bm.faces if any(len(e.link_faces)>1 for e in f.edges)])
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    if smooth_angle is not None:
        # from_pydata defaults to flat faces, splitting every corner in the
        # packed vertex stream. Keep the source shell's sharp creases only.
        for face in bm.faces:
            face.smooth=True
        bm.normal_update()
        for edge in bm.edges:
            edge.smooth=edge.is_manifold and edge.calc_face_angle()<smooth_angle
    bm.to_mesh(mesh)
    bm.free()
    mat=bpy.data.materials.new('CHI_'+atlas.stem)
    mat.use_nodes=True
    node=mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image=image
    mat.node_tree.links.new(node.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(obj)
    obj.parent=base
    return obj,mat,image


def gear_contacts(mesh):
    """The airplane movement module queries these two ground contacts in the gear mesh."""
    ground = [v.co for v in mesh.vertices if abs(v.co.z-floor)<.002]
    for name,sign in [('Train_Avant',1),('Train_Arriere',-1)]:
        points = [p.x for p in ground if sign*p.x>0]
        assert points
        if name in bpy.data.objects:
            mark=bpy.data.objects[name]
        else:
            mark=bpy.data.objects.new(name,None)
            bpy.context.scene.collection.objects.link(mark)
        mark.parent=bpy.data.objects['Chassis']
        mark.location=((min(points)+max(points))*.5,0,floor)


def publish(key,mesh,obj,image,atlas):
    if key.startswith(('LG','GEAR')):
        gear_contacts(mesh)
    bpy.context.view_layer.update()
    print('OUTPUT',key,len(mesh.polygons),obj.dimensions[:],flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')))
    image.filepath=bpy.path.relpath(str(atlas))
    bpy.ops.wm.save_mainfile()
    axis=axis_conversion(to_forward='-Z',to_up='Y').to_4x4()
    worlds={o:o.matrix_world.copy() @ axis.inverted() for o in bpy.data.objects}
    for o in sorted(worlds,key=depth):
        if o.type=='MESH':
            o.data.transform(axis)
        o.matrix_world=worlds[o]
    bpy.context.view_layer.update()
    for bridge in (False,True):
        path=(OUT/'bridge' if bridge else OUT)/(key+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(path),object_types={'MESH','EMPTY'},
            axis_forward='-Z',axis_up='Y',apply_unit_scale=True,add_leaf_bones=False,
            bake_anim=False,path_mode='COPY' if bridge else 'RELATIVE',embed_textures=bridge)
    v.clear()
    faces.clear()
    inks.clear()


def depth(obj):
    return 0 if obj.parent is None else 1+depth(obj.parent)


def preview(key,leg,scale=.405,*,backface_culling=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    for name in ((key,leg) if leg else (key,)):
        bpy.ops.import_scene.fbx(filepath=str(OUT/(name+'.fbx')))
    cam=bpy.data.cameras.new('Preview')
    obj=bpy.data.objects.new('Preview',cam)
    scene.collection.objects.link(obj)
    scene.camera=obj
    cam.type='ORTHO'
    cam.ortho_scale=scale
    scene.render.engine='BLENDER_WORKBENCH'
    scene.display.shading.color_type='TEXTURE'
    scene.display.shading.show_backface_culling=backface_culling
    scene.display.shading.studio_light='paint.sl'
    scene.display.shading.show_cavity=True
    scene.display.shading.cavity_type='BOTH'
    scene.render.resolution_x,scene.render.resolution_y=1280,832
    scene.render.resolution_percentage=100
    scene.render.film_transparent=True
    for angle,pos in [('front',(23,-30,19)),('side',(0,-35,0)),('back',(-24,30,17))]:
        obj.location=pos
        obj.rotation_euler=(Vector((0,0,.009))-obj.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(OUT/(key+'-'+angle+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__' and '--contacts' in sys.argv:
    for path in sorted(OUT.glob('*.blend')):
        if not path.stem.startswith(('LG','GEAR')):
            continue
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
        obj=bpy.data.objects['Chassis_geometry']
        image, = [img for img in bpy.data.images if img.source=='FILE']
        atlas=OUT/(path.stem+'_paint.png')
        assert Path(bpy.path.abspath(image.filepath)).samefile(atlas)
        publish(path.stem,obj.data,obj,image,atlas)
elif __name__ == '__main__':
    for model in ('GEAR10','GEAR20','J20R'):
        export(model)
    preview('J20R','GEAR20')
    preview('J10','GEAR10')
