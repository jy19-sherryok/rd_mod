"""Compose the supplied CHI print kits on the game's tracked vehicle skeleton.
Run collect_type100.py first, then Blender -b -P prepare_type100.py -- Z100[FS] --bridge.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv.append('--source-paint')
from vehicle_art import key, pivot, plate, disk, rod, marking, bind, export, verts, faces, inks
from prepare_carriers import configure, finish_chassis, sides, slats

parts = np.load(Path(__file__).resolve().parents[2]/'build/modeling/type100'/(key+'.npz'))
scv = key=='Z100FS'
base = configure((8.77,4.01,4.31,.982,(5.81,3.48,1.16,-1.16,-3.48,-5.81),-.2,'twin' if scv else 'low'))
import prepare_carriers as carrier


def wheel(x,y,z,r,s):
    for off,radius,width,c in [(0,r,.83,4),(.43,r*.88,.094,9),(.51,r*.61,.089,1),(.56,r*.28,.07,9)]:
        disk(x,y+s*off,z,radius,width,1,c,14)


carrier.wheel_disc=wheel
# Both kits already include a tapered underside. Only cap the central void.
plate(-1.05,0,1.24,11.36,4.81,.54,1,.26,.08)


def part(number, pos, scale, color=0, offset=False, skirt=False):
    i=str(number)
    v=parts['v'+i].copy()
    if offset:
        v+=parts['o'+i]
    if scv:
        v=v[:,[1,0,2]]*[-1,1,1]
    elif skirt:
        v=v[:,[0,2,1]]*[-1,1,1]
    else:
        v=v*[-1,-1,1]
    v=v*scale+pos
    if i not in ('6','404') and sum(len(face)-2 for face in faces)+len(parts['f'+i])>5300:
        parent=turn if 'turn' in globals() else base
        bind(pivot('Cladding_'+i,parent.matrix_world.translation,parent))
    f=parts['f'+i]+len(verts)
    verts.extend(v.tolist())
    faces.extend(f.tolist())
    inks.extend([4 if c==(5 if scv else 2) else color for c in parts['p'+i]])


from vehicle_art import sidewall, rail
from prepare_carriers import panel

# The printed kits contain optional overlay skins. Use one exterior surface;
# overlay geometry otherwise intersects the star and the white unit number.
if scv:
    for n in (338,2):
        part(n,(0,0,2.79),(.058,.06,.058),offset=True)
    for n in (121,184,195,240,244):
        part(n,(7.94,0,2.5),.059,offset=True)
    for n in (221,166,230):
        part(n,(-8.65,0,2.75),.059,offset=True)
    plate(-8.54,0,2.67,.25,4.05,2.99,1,.07)
    for s in sides:
        for n in (281,304):
            part(n,(0,s*4.50,2.79),(.058,.052*s,.051),offset=True)
    disk(-.46,0,4.48,1.91,.39,2,3,36)
else:
    part(131,(0,0,2.6),(.079,.092,.07))
    part(59,(-1.96,0,3.22),(.079,.092,.071))
    part(52,(6.08,0,3.8),(.079,.092,.071))
    part(50,(-6.95,0,4.15),(.079,.092,.071))
    part(56,(-.73,0,4.38),(.073,.073,.054),1)
    part(72,(-8.25,0,2.61),(.079,.092,.07))
    part(74,(6.48,0,2.2),(.079,.092,.07))
    part(67,(-8.67,0,3.44),(.079,.092,.07))
    for s in sides:
        part(78,(0,s*3.24,3.68),(.077,s*.066,.074))
        part(278,(.09,s*4.012,.59),(.08,s*.061,.074),skirt=True)
bind(pivot("Hull_Trim",(0,0,0),base))
for s in sides:
    sidewall(s*3.51,1.31,[(-8.45,2.42),(7.34,2.38),(8.64,3.18),
             (8.64,3.58),(3.9,4.31),(-8.45,4.31)],0)
    sidewall(s*4.18,.32,[(-8.33,2.05),(-7.56,1.49),(6.96,1.49),(8.55,3.14),
             (8.55,3.51),(3.78,4.28),(-8.32,4.28)],1)
    # Scalloped skirt at the bottom, individual doors on top of it.
    for i in range(7):
        a=6.89-1.985*i
        sidewall(s*4.23,.13,[(a-1.97,1.59),(a-1.77,1.08),(a-.25,1.08),
                              (a,1.59),(a,2.29),(a-1.97,2.29)],0)
    for i in range(8):
        a=7.19-1.923*i
        bottom=max(1.71,a-5.04)
        z1=min(4.27,4.87-.155*a)
        sidewall(s*4.352,.103,[(a-1.87,1.71),(a-.44,1.71),(a,bottom+.46),
                                 (a,z1),(a-1.87,min(4.27,z1+.29))],0)
        for q in (.18,1.61):
            plate(a-q,s*4.414,z1-.19,.14,.054,.21,1,.01)
        if i not in (1,2,3):
            plate(a-.93,s*4.416,2.13,.29,.032,.12,3)
    marking(s,4.47,4.427,3.23,1.04,.96,'star')
    for j,ch in enumerate('LZ162' if scv else 'LZ161'):
        marking(s,2.54-s*(j-2)*.394,4.429,3.24,.4,.78,ch)
    # Corner lamps, recessed grilles and deck handles.
    plate(8.48,s*3.27,3.24,.41,1.13,.68,0,.09)
    plate(8.697,s*3.27,3.26,.052,.71,.29,7)
    plate(8.729,s*3.33,3.26,.031,.46,.181,15)
    for j in range(3):
        plate(8.58,s*4.04,3.13+j*.14,.086,.44,.078,4)
    for j in range(2):
        plate(8.717,s*(.56+j*1.04),3.39,.085,.42,.147,7,.025)
    for a,b,z in [(6.03,3.31,4.06),(3.74,3.19,4.32)]:
        rail([(a-.29,s*b,z-.21),(a-.29,s*b,z+.09),
              (a+.29,s*b,z+.09),(a+.29,s*b,z-.26)],.047,1)
    plate(-8.53,s*3.47,3.03,.39,.81,.52,1,.08)
    plate(-8.74,s*3.47,3.06,.06,.53,.26,8)
    if scv:
        plate(-6.38,s*4.421,3.55,3.54,.064,1.09,4)
        for i in range(6):
            plate(-6.38,s*4.47,3.05+.19*i,3.58,.063,.075,0)
        for i in range(6):
            plate(-8.12+i*.69,s*4.48,3.54,.054,.069,1.02,1)
    slats(-6.98,s*1.78,4.38 if scv else 4.29,2.27,1.74,9)
    start=len(verts)
    panel(3.52,s*1.25,4.35,1.28,1.53,0)
    plate(3.99,s*1.25,4.52,.27,.73,.18,1,.04)
    plate(4.13,s*1.25,4.533,.025,.57,.095,7)
    if scv:
        # The forward deck on part 338 steps down at the rear of the
        # hatches, then falls 1:8. Seat the whole assembly on that slope.
        for i in range(start,len(verts)):
            a,b,c=verts[i]
            a+=.57
            verts[i]=(a,b,c-4.35+3.77-.125*(a-4.09))
    else:
        part(61,(5.7,s*3.13,3.91),(.078,s*.083,.068))
# finish_chassis binds these faces directly to the Chassis root. Draining
# the buffer to a child here leaves the showroom without root bounds.
assert faces and verts
finish_chassis()
assert any(o.type=='MESH' and len(o.data.polygons) for o in base.children)
x=-.46 if scv else -.73
z=4.6
turn=pivot('Tourelle_01',(x,0,z),base)
disk(x,0,z,1.84,.27,2,1,32)
if scv:
    station=(18,42,53,70,164)
    for k in parts.files:
        if k.startswith('n') and str(parts[k]).startswith('炮塔修改'):
            n=int(k[1:])
            if n not in (22,10,122,204,*station):
                part(n,(x+2.67,0,5.8),.059,1 if n in (26,164,53,42) else 0,offset=True)
    h=5.81
    top=7.03
else:
    # The broad roof is surrounded by two different handed inner and
    # outer cheek panels. The small raised module belongs at the rear.
    # Kit steps 13–15. Use the common XY origin preserved in the
    # print files. Z is per print plate and must be set separately.
    def shell(n,cx,cy,cz,mirror=1):
        part(n,(x+(2534-cx)*.074,(5467.3-cy)*.071,cz),(.074,.071*mirror,.072))
    shell(4,2559,5467.3,5.63)
    shell(10,2559,5467.3,6.73)
    for s in sides:
        shell(29 if s<0 else 2,2547.1 if s<0 else 2546.8,5467.3-s*17.1,5.75)
        shell(6 if s<0 else 8,2548.3,5467.3-s*33.2,5.63)
        shell(41,2548.7,5467.3-s*42,5.53,s)
        plate(x-3.29,s*1.67,6.8,.59,.59,.65,0,.06)
        for j in [-1,1]:
            for m in [-1,1]:
                disk(x-3.27,s*1.67+.14*j,7.15+m*.145,.117,.98,0,1,10)
                disk(x-2.767,s*1.67+.14*j,7.15+m*.145,.096,.043,0,6,10)
    shell(43,2618.3,5467.1,5.73)
    h=5.47
    top=6.6
if scv:
    for s in sides:
        for a in (-1.45,1.04):
            plate(x+a,s*2.91,6.04,.27,1.83,.29,1,.06)
            plate(x+a,s*3.82,6.18,.17,.11,.48,1,.035)
        plate(x-.22,s*3.16,6.16,3.84,.68,.21,1,.064)
        for j in range(2):
            y=s*(3.07+j*.62)
            plate(x-.22,y,6.23,3.85,.23,.21,3)
            pivot('AA_1_'+str(1+2*j+(s>0)),(x-.22,y,6.56),turn)
bind(turn)
axis=pivot('Axe_Canon_01',(x,0,h),turn)
geo=pivot('Canon_01',(x,0,h),axis)
if scv:
    part(10,(x+2.06,0,h),.059)
    part(6,(x+5.97,0,h),.059)
    reach=8.86
else:
    plate(x+2.35,0,h,2.29,1.28,.99,1,.16,.064)
    part(48,(x+8.58,0,h+.066),(.078,.074,.074))
    reach=14.14
    disk(x+reach,0,h+.315,.158,.32,0,4,16)
for i in (1,2):
    pivot('Fx_Tourelle1_Tir_0'+str(i),(x+reach,0,h),geo)
bind(geo)
u,v,t=(-2.01,0,6.61) if scv else (x-2.76,0,7.18)
secondary=pivot('Tourelle_02',(u,v,t),turn)
disk(u,v,t-.18,.394,.51,2,1,18)
if scv:
    for n in station:
        part(n,(x+2.67,0,5.8),.059,1 if n in (42,53,164) else 0,offset=True)
else:
    disk(u,v,t-.49,.58,.46,2,0,20)
    for side in sides:
        plate(u,v+.42*side,t+.36,.81,.17,1.12,0,.04)
    plate(u-.11,v-.71,t+.39,.94,.51,.87,0,.07)
    plate(u+.38,v-.71,t+.39,.053,.37,.53,7)
    plate(u+.36,v,t+.24,.58,.78,.66,1,.084)
    disk(u+.657,v-.16,t+.29,.175,.07,0,7)
    disk(u+.657,v+.19,t+.29,.096,.07,0,4)
bind(secondary)
lift=.46 if scv else .95
tilt=pivot('Axe_Canon_02',(u,v,t+lift),secondary)
tip=pivot('Canon_02',(u,v,t+lift),tilt)
if scv:
    part(404,(u+1.26,v,t+lift),.059,1)
else:
    plate(u+.22,v,t+lift,1.78,.47,.36,1,.043)
    plate(u+1.32,v,t+lift,.76,.33,.29,0,.032)
    for j in range(4):
        plate(u+.71+j*.207,v-.242,t+lift,.082,.035,.16,4)
    disk(u+1.96,v,t+lift,.091,.77,0,4,12)
pivot('Fx_Tourelle2_Tir_01',(u+2.36,v,t+lift),tip)
bind(tip)
export(10.29,top+1)
