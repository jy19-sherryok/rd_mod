"""Blender cargo fleet. Run in background with -- <vehicle key> --bridge."""
from pathlib import Path
from math import pi, cos, sin
import bpy
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_liveries import library, texcoords
import bmesh
from mathutils import Vector
from bpy_extras.io_utils import axis_conversion

key = sys.argv[sys.argv.index('--')+1]
OUT = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace/imports/chi-ground'/key
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
livery, texture_path = library(key)
image = bpy.data.images.load(str(texture_path))
paint = bpy.data.materials.new('RD_'+livery['country']+'_'+livery['scheme'])
paint.use_nodes = True
tex = paint.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = image
paint.node_tree.links.new(tex.outputs['Color'], paint.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])


def pivot(name, pos, parent=None):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = Vector(pos) - (parent.matrix_world.translation if parent else Vector())
    bpy.context.view_layer.update()
    return obj


verts, faces, inks = [], [], []


def loft(rings, ink, top=None):
    start = len(verts)
    n = len(rings[0])
    for ring in rings:
        verts.extend(ring)
    faces.append(tuple(range(start, start+n))[::-1])
    inks.append(ink)
    for j in range(len(rings)-1):
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a,b,b+n,a+n))
            inks.append(ink)
        start += n
    faces.append(tuple(range(start, start+n)))
    inks.append(ink if top is None else top)


def plate(x,y,z,l,w,h,c,b=.0,taper=0,top=None):
    def ring(a,d,k):
        return [(x+i,y+j,k) for i,j in
                ([(a,-d),(a,d),(-a,d),(-a,-d)] if not b else
                 [(a,-d+b),(a,d-b),(a-b,d),(-a+b,d),(-a,d-b),
                  (-a,-d+b),(-a+b,-d),(a-b,-d)])]
    loft([ring(l/2,w/2,z-h/2),ring(l/2-taper,w/2-taper,z+h/2)],c,top)


def disk(x,y,z,r,length,axis,c,n=12):
    def ring(a):
        points = []
        for i in range(n):
            p = [a,r*cos(2*pi*i/n),r*sin(2*pi*i/n)]
            points.append(Vector((x,y,z))+Vector(p[-axis:]+p[:-axis]))
        return points
    loft([ring(-length/2),ring(length/2)],c)


def marking(s,x,y,z,width,height,key):
    start = len(verts)
    verts.extend((x-s*i*width/2,s*y,z+j*height/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)])
    faces.append(tuple(range(start,start+4)))
    inks.append(key)


def bind(parent):
    name = parent.name+'_geometry'
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([Vector(v)-parent.matrix_world.translation for v in verts], [], faces)
    mesh.update()
    uv = mesh.uv_layers.new()
    for f, c in zip(mesh.polygons, inks):
        for i, idx in enumerate(f.loop_indices):
            angle = 2*pi*i/len(f.vertices)
            if isinstance(c,str):
                uv.data[idx].uv = texcoords(c,livery['country'])[i]
            elif c in (0,14,15) and f.area > .17:
                x,y,z = verts[mesh.loops[idx].vertex_index]
                a = max(range(3),key=lambda axis: abs(f.normal[axis]))
                u,v = ((y,z-4.5),(x,z-4.5),(x,y))[a]
                uv.data[idx].uv = (.5+u/30,.75+v/32)
            else:
                uv.data[idx].uv = ((c%4+.5+.31*cos(angle))/4,0.5-(c//4+.5+.31*sin(angle))*192/2048)
    mesh.materials.append(paint)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = parent
    verts.clear()
    faces.clear()
    inks.clear()


def sidewall(y, width, outline, c):
    loft([[(x, y+d, z) for x,z in outline] for d in (-width/2,width/2)], c)


def rod(start, end, r, c, n=8):
    a, b = Vector(start), Vector(end)
    unit = (b-a).normalized()
    u = unit.orthogonal().normalized()*r
    v = unit.cross(u)
    loft([[p+u*cos(i*2*pi/n)+v*sin(i*2*pi/n) for i in range(n)] for p in (a,b)],c)


def rail(pts, r=.038, c=1):
    for a,b in zip(pts,pts[1:]):
        rod(a,b,r,c)


def cover(x,y,z,l,w):
    plate(x,y,z,l,w,.044,3,.078)
    plate(x,y,z+.036,l-.058,w-.058,.051,0,.077)
    for s in [-1,1]:
        disk(x+s*l*.31,y+w*.46,z+.104,.051,.24,0,6,10)
    rail([(x-.17,y-.21*w,z+.045),(x-.17,y-.21*w,z+.15),
          (x+.17,y-.21*w,z+.15),(x+.17,y-.21*w,z+.045)])


# All coordinates are model-space art units. +X is the front, +Y is left.
# bumper, tailgate, half-width, wheel radius, axle centres, cab back, roof, cargo
front, tail, w, R, wheels, rear, roof, cargo = {
    'MSLOG': (7.2,-7.5,2.65,1.18,(4.82,-2.54,-5.40),-.98,5.67,'rails'),
    'EQ2102': (9.4,-9.4,2.94,1.31,(6.76,-3.10,-6.44),2.69,7.03,'slats'),
    'MV3': (10.48,-10.62,3.07,1.46,(7.62,-3.57,-7.19),3.68,7.36,'covered'),
    'SX2190': (9.93,-10.05,3.06,1.48,(6.24,-3.48,-7.04),4.37,7.83,'canvas'),
    'SX2300': (12.52,-12.46,3.16,1.51,(9.16,5.52,-5.66,-9.52),6.85,8.04,'tanker')
}[key]
light = key=='MSLOG'
shaanxi = key.startswith('SX')
base = pivot('Chassis',(0,0,0))
bed = 2*R+.51
nose = front-(3.91 if light else 2.91 if key=='MV3' else .52)
floor = 2*R+.32
sill = roof-(1.32 if light else 1.97)
slope = .59 if light else .37 if shaanxi else .22
wc = w-.17


def tire(x,y,z,side,rad):
    def section(d,r):
        return [(x+r*rad*cos(i*pi/24),y+d*rad*side,z+r*rad*sin(i*pi/24)) for i in range(48)]
    loft([section(d,r) for d,r in [(-.33,.77),(-.30,.89),(-.22,.956),(.22,.956),(.30,.89),(.33,.77)]],4)
    # staggered zigzag tread blocks, separate shoulders and sidewall bead
    for i in range(34):
        for k in [-1,1]:
            a=(i+.17*k)*pi/17
            def block(r):
                return [(x+r*rad*cos(a+b),y+rad*k*v,z+r*rad*sin(a+b))
                        for b,v in [(-.075,.008),(.042,.008),(.135,.245),(.018,.245)]]
            loft([block(.909),block(1)],5 if i%6==2 else 4)
    for d,r,c in ((.324,.794,4),(.341,.718,5),(.354,.693,4),(.37,.57,6),(.39,.546,3),
                  (.407,.485,1),(.415,.429,14),(.43,.25,3),(.465,.203,6),(.50,.16,1)):
        disk(x,y+d*rad*side,z,r*rad,.048*rad,1,c,36)
    for j in range(10):
        a=pi*j/5
        disk(x+rad*.389*cos(a),y+.443*rad*side,z+rad*.389*sin(a),.054*rad,.014*rad,1,4,8)
        disk(x+rad*.288*cos(a+.314),y+.453*rad*side,z+rad*.288*sin(a+.314),.038*rad,.054*rad,1,6,6)


def chassis():
    length=front-tail
    for s in (-1,1):
        y=s*1.18
        plate((tail+front)/2,y,1.59,length-.5,.17,.68,3)
        plate((tail+front)/2,y,1.96,length-.5,.32,.11,5)
        for x in wheels:
            for j in range(3):
                plate(x,y,1.83+j*.092,2+.29*j,.22,.092,5)
            for a in (-.88,.88):
                rod((x+a,y,1.88),(x+a*.78,y,2.61),.086,6)
            plate(x-R-.29,s*(w-.58),1.55,.10,1.18,1.85,4)
            for j in range(4):
                disk(x-R-.35,s*(w-.99+.27*j),2.24,.055,.045,0,6,8)
        # side tanks, straps and storage bins
        x=(wheels[-3]+wheels[-2])/2
        l=wheels[-3]-wheels[-2]-2*R-1.1
        if s==-1:
            plate(x,s*(w-.87),1.91,l*.78,1.32,1.36,5,.24)
            for a in (-.28,.28):
                plate(x+l*a,s*(w-.87),1.91,.14,1.39,1.45,6,.045)
            disk(x-.26*l,s*(w-.65),2.64,.23,.14,2,3)
        else:
            plate(x,s*(w-.91),1.98,l*.82,1.39,1.42,14,.088)
            for i in [-1,1]:
                plate(x+i*l*.195,s*(w-.19),2,l*.365,.09,1.16,1,.04)
                plate(x+i*l*.195,s*(w-.135),2,l*.365-.1,.055,1.02,0)
                plate(x+i*l*.195,s*(w-.096),2.31,.43,.064,.079,6)
        for x in wheels:
            y=s*(w-.55)
            sidewall(y,1.24,[(x-R-.4,1.97),(x-R,2*R+.31),(x+R,2*R+.31),(x+R+.4,1.97),
                               (x+R+.28,1.95),(x+R-.08,2*R+.18),(x-R+.08,2*R+.18),(x-R-.28,1.95)],1)
    for x in wheels:
        disk(x,0,R,.183,2*w-1.12,1,3)
        disk(x,0,R,.45,.92,1,5)
        disk(x,.44,R,.38,.14,1,3)
    for x in (tail+.45,front-.92,*wheels):
        plate(x,0,2.24,.23,3.12,.36,1)
    rod((wheels[0],0,R),(wheels[-1],0,R),.132,5)
    plate((tail+front)/2,0,2.48,length-.75,2.95,.43,3,.22)
    plate(tail,0,1.51,.25,w*1.75,.42,1,.08)
    for s in (-1,1):
        plate(tail-.05,s*(w-.78),2.49,.24,1.33,.52,3)
        for i,v in enumerate((11,10,10,9)):
            plate(tail-.19,s*(w-1.22+i*.29),2.49,.09,.26,.34,v)
        rod((tail+.1,s*1.47,1.4),(tail+.54,s*1.47,2.71),.08,5)


def lettering(s,x,y,z,step):
    for j,ch in enumerate(livery['number']):
        marking(s,x-s*(j-1)*step,y,z,step*.97,step*1.31,ch)


def cab():
    wide=nose-rear
    x=(nose+rear)/2
    plate(x,0,(floor+sill)/2,wide,2*wc,sill-floor,0,.21)
    plate(x-.5*slope,0,roof-.02,wide-slope+.21,2*wc+.14,.23,14,.22,.05)
    plate(x-.5*slope,0,roof+.153,wide-slope-.17,2*wc-.3,.17,0,.20,.10)
    for j in range(-4,5):
        plate(x-slope*.52,j*wc*.184,roof+.256,(wide-slope)*.73,.11,.066,15,.04)
    plate(rear+.08,0,(sill+roof)/2,.26,2*wc-.28,roof-sill,1)
    # sloped laminated glass with thick black gasket, two wipers, hinged visor
    top=roof-.14
    sidewall(0,2*wc-.12,[(nose-.07,sill-.1),(nose-slope-.06,roof),
                           (nose-slope-.23,roof),(nose-.31,sill-.1)],3)
    def pane(y,width,offset,d,c):
        sidewall(y,width,[(nose+offset,sill+d),(nose-slope+offset,top-d),
                          (nose-slope+offset-.07,top-d),(nose+offset-.07,sill+d)],c)
    for s in (-1,1):
        pane(s*wc*.467,wc*.934,.01,0,4)
        pane(s*wc*.467,wc*.913,.029,.056,7)
        pane(s*wc*.467,wc*.904,.043,.115,7)
        for j in range(2):
            plate(x-.5*slope,s*wc*.82,roof+.28+j*.058,.27,.20,.075,1 if not j else 11,.036)
        y=s*(wc-.05)
        for a in (0,.074):
            rod((nose+.03-a,y,sill-.12),(nose-slope+.03-a,y,roof),.105,14)
        # cab doors, seals, recessed handles, window surrounds, tread plates
        count=1 if shaanxi else 2
        step=(wide-.41-slope)/count
        for j in range(count):
            cx=nose-.22-slope-step*(j+.5)
            plate(cx,y,(floor+roof)/2,step-.02,.13,roof-floor-.24,3)
            plate(cx,y+s*.042,(floor+roof)/2,step-.103,.104,roof-floor-.32,0)
            plate(cx,y+s*.109,(sill+top)/2,step-.26,.077,top-sill-.16,4)
            plate(cx,y+s*.152,(sill+top)/2,step-.40,.042,top-sill-.30,7)
            plate(cx-step*.31,y+s*.144,sill-.25,.31,.11,.125,3)
            for dz in (.27,.82):
                disk(cx+step*.457,y+s*.125,floor+dz,.049,.225,2,6,8)
            if not j:
                marking(s,cx+.12,wc+.122,(floor+sill)*.5,.72,.69,livery['insignia'])
            if j or shaanxi:
                lettering(s,cx if j else cx-.94,wc+.14,floor+.41,.26)
            if abs(cx-wheels[0])>R+step*.26:
                for z in [floor-.14,floor-.54]:
                    plate(cx,y-s*.13,z,step*.95,.69,.089,5)
                    for t in range(9):plate(cx+(t-4)*step*.09,y,z+.05,.045,.38,.035,6)
        # folded mirror struts and twin mirrors
        outer=s*(wc+.62)
        rail([(nose-.6,y,sill+.06),(nose-.33,outer,sill+.12),(nose-.35,outer,top-.27),
              (nose-.76,y,top-.12)],.043,4)
        for z,h in [(sill+.92,.79),(sill+.30,.35)]:
            plate(nose-.35,outer,z,.20,.52,h,4,.089)
            plate(nose-.458,outer,z,.04,.425,h-.085,6)
        for t in [0,1]:
            a=s*(.09+t*1.16)
            rod((nose+.14,a,sill-.07),(nose-.02,a+s*.72,sill+.31),.034,4)
            rod((nose-.025,a+s*.32,sill+.28),(nose-.025,a+s*1.19,sill+.34),.042,5)
    if shaanxi:
        plate(nose-slope+.14,0,roof+.02,.51,2*wc-.045,.16,1,.072)
    if key=='EQ2102':
        plate(x+.68,0,roof+.38,1.15,4.89,.43,0,.18,.14)

def fascia():
    f=front-.4
    hi=sill-.23
    if light or key=='MV3':
        hi=sill-.44
        plate((nose+f)/2,0,(floor+hi)/2,f-nose,w*1.48,hi-floor,0,.24,.14)
        plate((nose+f)/2,0,hi-.013,f-nose+.04,w*1.41,.12,14,.1)
        for s in [-1,1]:
            plate((f+nose)/2,s*(w-.48),floor+.031,f-nose,1.16,.21,0,.073)
            for j in range(7):
                plate(nose+.35+j*.14,s*(w*.713),hi-.45,.062,.075,.5,3)
    else:
        plate(f-.015,0,(floor+sill)/2,.29,2*wc-.17,sill-floor,0,.089)
    low=2.31
    width=w*(1.39 if shaanxi else 1.17)
    plate(f-.12,0,(low+hi)/2,.79,width+.15,hi-low+.06,1,.055)
    plate(f+.303,0,(low+hi)/2,.096,width,hi-low,4)
    rows=dict(MSLOG=10,EQ2102=6,MV3=8,SX2190=4,SX2300=4)[key]
    for j in range(rows):
        plate(f+.369,0,low+(hi-low)*(j+.49)/rows,.078,width-.13,(hi-low)*.37/rows,6 if light else 1)
    for i in [-1,0,1]:
        plate(f+.389,i*width*.31,(hi+low)/2,.09,.05,hi-low,5)
    disk(f+.453,0,hi-.29,.221,.07,0,6,24)
    disk(f+.507,0,hi-.29,.162,.047,0,1,24)
    plate(f+.077,0,1.93,.59,2*w,.61,14,.11)
    plate(f+.393,0,1.91,.069,2.04,.39,4)
    plate(f+.458,0,1.91,.055,.81,.23,6)
    for s in [-1,1]:
        y=s*(w-.65)
        z=2.36 if shaanxi else (hi+low)*.5
        plate(f-.066,y,z,.73,1.22,.72,3,.077)
        for yy,col in [(-.235,9),(.157,9),(.459,11)]:
            plate(f+.325,y+s*yy,z,.12,.33 if col==9 else .19,.414,col,.03)
        if key=='EQ2102':
            plate(f+.212,y,hi-.22,.26,1.01,.35,1)
            plate(f+.368,y,hi-.22,.10,.67,.26,11)
        plate(f+.421,y,1.92,.088,.57,.28,9)
        for j in range(6):
            plate(f+.431,y+s*(j-2.5)*.188,z,.038,.027,.56,3)
        disk(f+.431,s*1.08,1.92,.126,.157,0,5)
    # wrap-around brush guard
    if key!='MV3':
        x=f+.60
        for s in [-1,1]:
            rod((x,s*1.34,1.63),(x,s*1.34,hi-.22),.094,3)
            rail([(x,0,2.13),(x,s*(w-.34),2.13),(x,s*(w-.144),2.36),
                  (x,s*(w-.144),2.97),(x,s*(w-.31),3.18),(x,0,3.18)],.071,1)
        rail([(x,-1.81,3.11),(x,-1.81,hi-.4),(x,-1.62,hi-.22),
              (x,1.62,hi-.22),(x,1.81,hi-.4),(x,1.81,3.11)],.061,1)


def flatbed(end):
    b=tail+.07
    l=end-b
    mid=(end+b)/2
    h=1.55 if light else 2.11
    plate(mid,0,bed-.14,l,2*w,.32,1,.09)
    for i in range(18):
        plate(mid,(i-8.5)*w/9,bed+.055,l-.15,w/9-.014,.115,15 if i%4 else 14)
    for s in [-1,1]:
        y=s*(w-.14)
        for j in range(6):
            plate(mid,y,bed+.21+j*(h-.22)/6,l,.14,(h-.22)/6-.029,14 if j%2 else 0)
        for j in range(5):
            x=b+.09+(l-.18)*j/4
            plate(x,y+s*.09,bed+h*.5,.16,.12,h+.17,1)
            plate(x,y+s*.17,bed+h*.48,.13,.055,h-.062,15)
            for z in [.16,h-.18]:
                disk(x,y+s*.216,bed+z,.038,.04,1,6,8)
            if j<4:
                for dx in (.27,l*.25-.33):
                    disk(x+dx,y+s*.125,bed+.057,.071,.361,0,5)
                    plate(x+dx,y+s*.151,bed+.23,.12,.097,.35,1)
        for i in range(10):
            x=b+.22+i*(l-.44)/9
            rail([(x-.091,y,bed-.238),(x,y,bed-.41),(x+.091,y,bed-.238)],.024,6)
        if cargo in ('rails','slats'):
            for z in (.18,.56,.93):
                plate(mid,y,bed+h+z,l,.096,.142,1)
            for j in range(5):
                plate(b+.06+j*(l-.12)/4,y,bed+h+.47,.118,.152,1.05,14)
        else:
            for j in range(11):
                x=b+.16+j*(l-.32)/10
                rail([(x,y+s*.02,bed-.19),(x+.36,y+s*.21,bed+h-.26),(x+.8,y+s*.01,bed-.19)],.024,5)
        if cargo in ('slats','rails'):
            lettering(s,mid+l*.105,w+.014,bed+h*.642,.32)
    for x in (b,end):
        for i in range(6):
            plate(x,0,bed+.2+i*(h-.21)/6,.15,w*2-.36,(h-.22)/6-.018,0)
        for i in (-1,0,1):
            plate(x+(-.114 if x==b else .114),i*w*.798,bed+h*.5,.118,.157,h,1)
    if cargo in ('rails','slats'):
        # padlocked stowage cases, folded straps and dividers
        for i in range(3):
            for j in [-1,1]:
                x=b+l*(i+.5)/3
                y=j*w*.446
                hh=h*(.84+.15*((i+j+1)%3))
                plate(x,y,bed+.117+hh*.5,l*.27,w*.796,hh,12 if i%2 else 14,.09)
                plate(x,y,bed+.13+hh,l*.273,w*.82,.136,1,.043)
                for a in [-1,1]:
                    plate(x+a*l*.079,y,bed+.212+hh,.136,w*.832,.069,5)
                    plate(x+a*l*.079,y+j*w*.406,bed+.13+hh/2,.136,.071,hh,5)
                    plate(x+a*l*.079,y+j*w*.41,bed+hh-.245,.251,.095,.18,6)
        for i in [-1,1]:
            rod((end,i*(w-.13),bed),(end,i*(w-.13),roof+.55),.076,1)
        for i in range(4):plate(end,0,roof+.55-i*.413,.095,2*w-.18,.118,14)
    else:
        # continuous tent, scalloped flanks and seams over each hoop
        top=roof+(1 if cargo=='canvas' else .6)
        rings=[]
        for i in range(33):
            x=b+l*i/32
            bulge=.036*sin(i*pi/2)**2
            curve=[(-w+.106,bed+h-.325),(-w+.02-bulge,bed+h),(-w+.073,top-.772),
                   (-w+.45,top-.166),(-w*.53,top+.085),(0,top+.161),
                   (w*.53,top+.085),(w-.45,top-.166),(w-.073,top-.772),
                   (w-.02+bulge,bed+h),(w-.106,bed+h-.325)]
            pts=[(x,y,z-(.105*abs(sin(i*pi/4)) if k in range(2,9) else 0)) for k,(y,z) in enumerate(curve)]
            rings.append(pts)
            if i%4==0:rail(pts[1:-1],.042,1)
        loft(rings,14)
        plate(b-.034,0,(bed+h+top)*.5,.054,2*w-1.02,top-bed-h-.19,1)
        disk(b-.159,0,top-.49,.227,2*w-.91,1,15,20)
        for y in (-1.89,0,1.89):disk(b-.159,y,top-.49,.25,.143,1,3,20)
        for y in (-1.66,1.66):plate(b-.086,y,top-1.42,.043,1.51,.68,7)


def tank(end):
    mid=(end+tail)/2
    l=end-tail
    z=bed+2.09
    def ring(x,r):
        return [(x,w*.916*r*cos(i*pi/24),z+2.08*r*sin(i*pi/24)) for i in range(48)]
    plate(mid,0,bed-.15,l,w*1.87,.46,1,.06)
    loft([ring(tail+.62,.65),ring(tail+.91,.924),ring(tail+1.36,1),
          ring(end-1,1),ring(end-.44,.91),ring(end-.19,.66)],0)
    for i in range(5):
        x=tail+1.54+i*(l-2.71)/4
        loft([ring(x-.11,1.016),ring(x+.11,1.016)],1)
        plate(x,0,bed+.15,.256,w*1.69,.58,14)
    plate(mid,0,z+2.07,l-1.07,2.27,.183,5)
    for s in [-1,1]:
        y=s*1.07
        for i in range(8):rod((tail+.7+i*(l-1.6)/7,y,z+2.13),(tail+.7+i*(l-1.6)/7,y,z+2.73),.04,1)
        rod((tail+.66,y,z+2.73),(end-.85,y,z+2.73),.051,6)
        for i in range(3):
            x=mid+(i-1)*1.52
            plate(x,s*(w-.31),bed+.37,1.49,.49,1.18,14,.072)
            plate(x,s*(w-.04),bed+.37,1.31,.054,1.01,1)
            plate(x,s*w,bed+.54,.38,.066,.082,6)
        disk(mid,s*2.16,bed+1.18,.171,l-.71,0,1)
    for x in [mid-3,mid,mid+3]:
        disk(x,0,z+2.24,.69,.22,2,1,32)
        disk(x,0,z+2.39,.635,.088,2,15,32)
        for a in range(10):
            disk(x+.532*cos(pi*a/5),.532*sin(pi*a/5),z+2.455,.043,.07,2,6,6)
    plate(tail+.36,0,bed+1.56,1.22,w*1.97,3.49,0,.14)
    for y in [-1.21,1.21]:
        plate(tail-.295,y,bed+1.56,.092,2.16,3.17,1)
        for j in range(14):plate(tail-.37,y,bed+.17+.213*j,.092,2.095,.174,15)
    for y in [-.503,.503]:rod((tail-.65,y,2.11),(tail-.65,y,z+2.44),.061,6)
    for j in range(12):rod((tail-.65,-.54,2.21+.465*j),(tail-.65,.54,2.21+.465*j),.056,6)
    for s in (-1,1):
        plate(end+.62,s*.97,bed+.78,1.1,.18,1.6,3)
        rod((tail-.65,s*.503,z+2.44),(tail+.33,s*.503,z+2.12),.058,6)
        for x in [tail+2,end-2]:
            plate(x,s*2.08,bed+.63,.29,.32,1.35,1)
    disk(end+.62,0,bed+1.61,.17,2.34,1,6)
    tire(end+.62,0,bed+1.61,1,1.37)


chassis()
cab()
fascia()
if cargo=='tanker':tank(rear-1.43)
else:flatbed(rear-.32)
for name,pos in {'FX_Stress_01':(nose-.4,0,sill),'Fx_Stress_02':(rear,0,roof),
                 'FX_Fumee_Roue_G1':(wheels[-1],w-.58,.12),'FX_Fumee_Roue_D1':(wheels[-1],.58-w,.12),
                 'Fx_Incendie':(rear,0,bed),'Fx_Moteur':(nose,0,floor)}.items():
    pivot(name,pos,base)
bind(base)
for letter,sign in [('G',1),('D',-1)]:
    for j,x in enumerate(wheels,1):
        center=x,sign*(w-R*.428),R
        mount=pivot('Roue_Elev_'+letter+str(j),center,base)
        wheel=pivot('Roue_'+letter+str(j),center,mount)
        tire(*center,sign,R)
        bind(wheel)
preview_rounds=[]
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()

scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.01
triangles = sum(len(face.vertices) - 2 for obj in bpy.data.objects if obj.type == 'MESH'
                for face in obj.data.polygons)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'cargo.blend'))
image.filepath = bpy.path.relpath(str(texture_path))
bpy.ops.wm.save_mainfile()

to_fbx = axis_conversion(to_forward='-Z', to_up='Y').to_4x4()
to_blender = to_fbx.inverted()
bpy.context.view_layer.update()
objects = list(bpy.data.objects)
worlds = {obj: obj.matrix_world.copy() for obj in objects}
rebased = {obj: world @ to_blender for obj, world in worlds.items()}


def depth(obj):
    return 0 if obj.parent is None else 1 + depth(obj.parent)


for obj in sorted(objects, key=depth):
    if obj.type == 'MESH':
        obj.data.transform(to_fbx)
    obj.matrix_world = rebased[obj]
bpy.context.view_layer.update()
for obj in objects:
    obj.select_set(obj not in preview_rounds)
bpy.ops.export_scene.fbx(use_selection=True, filepath=str(OUT / 'cargo.fbx'), object_types={'MESH', 'EMPTY'},
                         axis_forward='-Z', axis_up='Y', apply_unit_scale=True,
                         add_leaf_bones=False, bake_anim=False, path_mode='RELATIVE', embed_textures=False)
# Toolkit 0.13.6 drops unembedded textures during whole-unit import.
# Keep the master files external and embed only in the disposable bridge.
if '--bridge' in sys.argv:
    bridge = OUT/'bridge'
    bridge.mkdir(exist_ok=True)
    bpy.ops.export_scene.fbx(use_selection=True, filepath=str(bridge/'cargo.fbx'),
                             object_types={'MESH','EMPTY'}, axis_forward='-Z', axis_up='Y',
                             apply_unit_scale=True, add_leaf_bones=False, bake_anim=False,
                             path_mode='COPY', embed_textures=True)
print('EXPORTED', triangles-sum(len(f.vertices)-2 for obj in preview_rounds for f in obj.data.polygons), 'triangles')


camera = bpy.data.cameras.new('Preview')
obj = bpy.data.objects.new('Preview',camera)
scene.collection.objects.link(obj)
scene.camera = obj
camera.type = 'ORTHO'
camera.ortho_scale = max(20,2.49*front)
obj.location = (21,-37,19)
obj.rotation_euler = (Vector((0,0,roof*.5))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.color_type = 'TEXTURE'
scene.display.shading.studio_light = 'paint.sl'
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = 'BOTH'
scene.render.resolution_x, scene.render.resolution_y = 1360, 970
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.filepath = str(OUT/'preview.png')
bpy.ops.render.render(write_still=True)
obj.location = (-28,35,18)
obj.rotation_euler = (Vector((0,0,roof*.5))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath = str(OUT/'rear.png')
bpy.ops.render.render(write_still=True)
