"""Original fixed-wing game art, including separate props and showroom landing gear.
Blender 4.5 --background --factory-startup -P prepare_air.py -- KJ2R ...
Art-space dimensions, not physical dimensions.
"""
from pathlib import Path
import sys
from math import pi, sin, cos
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as sc
import prepare_wings as wing
from prepare_showroom import tube, frame, slab, surface, shell, oval, skin, light, dark, seam, floor, link, tire
from prepare_wings import airfoil, fairing, sides

# Nose and tail stations, max section, wing stations, tailplane height, fin tip.
heavy={
    'KJ2R':(23.2,-23.6,2.38,2.32,[(1,6.8,-3.1,2.2,.85),(6.2,4.8,-4.3,2.13,.67),(13,-.12,-7,1.81,.485),(21,-6.1,-10.37,1.44,.28),(24,-8.46,-11.31,1.19,.16)],10.21,11.52),
    'KJ3K':(24.4,-22.5,2.76,2.47,[(1.3,8.1,-2.8,2.26,1.12),(6.3,5.7,-4.22,2.31,.73),(13.5,1.12,-6.78,2.15,.49),(21,-4.03,-9.12,1.93,.27),(23.4,-5.72,-9.6,2.05,.17)],9.87,10.35),
    'KJ500':(18.5,-17.8,1.82,1.77,None,2.44,7.53),
    'Y9EL':(19.35,-18.23,1.8,1.76,None,2.34,7.84),
    'Y9EW':(19.3,-18.03,1.8,1.76,None,2.33,7.84),
    'KQ200':(18.24,-21.78,1.78,1.74,None,2.38,7.62),
    'KJ600':(11.89,-12.2,1.586,1.55,[(.76,3.38,-2.5,1.65,.51),(4.81,3.24,-2.52,1.77,.54),(8.6,2.74,-2.3,1.78,.358),(13.6,2.21,-1.97,1.72,.23),(15,.93,-1.68,1.61,.123)],2.14,5.12),
    'AG600':(19.6,-19.45,1.99,2.08,[(1,5.39,-2.31,2.71,.72),(6.37,4.94,-2.42,2.88,.52),(12,4.14,-2.44,3.16,.38),(18.34,3.29,-2.26,3.65,.23),(20.39,2.23,-1.85,3.78,.13)],9.17,9.78),
    'H6K':(20.75,-19.13,1.61,1.67,None,3.66,8.57),
    'H6J':(20.92,-19.87,1.62,1.68,None,3.66,8.57),
}
jets={'J11B':(16.87,-15.41,11.33,1.56),'J16':(16.93,-15.61,11.6,1.68),
      'J16D':(16.49,-15.52,11.46,1.71),'J15D':(15.95,-15.46,11.27,1.69),
      'J15T':(16.32,-15.49,11.32,1.59),'J35A':(15.18,-13.31,9.57,1.62)}
small={'BZK5':(7.2,-7.81,12.95),'GJ2':(9.53,-9.91,15.6),
       'CH802':(4.3,-4.48,7.75),'VTU':(5.41,-5.49,8.68)}
ywing=[(.84,4.71,-2.85,1.86,.72),(5.1,4.34,-2.86,1.87,.547),(10.48,3.63,-2.93,1.78,.458),(16.5,2.47,-2.28,1.489,.248),(19.11,1.39,-1.88,1.19,.13)]
bwing=[(.84,6.69,-3.59,.91,.71),(4.18,4.48,-4.55,.964,.627),(8,-.08,-7.24,.8,.386),(14,-6.58,-10.04,.59,.243),(17.87,-9.43,-11.7,.52,.116)]


def pod(x,y,z,r,length,c=skin):
    fairing([(x-length*u,y,z,r*t,r*t) for u,t in [(0,.09),(.083,.67),(.22,.951),(.38,1),(.7,.921),(.9,.67),(1,.08)]],c)


def windows(x,w,z,span):
    for side in sides:
        for j in range(4):
            a,b=j*.435+.044,j*.435+.434
            def pt(t,lower):
                return (x+span*cos(t)+(.19 if lower else 0),side*w*sin(t),z+(-.051 if lower else .535)-.078*abs(sin(t)))
            q=[pt(a,0),pt(a,1),pt(b,1),pt(b,0)]
            slab(q,(0,.018*side,0),7)
            frame(q+q[:1],.039,dark)


def disk(x,z,r,top):
    for side in sides:
        slab([(x+1.27,side*.72,top),(x+.73,side*.68,z-.31),(x-1.56,side*.76,z-.31),
              (x-2.3,side*.74,top-.18)],(0,side*.24,0),skin)
        frame([(x+1.18,side*.8,top),(x+.61,side*.8,z-.52)],.082,light)
    def ring(k,d):
        return [(x+r*k*cos(a*pi/48),r*k*sin(a*pi/48),z+r*d) for a in range(96)]
    shell([ring(k,d) for k,d in [(.23,-.132),(.63,-.105),(.92,-.065),(.992,-.034),(1,0)]],dark)
    shell([ring(k,d) for k,d in [(1,0),(.997,.028),(.94,.074),(.708,.127),(.42,.159),(.09,.17)]],skin)
    shell([ring(1.002,-.016),ring(1.002,.003)],seam)
    for j in range(3):
        a=j*2*pi/3
        frame([(x+r*k*cos(a),r*k*sin(a),z+r*d+.012) for k,d in [(.09,.17),(.42,.159),(.708,.127),(.94,.074)]],.018,dark)


def turbofan(x,y,z,r,length):
    fairing([(x-length*u,y,z,r*t,r*t) for u,t in [(0,.957),(.059,1),(.17,1.03),(.48,.985),(.718,.923),(.91,.77),(1,.643)]],skin,.96,True)
    for a,b,w,c in [(0,.047,.966,6),(.043,.067,.924,dark),(.062,.083,.856,4),(-length-.14,-length,.642,5),(-length-.16,-length-.14,.513,4)]:
        tube((x+a,y,z),(x+b,y,z),w*r,c,48)
    for j in range(30):
        a=j*pi/15
        def pt(t,u):
            return (x+.088,y+r*u*cos(t),z+r*u*sin(t))
        slab([pt(a,.19),pt(a+.15,.19),pt(a+.268,.805),pt(a+.19,.823)],(.014,0,0),5)
    pod(x+.38,y,z,r*.243,.346,6)


def prop(x,y,z,r,n,d=1):
    tube((x-.41*d,y,z),(x+.11*d,y,z),.167*r,5,24)
    pod(x+.42*d if d==1 else x+.09,y,z,r*.146,.52,light)
    props.append(((x,y,z),r,n,d))


def tailfin(x,y,z,h,l,s,lean=0,c=skin):
    q=[(x+l,y,z),(x+.24*l,y+s*lean,z+h),(x-.15*l,y+s*lean,z+h-.021),(x-.22*l,y,z)]
    slab(q,(0,s*.166,0),c)
    for side in (0,1):
        def on(u,t):
            a,b=[Vector(q[i]).lerp(Vector(q[3-i]),u) for i in (0,1)]
            return a.lerp(b,t)+Vector((0,s*(.192 if side else -.026),0))
        for t in (.24,.56,.93):
            frame([on(.03,t),on(.974,t)],.019,dark)
        for u in (.047,.809,.946):
            frame([on(u,.04),on(u,.964)],.022,seam)
        if h>3:
            toward_port = (s < 0) == bool(side)
            number = wing.row_art['number']
            for j,ch in enumerate(number[::-1] if toward_port else number):
                u=.21+.117*j
                a,b=(u+.11,u) if toward_port else (u,u+.11)
                surface([on(a,.618),on(b,.618),on(b,.738),on(a,.738)],ch)
    for t in (.19,.84,.955):
        a,b=[Vector(q[i]).lerp(Vector(q[3-i]),t)+Vector((0,s*.18,0)) for i in (0,1)]
        frame([a,b],.024,dark)
    frame(q[1:3],.086,light)
    tube(q[1],q[2],.069,10,12)


def patches(nose,w,h):
    for s in sides:
        y=w*s
        for start in (nose*.547,-nose*.316):
            a=start
            p=[(a+.47,y*.961,.25),(a-.58,y*.961,.25),(a-.58,y*.973,1.16),(a+.47,y*.973,1.16)]
            frame(p+p[:1],.046,seam)
            tube((a,y*.96,.929),(a,y*1.011,.929),.14,7,16)
        for j in range(7):
            x=nose*(.366-j*.076)
            tube((x,y*.98,.873),(x,y*1.01,.873),.089,7,16)
            tube((x,y*.983,.647),(x+.14,y*.985,.647),.021,6,8)
        for x in (nose*.47,-nose*.33,nose*.225):
            slab([(x,.12*s,h+.49),(x-.28,.12*s,h+1.08),(x-.54,.12*s,h+1.12),(x-.48,.12*s,h+.51)],(0,s*.048,0),dark)


def transport():
    f,b,w,h,sec,tail,tip=heavy[key]
    big=key in ('KJ2R','KJ3K')
    ship=key=='AG600'
    deck=key=='KJ600'
    bomber=key.startswith('H6')
    rear=-17.37 if key=='KQ200' else b
    sec=sec or (bwing if bomber else ywing)
    profile=[(1,.032,.53),(.989,.31,.54),(.957,.633,.57),(.916,.818,.64),(.844,.916,.762),(.733,.985,.76),(.48,1,.73),(.16,1.01,.714),(-.22,1,.72),(-.47,.973,.77),(-.59,.894,1.01),(-.74,.692,1.48),(-.88,.473,1.87),(-.976,.286,2.12),(-1,.123,2.17)]
    if bomber: profile[:5]=[(1,.036,.54),(.988,.36,.51),(.933,.767,.483),(.847,.912,.548),(.783,.936,.699)]
    if ship:profile[:4]=[(1,.052,.576),(.96,.36,.621),(.907,.67,.67),(.869,.8,.814)]
    if key=='KJ3K':profile[1:5]=[(.986,.44,.62),(.964,.69,.69),(.919,.824,.817),(.877,.94,.914)]
    shape=[(t*(f if t>0 else -rear),0,z,r*w,r*h) for t,r,z in profile]
    fairing(shape[:4],dark if not ship else skin)
    fairing(shape[3:],skin,.79 if key=='KJ3K' else .944,True)
    cockpit=.79 if bomber else .847
    pod(f*(cockpit+.082),0,h*.703+.61,w*.495,f*.255,skin)
    windows(f*cockpit,w*.747,h*.815+.53,f*.089)
    patches(f,w,h)
    if key=='KJ2R':
        pod(f-.185,0,-.477,1.346,3.54,7)
        for j in range(5):
            a=(j-2)*.395
            frame([(f-.72,a,.05),(f-1.03,a,-1.555),(f-2.29,a,-1.729)],.041,6)
    if ship:
        for s in sides:
            keels=[[(x,0,z-r-.24),(x,s*width*.847,z-.47*r),(x,s*width*.975,z-.16*r)] for x,_,z,width,r in shape[:12]]
            for j in range(1,len(keels)):
                for k in range(2):
                    slab([keels[j-1][k],keels[j][k],keels[j][k+1],keels[j-1][k+1]],(0,0,.087),light)
            frame([q[1] for q in keels],.062,dark)
    if not deck:
        tailfin(rear+1.72,-.083,1.92,tip-1.92,.399*f,1)
    for s in sides:
        airfoil(sec,s)
        tx=rear+2.41
        span=9.33 if big else (7.27 if not deck else 7.61)
        airfoil([(.062,tx+4.47,tx-1.35,tail,.347),(span*.52,tx+2.24,tx-1.49,tail+.16,.241),(span,tx-.13,tx-2.44,tail+.236,.128)],s,False)
        if deck:
            for y in (3.38,7.11):
                tailfin(rear+.39,s*y,.79,4.34,3.12,s)
        if big:
            for y,dx,top in [(6.62,7.19,1.99),(12.85,2.49,1.72)]:
                r=1.269 if key=='KJ2R' else 1.568
                z=top-r-.65
                slab([(dx-1,y*s,z+.71),(dx-2,y*s,top+.22),(dx-6.37,y*s,top+.19),(dx-4.77,y*s,z+.61)],(0,s*.268,0),dark)
                turbofan(dx,s*y,z,r,6.13)
        elif bomber:
            turbofan(7.63,s*2.42,.511,1.056,12.12)
            pod(-2.47,s*7.56,.489,.568,6.21)
            if key=='H6J':
                pod(-7.88,s*17.76,.53,.302,4.95,dark)
                pod(1.59,s*4.28,.563,.521,6.513)
        else:
            for y,x,z in ([(4.82,5.35,1.82)] if deck else [(5.34,6.71,2.85 if ship else 1.81),(10.4,5.91,3.094 if ship else 1.71)]):
                y*=s
                fairing([(x-u,y,z,r,.937*r) for u,r in [(0,.48),(.54,.744),(2.74,.874),(5.02,.795),(7.14,.52),(8.4,.21)]],skin,.87,True)
                pod(x+.06,y,z-.493,.397,2.59,dark)
                prop(x+.21,y,z,3.063 if deck else 2.389,6)
        if not bomber and not deck and not ship:
            pod(f*.264,s*w*.862,-.24,.875 if big else .631,f*.747,dark)
        if ship:
            slab([(1.42,s*16.87,3.59),(.64,s*16.87,1.55),(-1.23,s*16.87,1.58),(-1.7,s*16.87,3.54)],(0,s*.24,0),skin)
            pod(2.64,s*16.91,1.539,.531,5.38)
        if key in ('KJ500','KQ200','Y9EW','Y9EL'):
            tailfin(rear+1.33,s*5.49,1.56,2.23,2.11,s)
            if key!='KQ200':
                pod(8.13,s*1.616,.752,.56,4.176,dark)
                pod(-6.92,s*1.47,.969,.537,4.69)
        if key=='Y9EW':
            pod(.48,s*3.032,1.932,.623,5.52,dark)
            pod(-1.019,s*18.9,1.19,.289,3.13)
        if key=='Y9EL':
            for j in range(5):
                x=9.95-j*3.42
                tube((x,s*.48,-.721),(x-.161,s*.61,-1.72),.063,5)
    if key in ('KJ2R','KJ3K','KJ500','KJ600'):
        disk(-f*.224,6.68 if big else 4.99,6.21 if big else (4.72 if deck else 4.958),h+.51)
    if key=='KQ200':
        tube((rear+.29,0,2.14),(b,0,2.27),.18,dark,20)
        pod(14.4,0,-.51,1.011,4.29,dark)
    if key in ('Y9EL','Y9EW'):
        pod(6.68 if key=='Y9EL' else -1.53,0,2.49,.752,5.387,dark)
    if key=='H6J':
        pod(12.31,0,-.563,.695,3.97)

def fighter():
    f,b,span,w=jets[key]
    twin=key in ('J15D','J16D','J16')
    naval=key.startswith('J15')
    stealth=key=='J35A'
    ew=key.endswith('D')
    xs=[(1,.022,.31),(.966,.238,.41),(.883,.485,.55),(.786,.636,.64),
        (.591,.769,.81),(.44,.827,.889),(.31,.986,.828),(.175,1.183,.894),
        (-.086,1.29,.841),(-.483,1.09,.736),(-.772,.664,.66),(-.928,.375,.54),(-1,.111,.516)]
    profile=[(f*t if t>=0 else -b*t,0,h,w*r,r*(1.29 if stealth else 1.162)) for t,r,h in xs]
    fairing(profile[:5],dark if key!='J11B' else seam)
    fairing(profile[4:],skin,.682 if stealth else .908,True)
    if key=='J11B':
        tube((f-.148,0,.322),(f+1.05,0,.303),.032,6)
    end=.25 if twin else .342
    can=[]
    for j in range(19):
        a=j/18
        x=f*(.734-(.734-end)*a)
        r=.019+.985*sin(pi*a)**.671
        can.append([(x,.829*r*cos(t*pi/28),1.29+.55*a+r*.991*sin(t*pi/28)) for t in range(29)])
    shell(can,7)
    for j in ([0,5,11,17] if twin else [0,5,16]):
        frame(can[j],.051,dark)
    for j in (0,-1):
        frame([p[j] for p in can],.061,skin)
    for s in sides:
        y=(1.32 if stealth else 1.656)*s
        fairing([(x,y,z,r,r*h) for x,z,r,h in [(5.63,.218,.811,.89),(4.52,.24,1.017,.971),
                 (2.22,.347,1.156,.998),(-2.05,.468,1.21,.934),(-6.74,.735,1.116,.917),
                 (b+2.26,.618,.976,.938)]],skin,.636 if stealth else .795,True)
        fairing([(5.742,y,.215,.774,.669),(5.637,y,.215,.814,.712)],4,.55)
        for j in range(8):
            x=4.42-j*.241
            frame([(x,y+.32*s,1.221),(x-.17,y+.71*s,1.092)],.038,seam)
        wing.exhaust(y,.61,.928)
        if stealth:
            sec=[(.61,7.76,-8.4,1,.661),(2.6,5.76,-9.51,.894,.529),(4,3.87,-8.94,.854,.414),
                 (7.73,-.843,-6.73,.699,.239),(span,-3.21,-5.56,.646,.109)]
        else:
            sec=[(.77,9.34,-7.22,.83,.481),(1.86,7.04,-7.94,.88,.478),(2.89,3.21,-8.614,.924,.432),
                 (5.34,.64,-8.569,.859,.349),(span*.885,-4.776,-8.314,.736,.159),(span,-6.19,-8.23,.689,.1)]
        airfoil(sec,s)
        airfoil([(1.46,b+7.51,b+.24,.559,.36),(4.61,b+4.76,b+.249,.551,.236),
                 (6.595,b+2.32,b+.968,.51,.109)],s,False)
        tailfin(b+2.68,s*(2.11 if stealth else 2.58),.653,4.21 if stealth else 5.43,6.37,s,2.32 if stealth else .664)
        if not stealth:
            slab([(-8.3,s*2.47,.413),(-11.87,s*3.13,-1.175),(-12.8,s*3.12,-1.06),(-11.25,s*2.47,.31)],(0,.124*s,0),dark)
        if naval:
            airfoil([(1.15,6.27,3.213,.913,.214),(4.731,3.72,2.791,.899,.114)],s,False)
            frame([(-1.289,s*7.12,.993),(-8.449,s*7.12,.866)],.077,6)
            for j in range(7):
                x=-1.86-j*.904
                tube((x,s*7.07,.89),(x,s*7.21,.89),.127,5,12)
        if ew:
            pod(-4.11,s*span,.729,.406 if naval else .357,5.19 if naval else 5.57,dark)
            for j in range(5):
                tube((-5.95-.42*j,s*span,.715),(-6.011-.42*j,s*span,.715),.412 if naval else .368,6)
            pod(4.19,s*1.473,1.579,.372,3.87)
        elif not stealth:
            pod(-5.357,s*span,.702,.139,3.51,6)
        if key=='J16':
            pod(8.33,s*1.18,.827,.27,3.71)
        if key=='J15T':
            pod(7.22,s*1.45,.891,.31,3.26,dark)
    if naval:
        tube((b+3.8,0,.12),(b-.29,0,-.278),.064,6)
        tube((b-.29,-.234,-.278),(b-.29,.234,-.278),.082,5)
    if twin:
        pod(5.91,0,1.908,.413,7.23,skin)


def unmanned():
    f,b,span=small[key]
    a=key=='GJ2'
    vt=key=='VTU'
    boom=key in ('BZK5','VTU')
    width=.93 if a else (.716 if key=='BZK5' else .54)
    back=b*.403 if boom else b
    height=width*1.11
    profile=[(1,.03,.627),(.972,.41,.646),(.914,.714,.699),(.75,.983,.818),(.51,1,.831),
             (.25,.944,.746),(0,.866,.637),(-.29,.767,.62),(-.72,.539,.596),(-1,.314,.659)]
    fairing([(x*(f if x>=0 else -back),0,z,r*width,height*r) for x,r,z in profile],skin,.846,True)
    if key!='CH802':
        pod(.89*f,0,-.094,.587 if a else .448,.19*f,dark)
        tube((.861*f,0,-.148),(.892*f,0,-.176),.256,7)
    for s in sides:
        z=1.024
        airfoil([(.1,2.17,-1.937,z,.312),(span*.298,1.54,-1.94,z+.016,.269),
                 (span*.61,.694,-1.836,z+.167,.211),(span*.88,-.316,-1.759,z+.293,.128),
                 (span,-.763,-1.721,z+.413,.089)],s)
        if boom:
            y=s*2.817
            front=3.51 if vt else 2.03
            pod(front,y,.977,.243,front-b+.21)
            tailfin(b+.514,y,.923,1.85,2.089,s,-1.33 if not vt else .14)
            airfoil([(.017,b+1.615,b-.142,1.009,.139),(2.891,b+1.37,b-.097,.997,.126)],s,False)
        else:
            tailfin(b+2.142,s*.34,.542,2.613 if a else 1.829,3.129 if a else 1.787,s,2.49 if a else 1.466)
        if vt:
            for x in (2.707,-2.817):
                tube((x,y,.988),(x,y,1.623),.162,5)
                tube((x,y,1.61),(x,y,1.81),.104,6)
                props.append(((x,y,1.706),1.449,2,0))
        if a:
            slab([(-.812,span*s,1.38),(-1.53,(span+.354)*s,2.33),(-1.87,(span+.354)*s,2.382),(-1.691,span*s,1.32)],(0,s*.062,0),dark)
            for j in range(8):
                tube((-4.45-j*.236,s*.565,1.078),(-4.55-j*.236,s*.59,.566),.042,seam)
    prop(back-.34,0,.671,1.975 if a else (1.26 if boom else .947),3 if a else 2,-1)

def gear():
    f=heavy[key][0]
    x=.663*f
    z=floor+.41
    for s in sides:
        tire(x,s*.164,z,.41,.249)
        link((x+.194,s*.073,z+.72),(x,s*.061,z),.077)
        big=key in ('KJ2R','KJ3K')
        track=2.17 if big else 1.771
        if key=='KJ600':track=4.81
        if key.startswith('H6'):track=7.57
        if key=='AG600':track=2.234
        main=-.13*f
        r=.529 if big else .451
        top=Vector((main+.321,s*(track-.24),1.71 if key=='KJ600' else .363))
        bot=Vector((main,s*track,floor+r))
        link(top,bot,.148)
        link((main-1.312,top.y,top.z),top.lerp(bot,.59),.078)
        link((main+1.5,top.y,top.z),top.lerp(bot,.469),.069)
        for a in ((-.61,.61) if big or key.startswith('H6') else (0,)):
            for j in (-1,1):
                tire(main+a,s*track+j*.238,floor+r,r,.324)
            tube((main+a,s*track-.35,floor+r),(main+a,s*track+.35,floor+r),.148,6)
        if big or key.startswith('H6'):
            tube((main-.61,s*track,floor+r),(main+.61,s*track,floor+r),.147,5)
        y=top.y+s*.51
        slab([(main-1.07,y,.14),(main+1.12,y,.14),(main+1,y+.19*s,-1.465),
              (main-.92,y+.19*s,-1.584)],(0,s*.072,0),skin)
    link((x+.32,0,.116),(x+.048,0,z+.53),.119)
    link((x-1.44,0,.11),(x+.185,0,z+1.21),.083)


def generate(key):
    global props
    props=[]
    wing.row_art,_=sc.library(key)
    wing.key=key
    if key in heavy:
        f,b,w,h,sec,tail,tip=heavy[key]
        half=(sec or (bwing if key.startswith('H6') else ywing))[-1][0]
        sc.export(key,transport,(b,0,-2,half),props=props,stations=())
        sc.export('LG'+key,gear,axle=(f*.663,0,floor+.41))
        scale=max(f-b,half*2)*.0145
    else:
        f,b,half=(jets if key in jets else small)[key][:3]
        dims=(f*.421,b*.216,2.77,.439,.64) if key in jets else (f*.51,b*.23,1.24,.257,.319)
        wing.gearsets[key]=dims
        wing.tails[key]=(b,1.65)
        sc.export(key,fighter if key in jets else unmanned,(b,1.65,-6,half),
                  props=props,stations=((1,2),(2,6)) if key in jets else ())
        sc.export('LG'+key,wing.legs,axle=(dims[0],0,floor+dims[3]))
        scale=max(f-b,half*2)*.0142
    sc.preview(key,'LG'+key,scale)


if __name__=='__main__':
    for key in sys.argv[sys.argv.index('--')+1:] or [*heavy,*jets,*small]:
        generate(key)
