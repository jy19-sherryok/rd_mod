"""Original CHI rotary-wing art for the game. Blender 4.5, no external parts.
All measurements below are in the local art grid.
"""
import sys
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as sc
import prepare_wings as wing
from prepare_air import pod
from prepare_showroom import tube, shell, frame, slab, surface, tire, link, oval, floor, skin, light, dark, seam
from prepare_wings import fairing, airfoil, sides

# nose, tail, width, height, mast, disc, blade counts
profiles={
    'Z10H':(8.65,-10.46,.943,1.26,3.1,9.67,5,4),
    'Z19H':(7.86,-9.53,.878,1.08,2.91,8.47,4,9),
    'Z10AH':(8.91,-10.62,1.085,1.38,3.24,9.91,5,4),
    'Z21H':(9.27,-11.57,1.14,1.46,3.5,10.5,5,4),
    'Z20H':(8.49,-11.93,1.72,1.69,3.61,11.1,5,4),
    'Z8G':(10.52,-14.91,2.08,2.12,4.31,13.74,6,5),
    'Z8L':(11.16,-15.45,2.46,2.24,4.52,14.49,6,5),
    'MI171':(10.17,-14.21,2.42,2.21,4.42,13.41,5,3),
    'Z20F':(8.72,-12.17,1.78,1.74,3.62,11.09,5,4),
    'Z18F':(10.61,-15.26,2.15,2.24,4.39,13.95,6,5),
}


def node(name,parent=None,pos=(0,0,0)):
    anchor=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(anchor)
    anchor.parent=parent
    anchor.location=pos
    return anchor


def bake(parent):
    obj,mat,img=sc.painted_mesh(parent,atlas)
    sc.v.clear()
    sc.faces.clear()
    sc.inks.clear()
    return obj,img


def panel(points,s,ink=7,border=.052):
    slab(points,(0,s*.018,0),ink)
    frame(points+points[:1],border,seam)


def blades(parent,n,pos,r,count):
    mount=node('Bloc_Moteur_'+str(n),parent,pos)
    if n==2:
        mount.rotation_euler[0]=-pi/2
    pivot=node('Helice_LS_'+str(n),mount)
    tube((0,0,-.046*r),(0,0,.023*r),.036*r,5,28)
    tube((0,0,.022*r),(0,0,.034*r),.03*r,6,24)
    for j in range(count):
        a=j*2*pi/count
        def point(x,y,z):
            return Vector((x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),z))*r
        for x,y,k in [(.014,.086,.011),(.056,.072,.016),(.076,.112,.009)]:
            tube(point(x,0,0),point(y,0,0),r*k,6)
        tube(point(.04,.019,0),point(.091,.019,.004),r*.003,9,8)
        for lo,hi,c in [(.089,.151,6),(.151,.91,4),(.91,.97,5),(.97,1,11)]:
            loops=[]
            for x in [lo,(lo+hi)*.5,hi]:
                sweep=-.022*x-.45*max(0,x-.904)
                w=(.014+.012*min(1,x*6))*(1 if n==1 else 2.85)
                loops.append([point(x,sweep+y*w,(y*.093+z)*w+.019*x*x) for y,z in
                              [(-1,0),(-.68,.112),(.23,.147),(.92,.08),(1,0),(.68,-.055),(-.87,-.047)]])
            shell(loops,c)
    bake(pivot)


def tandem():
    profile=[(1,-.14,.11,.09),(.948,-.16,.52,.39),(.79,-.12,.82,.57),(.52,.04,1,.82),
             (.37,.13,1,.96),(.19,.19,1,1),(-.07,.13,.95,1.04),(-.267,.23,.81,.89),(-.388,.442,.616,.597),(-.493,.648,.426,.422)]
    fairing([(x*f if x>0 else x*-b,0,z,r*w,h*q) for x,z,r,q in profile],skin,.698,True)
    pod(f+.22,0,-.289,.38,1.27,5)
    for s in sides:
        for x1,x2,z1,z2,y in [(.844,.645,.37,1.614,.912),(.529,.318,1.376,2.133,.998)]:
            points=[(f*x1,0,z1),(f*x1,s*y*w,.171),(f*x2,s*y*w,z2-.12),(f*x2,0,z2)]
            panel(points,s,7,.058)
            panel([points[1],points[2],(f*x2,s*w*y,.095)],s,7,.041)
            inner=[(f*x2,s*y*w,z2-.12),(f*x2,s*w*y,.135),
                   (f*(x2-.183),s*w*y,.195),(f*(x2-.183),s*w*y,z2-.17)]
            panel(inner,s,7,.058)
            slab([inner[-1],(f*(x2-.183),0,z2-.064),(f*(x2-.183),0,.173),inner[2]],(-.053,0,0),dark)
            frame([inner[0],inner[-1]],.067,light)
            slab([points[-1],inner[0],inner[-1],(f*(x2-.183),0,z2-.064)],(0,0,.109),skin)
            frame([inner[1],inner[2]],.083,light)
        # Side panels, inspection hatches, step and handholds.
        for j in range(3):
            x=4.91-j*1.145
            q=[(x,s*w,-.152),(x-.947,s*w,-.132),(x-1.04,s*w,-.65),(x-.18,s*w,-.756)]
            slab(q,(0,-s*.462,0),skin)
            panel(q,s,dark,.022)
            for a in q:
                tube(a,Vector(a)+Vector((0,s*.04,0)),.039,6,8)
            frame([(x-.18,s*w,.028),(x-.41,s*w,.028)],.037,9)
        frame([(3.76,s*w,-.69),(3.53,s*(w+.44),-1),(2.4,s*(w+.44),-1),(2.34,s*w,-.76)],.052,6)
        span={'Z19H':3.78,'Z21H':5.38,'Z10AH':4.87}.get(key,4.53)
        airfoil([(.52,1.66,-1.36,.38,.279),(1.89,1.38,-1.16,.267,.213),
                 (span,.37,-.994,-.046,.113)],s,False)
        for y in (1.96,3.35):
            slab([(.74,s*y,.28),(-.84,s*y,.23),(-.71,s*y,-.472),(.47,s*y,-.472)],(0,s*.17,0),dark)
            tube((.62,s*y,-.487),(-.76,s*y,-.487),.092,6)
        if key in ('Z10AH','Z21H'):
            pod(1.584,s*1.293,.34,.341,3.98,dark)
            for j in range(6):
                frame([(-.63-j*.162,s*1.586,.312),(-.76-j*.162,s*1.564,.52)],.034,5)
        tube((.22,s*span,.068),(.54,s*span,.095),.096,10 if s>0 else 8)
    if key in ('Z19H','Z21H'):
        tube((0,0,mast),(0,0,mast+.642),.117,6)
        tube((0,0,mast+.469),(0,0,mast+.782),.647,5,36)
        tube((0,0,mast+.752),(0,0,mast+.834),.58,dark,36)


def cabin():
    roundbody=key=='MI171'
    profile=[(1,.067,.114,.227),(.959,.047,.608,.617),(.881,.086,.862,.833),(.755,.103,1,.994),
             (.531,.116,1,1),(.21,.116,1,1),(-.14,.116,1,1),(-.248,.162,.972,.96),
             (-.348,.484,.792,.696),(-.452,.682,.448,.39)]
    # Glass follows the actual loft, with a thin clearance for window frames.
    power=.89 if roundbody else .524
    rings=[oval(x*f if x>0 else x*-b,0,z,r*w,h*q,power) for x,z,r,q in profile]
    shell(rings,skin)
    for q in rings[1:-1]:
        frame(q+q[:1],.017,dark)
    for s in sides:
        for j in (0,1,2):
            def wind(u,t):
                i=t if s==1 else 24-t
                return Vector(rings[u][i])+Vector((.044,s*.026,.028))
            hi=9 if j==0 else 8
            def pt(j,t):
                return wind(j,t).lerp(wind(j+1,t),.452 if j==0 else 0)
            for t in range(1,hi):
                panel([pt(j,t),pt(j,t+1),pt(j+1,t+1),pt(j+1,t)],s,7,.009)
            frame([pt(j,t) for t in range(1,hi+1)],.043,seam)
            for t in (1,hi):
                frame([pt(j,t),pt(j+1,t)],.048,dark)
            if j==0:
                panel([pt(0,1),pt(0,hi),Vector((1.01*f,0,h*.446)),Vector((1.01*f,0,.114))],s,7,.047)
        frame([pt(3,t) for t in range(1,9)],.045,dark)
        y=s*(w+.02)
        for j in range(6):
            x=(.728-.156*j)*f
            if roundbody and j>0:
                tube((x-.517,y*.93,.32),(x-.517,y*1.02,.32),.445,6,32)
                tube((x-.517,y,.32),(x-.517,y*1.029,.32),.383,7,32)
            else:
                panel([(x,y,.126),(x-.126,y,1.168),(x-f*.123,y,1.147),(x-f*.123,y,.122)],s,7,.061)
            if j in (0,1,4):
                frame([(x+.07,y,-1.06),(x+.07,y,1.36),(x-.128*f,y,1.36),
                       (x-.128*f,y,-1.06),(x+.07,y,-1.06)],.023,dark)
                tube((x-.267,y*1.026,-.194),(x-.626,y*1.026,-.194),.04,6)
        frame([(5.84,y,-1.084),(5.53,y*1.21,-1.477),(.26,y*1.21,-1.477),(.15,y,-1.18)],.072,6)
        frame([(4.55,y*1.01,1.39),(-2.754,y*1.01,1.39)],.069,light)
        if key in ('MI171','Z8L','Z8G','Z18F'):
            length=8.66 if key=='MI171' else 6.37
            pod(4.33,y,-1.189,.542,length,dark if roundbody else skin)
            for j in range(4):
                x=3-j*1.246
                frame([(x,y,-.648),(x,y+s*.453,-.969),(x,y+s*.456,-1.376),(x,y,-1.702)],.046,6)
        if naval:
            slab([(1.944,y,.543),(-.18,y,.412),(-.08,y+s*1.851,-.228),(1.07,y+s*1.851,-.181)],(0,0,-.149),dark)
            pod(-1.52,s*w,.13,.377,2.431)
        if key=='Z8L':
            pod(.22,s*(w+.447),-1.024,.66,4.72)
        if key=='Z8G':
            frame([(f*.94,s*w*.426,-.773),(f+.39,s*.81,-1.148),(f+1.35,s*.81,-1.148)],.092,6)
    if naval:
        tube((f*.55,0,-h*.63),(f*.55,0,-h-.236),.891,5,36)
    if key=='Z18F':
        tube((-1.7,0,-h+.43),(-1.7,0,-h-.443),.756,dark,36)


def boom():
    t=1.97 if narrow else 2.23
    fenestron=key=='Z19H'
    fairing([(b*u,0,z,w*r,h*q) for u,z,r,q in [(.221,.498,.61,.623),(.456,.721,.486,.449),
             (.636,.978,.319,.3),(.819,1.138,.218,.248),(.992,1.36,.17,.19)]],skin,.81,True)
    if fenestron:
        def ring(y,r):
            return [(b+r*cos(j*pi/32),y,t+r*sin(j*pi/32)) for j in range(64)]
        shell([ring(y,r) for y,r in [(-.187,1.247),(-.226,1.06),(.226,1.06),(.187,1.247),(-.187,1.247)]],skin,False)
        slab([(b+.61,-.114,2.91),(b-.772,-.114,3.982),(b-1.294,-.114,3.913),
              (b-.774,-.114,2.85)],(0,.228,0),dark)
        tube((b,0,t),(b,0,t+1.14),.076,6)
    else:
        slab([(b+2,-.146,1.153),(b-.094,-.146,t+1.524),(b-1,-.146,t+1.474),
              (b-.312,-.146,.414)],(0,.292,0),skin)
        frame([(b-.093,0,t+1.54),(b-1,0,t+1.512)],.073,10)
        tube((b,-.41,t),(b,.432,t),.205,6,24)
    for s in sides:
        x=b*(.74 if narrow else .886)
        airfoil([(.084,x+1.068,x-.986,1.03,.206),(3.155,x+.05,x-1.016,1.117,.096)],s,False)
        y=s*w*.558
        # Small shared insignia at the tail root.
        surface([(b*.45+.503*s,y,.254),(b*.45-.503*s,y,.254),(b*.45-.503*s,y,1.224),(b*.45+.503*s,y,1.224)],'star')
        for j,ch in enumerate(wing.row_art['number']):
            x=b*.596+s*(1.5-j)*.27
            y=s*w*(.398+(x-b*.596)*.057)
            surface([(x+s*.133,y,.797),(x-s*.133,y,.797),(x-s*.133,y,1.155),(x+s*.133,y,1.155)],ch)
    return (b,0 if fenestron else .413,t),1.024 if fenestron else (1.71 if narrow else 2.12)


def motor():
    fairing([(x,0,z,w*t,r) for x,z,t,r in [(3.19,h*.75,.424,.28),(2.36,h,.746,.742),
             (0,h+.16,.82,.923),(-2.867,h*.91,.672,.741),(-4.268,h*.82,.317,.318)]],skin,.72,True)
    for s in sides:
        y=s*(w*.77+.341)
        z=h*.83+.26
        r=.594 if narrow else .779
        if key=='Z21H':
            y*=1.18
            z+=.124
        x=2.52 if key in ('MI171','Z8G','Z8L') else 1.83
        fairing([(x-t,y,z+dz,r*p,r*q) for t,dz,p,q in [(0,.061,.73,.77),(.38,.089,1,1.07),
                 (1.61,.12,1.16,1.16),(3.01,.11,1.14,1.02),(4.54,.08,.982,.842),(5.02,.108,.77,.661)]],skin,.693,True)
        for dx,k,c in [(.023,.724,6),(.052,.623,4),(.07,.354,5)]:
            tube((x+dx-.044,y,z+.06),(x+dx,y,z+.06),k*r,c,32)
        for j in range(8):
            a=j*pi/4
            tube((x+.086,y,z+.06),(x+.088,y+cos(a)*r*.644,z+.06+sin(a)*r*.644),.024,6,8)
        up=key in ('Z10AH','Z21H')
        end=Vector((x-5.742,y*1.09,z+(.472 if up else .102)))
        tube((x-4.84,y,z+.098),end,.663*r,5,32)
        tube(end,end+Vector((-.063,0,.018)),.529*r,4,32)
        for j in range(9):
            q=x-1.405-j*.167
            tube((q,y+s*1.121*r,z-.01),(q-.207,y+s*1.127*r,z+.421),.046,5,8)
    for a,q,r,c in [(h, mast-.05,.184,6),(mast-.726,mast-.39,.453,5),(mast-.415,mast-.309,.522,9)]:
        tube((0,0,a),(0,0,q),r,c,36)
    for j in range(main):
        a=j*2*pi/main
        link((.43*cos(a),.43*sin(a),mast-.72),(.521*cos(a+.43),.521*sin(a+.43),mast-.081),.057)


def chassis():
    aft=key in ('Z10H','Z10AH','Z19H','Z21H','Z20H','Z20F')
    x,y=(1.843,w+.958) if aft else (-1.714,w+.329)
    radius=.45 if narrow else .516
    for s in sides:
        q=Vector((x,s*y,floor+radius))
        tire(*q,radius,.339)
        link((x+.36,s*w*.729,-h*.47),q,.097)
        link((x-1.42,s*w*.779,-h*.51),q,.072)
        tube(q,q+Vector((0,-s*.257,0)),.143,6)
    x=b*.781 if aft else .677*f
    z=floor+.36
    a=.957 if aft else -h*.771
    if aft:
        tire(x,0,z,.36,.261)
        for s in sides:
            link((x+.743,s*.153,a),(x,s*.154,z),.063)
            link((x+1.874,s*.157,a),(x+.334,s*.153,-.993),.058)
    else:
        link((x,0,a),(x,0,z),.149)
        for s in sides:
            tire(x,s*.162,z,.36,.217)
            link((x-1.23,s*.166,a),(x,s*.14,z+.18),.065)
    for s in sides:
        # Service hatches and recessed vent strips on the lower fuselage.
        for j in range(3):
            start=.67-j*.876
            y=s*w*(.969 if narrow else 1.018)
            z=-h*.38
            q=[(start,y,z+.195),(start-.694,y,z+.195),(start-.694,y,z-.162),(start,y,z-.162)]
            slab(q,(0,-s*w*.32,0),dark)
            frame(q+q[:1],.018,light)
            for i in range(4):
                x=start-.115-i*.132
                tube((x,y,z-.094),(x-.081,y,z+.118),.024,5,8)
        frame([(f*.819,s*w*.57,-.29),(f*.896,s*(w+.275),-.344)],.037,6)
        for j in range(2):
            x=-2.71-j*.386
            tube((x,s*.251,-h*.552),(x-.23,s*.251,-h-.357),.057,5)


def turret(base):
    at=(f*.737,0,-.827) if narrow else (f*.496,-w,.04)
    yaw=node('Tourelle_01',base,at)
    tube((0,0,.324),(0,0,-.269),.386,5,24)
    for s in sides:
        tube((0,s*.25,-.192),(0,s*.25,-.469),.114,6)
    bake(yaw)
    pitch=node('Axe_Canon_01',yaw,(0,0,-.43))
    gun=node('Canon_01',pitch)
    length=2.243 if narrow else 1.39
    tube((-.46,0,0),(.433,0,0),.207,5,16)
    tube((.33,0,0),(length,0,0),.071,4,16)
    for x in (.567,.81,length-.18):
        tube((x,0,0),(x+.125,0,0),.104,6,16)
    node('Fx_Tourelle1_Tir_01',gun,(length,0,0))
    bake(gun)


def generate():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    base=node('Chassis')
    if narrow:
        tandem()
    else:
        cabin()
    tail,r=boom()
    motor()
    chassis()
    root,img=bake(base)
    blades(base,1,(0,0,mast),radius,main)
    blades(base,2,tail,r,secondary)
    if not naval:
        turret(base)
    for i,s in enumerate(sides,1):
        node('Fx_Chaleur_'+str(i),base,(-3.434,s*w,1.415))
        node('Fx_Stress_0'+str(i),base,(1.72,s*w,1.114))
    node('Cockpit',base,(f*.618,0,.823))
    node('Fx_Leurre',base,(b*.425,0,.62))
    if narrow or naval:
        for k,n in ([(1,2)] if naval else [(1,8),(2,4)]):
            for j in range(n):
                y=w+1.43 if naval else (3.324 if k==2 or j<4 else 1.968)+(.193 if j%4<2 else -.193)
                node(f'AA_{k}_{j+1}',base,(.26,(-1)**j*y,-.757-.337*(j//2%2)))
    sc.publish(key,root.data,root,img,atlas)
    sc.preview(key,None,radius*.0325)


if __name__=='__main__':
    for key in sys.argv[sys.argv.index('--')+1:] or list(profiles):
        wing.row_art,atlas=sc.library(key)
        f,b,w,h,mast,radius,main,secondary=profiles[key]
        narrow=key in ('Z10H','Z10AH','Z19H','Z21H')
        naval=key in ('Z20F','Z18F')
        generate()
