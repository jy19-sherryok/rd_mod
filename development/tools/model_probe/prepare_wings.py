"""Five original static airframes. Each has a separate showroom undercarriage.
Blender 4.5 background: -- J36 JXDS GJ11 WZ8 WZ7. Coordinates in game art space.
"""
from pathlib import Path
from math import pi, cos, sin
import sys
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as scene
from prepare_showroom import (tube, shell, frame, slab, surface, tire, link, oval, floor,
                              skin, light, dark, seam, library)


# Section stations in the illustration grid: lateral position, leading and trailing
# silhouette, section centre, local thickness. Each outline is authored independently.
wings={
    'J36':[(.24,17.74,-14.71,.49,1.69),(2.72,11.67,-15.11,.51,1.28),
           (4.33,9.02,-13.14,.52,1.03),(6.97,4.52,-11.32,.55,.71),
           (9.84,-1.02,-13.55,.62,.491),(13.57,-7.96,-11.57,.71,.16)],
    'JXDS':[(.13,14.51,-13.39,.51,1.26),(2.76,8.39,-12.12,.51,1.08),
            (5.87,3.88,-9.47,.45,.724),(9.66,-1.45,-7.29,.35,.371),
            (12.72,-5.29,-8.38,.24,.19),(13.26,-6.51,-8.15,.56,.103)],
    'GJ11':[(.031,10.27,-8.26,.43,1.063),(1.81,8.29,-7.43,.46,.94),
            (4.81,5.31,-4.97,.469,.58),(7.5,2.63,-7.19,.43,.45),
            (11.78,-1.66,-4.81,.41,.295),(14.51,-4.34,-5.878,.388,.094)],
    'WZ8':[(.23,10.16,-10.21,.47,.94),(1.59,5.95,-9.68,.48,.77),
           (2.37,2.21,-9.33,.48,.47),(3.21,-2.78,-8.97,.46,.293),
           (5.74,-6.69,-8.36,.48,.154)],
    'WZ7':[(.99,2.36,-1.79,.81,.379),(3.91,.69,-2.46,.87,.308),
           (8.85,-1.83,-4.69,.94,.244),(14.73,-4.73,-6.68,1.21,.16),
           (17.96,-6.31,-7.71,1.38,.097)]
}
gearsets={'J36':(8.39,-4.73,3.83,.48,.69),'JXDS':(7.26,-3.97,3.21,.436,.622),
          'GJ11':(4.84,-2.39,2.891,.399,.557),'WZ8':(4.06,-3.76,1.54,.294,.43),
          'WZ7':(6.19,-2.28,1.44,.372,.53)}
tails={'J36':(-15.29,2.307),'JXDS':(-13.648,1.359),'WZ7':(-9.74,0),
       'WZ8':(-10.34,.656),'GJ11':(-8.372,0)}
cam={'J36':.465,'JXDS':.415,'GJ11':.377,'WZ8':.276,'WZ7':.455}


def airfoil(stations,s,decorated=True):
    profile=[(1,0),(.984,.24),(.942,.49),(.857,.74),(.683,.954),(.537,1),
             (.347,.777),(.176,.456),(.043,.198),(0,0),(.038,-.13),(.265,-.454),
             (.533,-.598),(.812,-.517),(.947,-.319)]
    def point(station,t):
        y,f,b,z,h=station
        return Vector((b+(f-b)*t,s*y,z+h*next(q for u,q in profile if u==t)))
    loops=[[point(st,t) for t,q in profile] for st in stations]
    shell(loops,skin)
    for i,(a,b) in enumerate(zip(loops,loops[1:])):
        for j,c in [(0,light),(1,dark),(8,dark),(9,seam)]:
            slab([a[j],a[j+1],b[j+1],b[j]],(0,0,.015),c)
        for j in [2,6,7]:
            frame([a[j],b[j]],.014,seam)
        for j in range(2,9):
            frame([a[j],a[j+1]],.014,dark)
        if not decorated:continue
        for u in (.27,.68):
            row=[p.lerp(q,u) for p,q in zip(a,b)]
            frame(row[6:10],.018,seam)
            for j in range(5):
                v=row[7].lerp(row[8],.17+j*.155)
                tube(v,v+Vector((0,0,.032)),.023,6,7)
        if i==len(loops)-3:
            def location(u,t):
                return a[5].lerp(b[5],u).lerp(a[6].lerp(b[6],u),t)+Vector((0,0,.025))
            mark=[location(u,t) for u,t in [(.18,.934),(.822,.934),(.822,.088),(.18,.088)]]
            surface(mark if s<0 else mark[::-1],row_art['insignia'])
        if i==len(loops)-2:
            for j,ch in enumerate(row_art['number']):
                u=.041+j*.108
                quad=[a[k].lerp(b[k],t)+Vector((0,0,.026))
                      for k,t in [(5,u),(5,u+.103),(4,u+.103),(4,u)]]
                surface(quad if s<0 else quad[::-1],ch)
    tube(loops[-1][2],loops[-1][4],.077,9 if s>0 else 10,16)


def fairing(profile,c,p=.88,lines=False):
    loops=[oval(x,y,z,w,h,p) for x,y,z,w,h in profile]
    shell(loops,c)
    if lines:
        for a in loops[1:-1:2]:
            frame(a+a[:1],.0145,dark)


def exhaust(y,z,r):
    tail=tails[key][0]
    fairing([(tail+u*r,y,z,r*w,r*h) for u,w,h in
             [(8.36,.43,.36),(6.33,.95,.88),(4.11,1.36,1.09),(2.77,1.27,1.04),
              (1.49,1.12,.901),(.736,1.019,.842)]],dark,.83,True)
    def point(t,k,d):
        return Vector((tail+d*r,y+r*k*cos(t),z+r*.81*k*sin(t)))
    for i in range(28):
        a=i*pi/14
        b=a+.211
        slab([point(a,1.054,.932),point(b,1.054,.932),point(b,.874,-.043),
              point(a,.874,-.043)],(.038,0,.017),6 if i%2 else 5)
        tube(point(a,.74,0),point(a,.24,.27),r*.041,1,8)
    fairing([(tail+u*r,y,z,r*w,r*w*.81) for u,w in [(.94,1.023),(.043,.886),(.012,.731)]],4)


def spine():
    span={'J36':18.81,'JXDS':15.62,'GJ11':10.62,'WZ8':11.48,'WZ7':11.67}[key]
    w={'J36':2.593,'JXDS':1.864,'GJ11':1.46,'WZ8':1.104,'WZ7':1.361}[key]
    height={'J36':1.95,'JXDS':1.657,'GJ11':1.15,'WZ8':1.077,'WZ7':1.428}[key]
    tail=tails[key][0]
    sections=[(1,.027,.422),(.969,.354,.48),(.906,.613,.546),(.797,.802,.571),
              (.668,.912,.58),(.533,.974,.601),(.372,1,.586),(.13,1.028,.566),
              (-.166,1,.542),(-.376,.936,.498),(-.606,.846,.479),
              (-.774,.73,.497),(-.934,.449,.517),(-1,.122,.57)]
    if key=='WZ7':
        sections[:5]=[(1,.052,.39),(.988,.396,.42),(.949,.694,.63),(.873,.94,.87),(.74,1,.89)]
    shape=[(span*t if t>0 else -tail*t,0,z,w*k,height*k) for t,k,z in sections]
    fairing(shape[:4],dark,.89)
    fairing(shape[3:],skin,.87,True)
    if key in ('J36','JXDS'):
        bubble=[]
        for t,wid,high in [(.694,.047,.078),(.663,.491,.413),(.614,.851,.765),(.557,1,.993),
                           (.49,.996,.921),(.429,.878,.759),(.362,.54,.442),(.312,.058,.048)]:
            bubble.append([(t*span,w*.497*wid*cos(j*pi/32),height*.95+.38+high*sin(j*pi/32))
                           for j in range(33)])
        shell(bubble,7)
        for j in (2,5):
            frame(bubble[j],.046,5)
        for j in (0,-1):
            frame([a[j] for a in bubble],.078,dark)
        for s in sides:
            y=s*(w+.486)
            fairing([(x,y,z,q,r) for x,z,q,r in [(4.15,.14,1.01,.694),(1.89,.33,1.327,.987),
                     (-3.128,.51,1.207,.936),(-7.27,.48,.734,.548)]],skin,.66)
            fairing([(4.268,y,.117,.879,.548),(4.146,y,.117,.984,.642)],4,.593)
    if key in ('J36','GJ11','WZ7'):
        front={'J36':2.74,'GJ11':5.13,'WZ7':-1.47}[key]
        z=height+1.078
        fairing([(front,0,z,1.056,.515),(front-1.46,0,z-.082,1.134,.709),
                 (front-4.583,0,z-.418,1.046,.695),(tail+1.24,0,.769,.818,.522)],skin,.73,True)
        fairing([(front+.035,0,z,.931,.412),(front-.131,0,z,.975,.478)],4,.72)
    if key=='WZ7':
        fairing([(6.74,0,-.16,.53,.43),(5.53,0,-.39,.91,.784),(4.92,0,-.32,.59,.52)],dark)
    for s in sides:
        for i in range(12):
            x=span*(.13-.024*i)
            tube((x,s*.43,height+.601),(x-.136,s*.841,height+.473),.047,seam,8)
        if key=='WZ7':
            airfoil([(1.12,-8.56,-10.19,2.82,.21),(6.43,-7.43,-8.61,2.19,.149),
                     (14.73,-5.43,-6.44,1.26,.112)],s,False)
        if key in ('WZ7','WZ8'):
            y,rise=(1.46,3.61) if key=='WZ7' else (4.74,2.675)
            x=-9.08 if key=='WZ7' else -7.94
            outline=[(x+2.048,y*s,.52),(x-.06,(y+.67)*s,rise),
                     (x-1.351,(y+.72)*s,rise+.039),(x-1.07,y*s,.51)]
            slab(outline,(0,.128*s,0),dark)
            frame(outline[:3],.049,light)
    offset=tails[key][1]
    for y in (-offset,offset) if offset else (0,):
        exhaust(y,1.016 if key=='WZ7' else .62,
                {'J36':.944,'JXDS':1.078,'WZ8':.461,'WZ7':.742,'GJ11':.622}[key])


def model():
    spine()
    for s in sides:
        airfoil(wings[key],s)
    if key=='J36':
        exhaust(0,.977,.889)


def legs():
    nose,main,track,r,m=gearsets[key]
    for s in sides:
        h=floor+r
        tire(nose,s*.193,h,r,.273)
        link((nose+.183,s*.084,h+.634),(nose,s*.046,h),.067)
        tire(main,s*track,floor+m,m,.449)
        top=Vector((main+.61,s*track*.596,.293))
        foot=Vector((main,s*(track-.28),floor+m))
        tube(foot,(main,s*track,floor+m),.132,6)
        link(top,foot,.143)
        link((main-1.22,top.y,top.z),top.lerp(foot,.61),.076)
        link((main+1.55,top.y,top.z),top.lerp(foot,.416),.068)
        frame([top.lerp(foot,.51),foot+Vector((.33,0,.45)),foot],.053,6)
        y=top.y+s*.31
        slab([(main-1.16,y,.273),(main+1.18,y,.27),(main+1.03,y+s*.48,-1.247),
              (main-.56,y+s*.48,-1.642),(main-1.18,y+s*.48,-1.22)],(0,s*.065,0),skin)
    link((nose+.34,0,.184),(nose+.162,0,floor+r+.58),.123)
    link((nose-1.27,0,.14),(nose+.227,0,floor+r+1.32),.084)
    slab([(nose-.92,.341,.31),(nose+.66,.341,.29),(nose+.532,.61,-1.33),
          (nose-1.098,.61,-1.157)],(0,.087,0),light)


sides=(-1,1)
if __name__ == '__main__':
    for key in sys.argv[sys.argv.index('--')+1:] or wings:
        row_art,_=library(key)
        _,lead,back,_,_=wings[key][-1]
        scene.export(key,model,(*tails[key],(lead+back)/2,wings[key][-1][0]))
        nose,_,_,r,_=gearsets[key]
        scene.export('LG'+key,legs,axle=(nose,0,floor+r))
        scene.preview(key,'LG'+key,cam[key])
