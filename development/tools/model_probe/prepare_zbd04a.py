"""Blender -b -P prepare_zbd04a.py -- ZBD04A --bridge"""
import sys
from pathlib import Path
from math import cos, sin, pi
import numpy as np
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.argv.append('--woodland-hd')
from vehicle_art import sidewall, key, pivot, plate, disk, rod, rail, marking, bind, export, verts, faces, inks, livery
from prepare_carriers import hatch, whip, sides

assert key == 'ZBD04A'
kit = np.load(Path(__file__).resolve().parents[2]/'build/zbd04a/parts.npz')


def part(i, color):
    v = kit['v'+str(i)]
    f = kit['f'+str(i)]
    if i == 20:
        v = v.copy()
        v[:,0] += np.maximum(v[:,0]-.75,0)*.29
    faces.extend((f+len(verts)).tolist())
    verts.extend(v.tolist())
    inks.extend([color]*len(f))


def tie(x,y,z):
    rail([(x-.14,y,z),(x-.14,y,z+.14),(x+.14,y,z+.14),(x+.14,y,z)],.029,1)


base = pivot('Chassis',(0,0,0))
part(1,0)
bind(base)
for i in (0,2,3,4,5,6):
    part(i,4 if i in (0,4) else 5)
bind(pivot('Undercarriage',(0,0,0),base))
for side,s in [('G',1),('D',-1)]:
    for j in range(6):
        i = 7+j if s==1 else 18-j
        v = kit['v'+str(i)]
        x,y,z = (v.min(0)+v.max(0))/2
        elev = pivot('Roue_Elev_'+side+str(j+1),(x,y,z),base)
        wheel = pivot('Roue_'+side+str(j+1),(x,y,z),elev)
        part(i,4)
        disk(x,y+s*.403,z,.59,.06,1,14 if j not in (0,3) else 2,20)
        disk(x,y+s*.445,z,.42,.05,1,1,16)
        disk(x,y+s*.48,z,.204,.10,1,0,12)
        for a in range(6):
            disk(x+.30*cos(a*pi/3),y+s*.48,z+.30*sin(a*pi/3),.042,.041,1,6,6)
        bind(wheel)
    for node in ['Fx_Fumee_Chenille_','FX_Fumee_Roue_']:
        pivot(node+side+'1',(-6.25,s*3,.12),base)
    # Individually hinged skirt panels, anti-slip steps and fasteners.
    for j in range(8):
        x = 5.87-1.84*j
        top = 4.5-max(0,x-2.4)*.193
        plate(x,3.804*s,(top+2.95)/2,1.804,.065,top-2.95,0,.018)
        for k in sides:
            for z in [top-.09,3.07]:
                disk(x+k*.766,s*3.852,z,.044,.043,1,1,6)
        plate(x,3.813*s,2.90,1.79,.091,.074,1)
        for k in sides:
            plate(x+k*.58,s*3.858,2.91,.16,.052,.116,6)
    # Scalloped flexible skirts and diagonal stiffeners above the road wheels.
    for j in range(6):
        x = 5.36-2.16*j
        sidewall(s*3.801,.086,[(x-1.08,2.06),(x-.52,2.31),(x,2.39),
            (x+.52,2.31),(x+1.08,2.06),(x+1.08,2.86),(x-1.08,2.86)],0)
        for q in (-.44,.36):
            rod((x+q-.15,3.851*s,2.74),(x+q+.19,3.851*s,2.44),.028,1,6)
    marking(s,2.27,3.85,3.71,1.14,1.05,'star')
    for j,ch in enumerate('TJ'+livery['number']):
        marking(s,-1.46-s*(j-2)*.479,3.85,3.71,.484,.89,ch)
    for x in (-7.36,-5.75,-.52,2.9):
        tie(x,3.39*s,4.61)
    # Rear access, lifting hinges, tail lights.
    for j in (-1,1):
        disk(-8.41,s*1.63,2.66+j*.83,.09,.33,2,1,8)
    plate(-8.4,s*2.82,3.29,.23,.79,.41,1,.055)
    plate(-8.532,s*2.82,3.29,.043,.52,.21,10)
    for z in (2.17,2.73,3.29):
        rail([(-8.39,s*2.07,z),(-8.68,s*2.07,z),(-8.68,s*2.54,z),(-8.39,s*2.54,z)],.038,1)
    # Guarded headlamps on the sloping bow.
    plate(7.09,s*3.21,3.84,.54,.60,.18,1,.08)
    disk(7.24,s*3.21,4.01,.174,.342,0,3)
    disk(7.423,s*3.21,4.01,.138,.032,0,9)
    for x in (7.03,7.39):
        rail([(x,s*2.96,3.83),(x,s*2.96,4.25),(x,s*3.46,4.25),(x,s*3.46,3.83)],.027,1)
plate(-8.45,0,2.98,.18,3.14,2.73,1,.078)
plate(-8.56,0,2.98,.09,2.94,2.54,0,.038)
plate(-8.634,0,3.61,.07,1.03,.37,3)
plate(-8.68,0,3.65,.04,.84,.17,7)
# Driver periscopes and engine bay louvres.
for j in range(3):
    plate(3.12,1.99+j*.36,4.65,.3,.32,.29,1,.04)
    plate(3.28,1.99+j*.36,4.692,.042,.26,.113,7)
for x,y,l,w,n in ((1.35,-2.75,3.02,1.12,16),(2.30,-.56,1.09,2.33,8)):
    plate(x,y,4.705,l,w,.047,4)
    for j in range(n):
        plate(x+l*((j+.5)/n-.5),y,4.765,l*.51/n,w,.08,1)
for name,p in {'Fx_Stress_01':(7,0,4),'Fx_Stress_02':(-7,0,4),'Fx_Incendie':(0,0,4.6),'Fx_Moteur':(2,-2,4.6)}.items():
    pivot(name,p,base)
bind(pivot('Hull_Trim',(0,0,0),base))

turn = pivot('Tourelle_01',(-2.02,0,4.6),base)
part(19,0)
bind(turn)
# The fine welded wire cage contains most of the original CAD triangles.
obj = bpy.data.objects['Tourelle_01_geometry']
bpy.context.view_layer.objects.active = obj
mod = obj.modifiers.new('Cage','DECIMATE')
mod.ratio = .32
bpy.ops.object.modifier_apply(modifier=mod.name)
for s in sides:
    hatch(-2.98,1.03*s,5.74,.66)
    whip(-3.95,1.41*s,5.71,3.34 if s==1 else 2.71)
    # Three outward-facing launch tubes on each cheek.
    for j in range(3):
        x,y = -.51-j*.39,s*(1.32+j*.34)
        a,b = (x,y,5.08),(x+.44,y+.33*s,5.62)
        rod(a,b,.148,1,10)
        rod(b,(b[0]+.043,b[1]+.033*s,b[2]+.054),.14,4,10)
        rod((x-.15,y-.27*s,5.13),a,.146,0)
    # Two-level basket rails at the rear of the turret.
    for z in (5.03,5.34,5.68):
        rail([(-4.11,s*1.82,z),(-4.84,s*1.7,z),(-5.23,s*1.27,z),(-5.23,0,z)],.035,1)
    for x,y in [(-4.84,1.7),(-5.23,1.27),(-5.23,.52)]:
        rod((x,y*s,5.),(x,y*s,5.7),.036,1)
for s,h in [(1,.41),(-1,.66)]:
    plate(-1.86,s*.89,5.74+h/2,.67,.74,h,0,.07)
    plate(-1.505,s*.89,5.75+h*.57,.063,.59,h*.64,4)
    plate(-1.46,s*.89,5.75+h*.57,.034,.456,h*.38,7)
    plate(-1.77,s*.89,5.74+h,.893,.811,.066,1,.03)
bind(pivot('Turret_Trim',(-2.02,0,4.6),turn))
axis = pivot('Axe_Canon_01',(-.48,0,5.305),turn)
gun = pivot('Canon_01',(-.48,0,5.305),axis)
part(20,0)
disk(7.48,.201,5.305,.131,.028,0,4,18)
disk(5.46,-.205,5.305,.055,.04,0,4,12)
for j,y,length in [(1,.201,7.50),(2,-.205,5.49)]:
    pivot('Fx_Tourelle1_Tir_0'+str(j),(length,y,5.305),gun)
bind(gun)
export(9.6,6.5)
