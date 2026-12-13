"""Blender 4.5 original game art for the last CHI ground placeholders.
Run in background with -- <key> --bridge. All dimensions are illustration units.
"""
from pathlib import Path
from math import pi, sin, cos
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from vehicle_art import key, pivot, plate, disk, bind, sidewall, rod, rail, export
from prepare_carriers import sides, label, panel, slats, whip, hatch, lightbar, tail_lamps
from prepare_support import optic, turntable, glass, vents, locker, tower, lower
import prepare_cargo as cab


armored = {
    'HQ17': (8.90,3.78,4.87,.963,(5.67,3.43,1.13,-1.13,-3.43,-5.67),-.88),
    'HQ7B': (8.23,3.29,5.26,1.34,(5.23,-.51,-5.39),-1.66),
    'PGZ04': (8.55,3.64,4.26,.934,(5.48,3.26,1.086,-1.086,-3.26,-5.48),-1.19)
}
# Roofline, overhang, bogie spacing and body trim differ even for related cards.
trucks = {
    'HQ9B': ('SX2300',13.87,3.46,7.76,1.63,(10.51,6.47,-6.53,-10.61),8.16,-6.43),
    'HQ9': ('SX2190',13.19,3.34,7.58,1.53,(9.88,6.06,-6.15,-9.94),7.69,-6.18),
    'HQ16B': ('SX2190',11.84,3.21,7.48,1.51,(8.39,-4.95,-8.61),6.20,-5.77),
    'HQ16A': ('EQ2102',11.22,3.17,7.26,1.46,(8.02,-4.37,-8.04),5.83,-5.27),
    'HQ16FE': ('MV3',12.47,3.26,7.64,1.52,(8.86,-5.24,-9.06),5.25,-6.04),
    'S400C': ('EQ2102',14.65,3.55,7.07,1.69,(10.63,6.54,-6.33,-10.51),8.84,-6.29),
    'S300C': ('MV3',14.03,3.47,7.02,1.62,(10.29,6.28,-6.42,-10.54),7.18,-6.95),
    'HQ6A': ('EQ2102',9.88,3.03,7.41,1.42,(6.42,-3.29,-6.69),4.68,-4.72),
    'HQ12': ('SX2300',13.41,3.26,7.29,1.54,(9.51,5.79,-5.89,-9.84),7.76,-4.23),
    'DF17': ('SX2300',17.12,3.47,6.43,1.43,(13.38,9.73,-5.14,-9.23,-13.32),11.02,-7.58),
    'CJ1K': ('SX2190',16.38,3.34,6.85,1.56,(12.64,8.74,-4.64,-8.49,-12.27),10.20,-7.19),
    'EWV': ('MSLOG',8.74,2.83,5.95,1.24,(5.85,-3.19,-6.03),-.23,-4.71)
}


def frame():
    base=cab.configure(family,(L,-L,W,R,axles,rear,H,None))
    cab.chassis()
    if key=='S400C':
        split_cab()
    else:
        cab.cab()
        cab.fascia()
    z=cab.bed
    span=L+rear
    mid=(rear-L)/2
    plate(mid,0,z-.14,span,W*2,.35,0,.119)
    for i in range(int(span/.52)):
        plate(rear-.28-i*.52,0,z+.052,.12,W*2-.33,.069,1)
    for s in sides:
        y=s*(W+.025)
        plate(mid,y,z-.17,span,.131,.317,1)
        for j in range(16):
            disk(rear-.44-j*(span-.88)/15,y+s*.087,z-.167,.054,.067,1,6,8)
        # Side steps, tail lights, tow loops and side marker repeaters.
        a=rear-1.15
        for u in sides:
            rail([(a+u*.57,y,1.08),(a+u*.57,y,z+.49),(a+u*.57,y-s*.32,z+.49)],.059,5)
        for j in range(4):
            disk(a,y,1.18+j*(z-1.27)/3,.051,1.21,0,6)
        tail_lamps(-L-.12,s*(W-.638),z-.476)
        rail([(-L,y-s*.71,z-.37),(-L-.42,y-s*.71,z-.73),(-L-.41,y-s*.99,z-.74),(-L,y-s*.99,z-.37)],.082,6)
        for x in [rear-2.04,mid,-L+.33]:
            plate(x,y+s*.099,z-.157,.248,.059,.136,10)
        if key!='EWV':
            for x in [-L+.53,axles[-2]-1.99 if len(axles)>3 else rear-2.34]:
                disk(x,y-s*.41,2.357,.177,2.11,2,6)
                disk(x,y-s*.41,2.756,.289,1.33,2,0)
                disk(x,y-s*.41,1.374,.424,.145,2,1)
                for j in range(4):
                    disk(x,y-s*.41,2.23+.239*j,.303,.056,2,5)
    if key=='EWV':
        van(z)
    else:
        size={'HQ9B':3.36,'HQ9':2.78,'HQ16A':1.88,'HQ16B':2.64,'HQ16FE':1.76,
              'S300C':2.25,'S400C':3.01,'HQ6A':3.65,'HQ12':2.72,'CJ1K':2.03,'DF17':1.73}[key]
        q=rear-size*.5-.11
        tall=H-z-.312
        plate(q,0,z+tall*.5,size,2*W-.612,tall,0,.212,.093)
        slats(q,0,z+tall+.01,size-.26,W,9)
        for s in sides:
            y=s*(W-.321)
            vents(q,y,z+tall*.77,size-.22,tall*.323,int(size*3)+1)
            locker(q,y,z+tall*.296,size-.14,tall*.506)
            if key in ('HQ9B','S400C','HQ16B','CJ1K'):
                lightbar(cab.nose-.33,s*(W-.989),H+.55)
                rail([(q-.51,y,z+tall-.13),(q-.51,y,z+tall+.37),
                      (q+.51,y,z+tall+.37),(q+.51,y,z+tall-.13)],.058,6)
        whip(q,W-.81,z+tall,2.15)
        if key in ('HQ9B','HQ16B','HQ12'):
            disk(q,-W+.97,z+tall+.33,.65,.61,2,1,24)
            disk(q,-W+.97,z+tall+.69,.59,.124,2,15,24)
        if key in ('S400C','S300C'):
            for s in sides:
                plate(L-.37,s*1.24,H+.28,.29,1.83,.091,1)
            if key=='S300C':
                plate(L-.24,0,H-1.44,.74,.81,2.87,1,.118)
            vents(q,-W+.34,z+tall*.721,size-.24,tall*.327,13)
        if key=='HQ16FE':
            optic(q,0,z+tall,.61)
        if key=='HQ9B':
            for s in sides:
                y=s*(W-.187)
                disk(q,y,H-1.493,1.481,.71,1,4,36)
                for i in range(26):
                    a=i*pi/13
                    disk(q+1.394*cos(a),y,H-1.493+1.394*sin(a),.165,.773,1,4,8)
                for r,c in [(.92,1),(.72,5),(.56,14),(.24,6)]:
                    disk(q,y+s*(.617-.236*r),H-1.493,r,.137,1,c,24)
        if key in ('CJ1K','S300C','HQ16FE','DF17','HQ9'):
            for s in sides:
                a=rear-size-3.11
                plate(a,s*2.384,z+.568,4.606,1.612,1.088,0,.093)
                for j in range(3):
                    locker(a+1.511*(j-1),s*3.188,z+.583,1.451,.892)
                rail([(a-2.24,s*3.12,z+1.12),(a-2.24,s*3.12,z+1.52),
                      (a+2.24,s*3.12,z+1.52),(a+2.24,s*3.12,z+1.12)],.052,1)
    cab.finish_chassis()
    return base,z+.11


def split_cab():
    q=(rear+L)*.5
    plate(q,0,3.45,L-rear,W*2,.89,1,.201)
    plate(L,0,2.88,.57,6.94,.689,0,.135)
    for s in sides:
        y=s*2.061
        plate(q,y,4.587,L-rear,2.842,1.66,0,.211)
        plate(q-.31,y,6.108,L-rear-.63,2.832,1.67,0,.22,.2)
        plate(q-.458,y,H,L-rear-.67,2.773,.245,14,.156)
        glass(L-.759,y,6.173,2.171,1.213)
        lightbar(L+.072,y,4.211)
        for j in range(2):
            plate(q+.98-1.81*j,s*3.394,6.164,1.693,.119,1.14,1,.032)
            plate(q+.98-1.81*j,s*3.463,6.164,1.536,.071,.973,7,.025)
        label(s,q,3.493,4.682,.419)
        rail([(q+1.29,s*3.414,5.49),(q+2.39,s*4.23,6.31),
              (q+2.37,s*4.23,6.82)],.052,5)
        plate(q+2.39,s*4.23,6.267,.13,.459,.789,3,.037)
    vents(q, .61,4.36,3.86,.798,13)
    for j in range(8):
        plate(L-.04,0,3.927+j*.128,.218,1.217,.069,4)


def van(z):
    q=-4.51
    plate(q,0,z+1.82,8.09,5.45,3.61,0,.183,.056)
    plate(q,0,z+3.68,8.23,5.59,.22,1,.124)
    for s in sides:
        y=s*2.735
        for j in range(4):
            x=q+(j-1.5)*1.94
            locker(x,y,z+.811,1.81,1.37)
            if j<2:
                vents(x,y,z+2.42,1.767,1.44,10)
            else:
                plate(x,y,z+2.45,1.841,.147,1.373,1,.033)
                plate(x,y+s*.084,z+2.45,1.679,.059,1.231,0)
                label(s,x,2.86,z+2.45,.285)
        rail([(q+3.73,y,z+3.57),(q+3.73,y,z+4.22),
              (q-3.71,y,z+4.22),(q-3.71,y,z+3.57)],.059,5)
        for i in range(6):
            x=q-3.2+1.28*i
            rod((x,y,z+3.68),(x,y,z+4.22),.047,6)
            whip(x,s*2.26,z+3.766,2.24+.481*(i%3))
        panel(q-2.36,s*1.25,z+3.81,2.47,1.87)
    for u in [-.53,.53]:
        rod((-8.82,u,z-.52),(-8.82,u,z+4.07),.058,5)
    for i in range(9):
        disk(-8.82,0,z-.34+i*.524,.048,1.12,1,6)
    for i in range(4):
        disk(-2.26,0,z+4.03+.45*i,.79-.13*i,.52,2,1 if i%2 else 14,24)
    tower(q+.46,0,z+3.81,1.94,3.71,1.37)


def rotator():
    turn=pivot('Tourelle_01',(x,0,z),base)
    turntable(x,z,1.79)
    if key in armored:
        r={'PGZ04':2.18,'HQ17':2.49,'HQ7B':1.52}[key]
        h=z+{'PGZ04':1.83,'HQ17':2.33,'HQ7B':2.18}[key]
        plate(x,0,z+.817,r*2.51,r*2.12,1.19,0,.494,.17)
        plate(x-.28,0,h-.07,r*1.91,r*1.63,(h-z)*.884,0,.336,.17)
        for s in sides:
            locker(x-.17,s*(r-.019),z+.931,r*1.416,.737)
            vents(x-.97,s*(r*.761),h+.39,r*.79,.672,9)
            disk(x,s*(r+.05),h,.619,.419,1,1,24)
            optic(x+r*.54,s*.863,h+.42,.41)
        hatch(x-.56,.12,h+.834,.525)
        if key=='HQ17':
            plate(x+2.03,0,h+.43,.78,4.09,2.39,1,.19)
            plate(x+2.414,0,h+.43,.063,3.787,2.084,14)
            for s in sides:
                for j in range(4):
                    panel(x-1.49+j*.812,s*1.548,h+.968,.753,.717)
        if key!='HQ7B':
            bind(turn)
            axis=pivot('radar',(x-1.672,0,h+.733),turn)
            tower(x-1.672,0,h+.733,1.73,4.77 if key=='HQ17' else 2.84,1.73 if key=='HQ17' else 1.21)
            bind(axis)
            return turn,h
    else:
        h=z+{'HQ9B':3.94,'HQ9':3.62,'HQ16B':3.48,'HQ16A':3.21,'HQ16FE':3.66,
             'S400C':3.78,'S300C':3.84,'HQ6A':3.71,'HQ12':4.58,'DF17':3.94,'CJ1K':4.31}[key]
        plate(x,0,z+.64,4.57,4.95,.645,0,.221)
        for s in sides:
            y=s*2.67
            sidewall(y,.291,[(x-2.39,z+.54),(x-.523,h+.43),(x+.48,h+.43),(x+2.25,z+.54)],1)
            for j in range(3):
                disk(x,y+s*(.116+j*.112),h,.53-.124*j,.173,1,[0,5,14][j],24)
            for j in range(10):
                a=pi*j/5
                disk(x+.329*cos(a),y+s*.344,h+.329*sin(a),.047,.107,1,6,8)
            rod((x+3.52,y-.17*s,z+.29),(x+.34,y-.17*s,h-.12),.129,6)
            rod((x+3.52,y-.17*s,z+.29),(x+1.812,y-.17*s,(h+z)*.5),.212,1)
    bind(turn)
    return turn,h


def canisters(length,r,cols,rows,style):
    # Separate colour bands, end caps, cradles and repeated panel fasteners.
    mid=-L+.537+length*.5
    for i in range(cols):
        y=(i-(cols-1)*.5)*r*2.184
        for j in range(rows):
            q=h+(j-(rows-1)*.5)*r*2.196
            disk(mid,y,q,r,length,0,14 if style in (2,4) else 0,32)
            for u in (-.451,-.394,-.21,.056,.283,.422,.471):
                disk(mid+length*u,y,q,r*1.067,.147 if u<0 else .094,0,1 if style%2 else 15,24)
            for s in sides:
                xx=mid+length*s/2
                for a,k,c in [(.04,1.036,1),(.12,.917,0),(.171,.712,10 if style==3 else 14)]:
                    disk(xx+s*a,y,q,r*k,.098,0,c,24)
                for u in range(10):
                    t=pi*u/5
                    disk(xx+s*.183,y+r*.813*cos(t),q+r*.813*sin(t),.037,.056,0,6,6)
                plate(mid,y+s*r*.984,q,length*.74,.104,.127,0)
    for u in [-.394,.056,.422]:
        a=mid+length*u
        for s in sides:
            plate(a,s*(r*cols*1.098),h,.207,.13,2.19*r*rows,1)
            plate(a,0,h+s*r*rows*1.093,.207,2.26*r*cols,.125,1)
    for s in sides:
        for j in range(style+1):
            a=mid+length*(.216-.09*j)
            plate(a,s*r*cols*1.114,h,.927,.176,.667,1,.064)
            plate(a,s*(r*cols*1.114+.092),h,.729,.057,.501,0)
    return mid+length*.5


def rack():
    # Empty rails are intentional. The engine's carriage draws the contents.
    count=2 if key=='HQ6A' else 4
    length=7.34 if count==2 else 13.87
    mid=x+.36
    plate(x,0,h-.81,3.54,5.43,.511,1,.127)
    for i in range(count):
        y=(i-(count-1)*.5)*(2.68 if count==2 else 1.52)
        for s in sides:
            plate(mid,y+s*.287,h-.461,length,.113,.28,1)
            plate(mid,y+s*.287,h-.305,length,.157,.078,0)
        for j in range(13):
            a=mid+length*(j-6)/13
            plate(a,y,h-.543,.122,.719,.152,6)
        for u in (-.407,-.177,.182,.384):
            plate(mid+u*length,y,h-.624,.28,1.034,.172,14)
        pivot('AA_1_'+str(i+1),(mid,y,h+.14),geo)
    for s in sides:
        rail([(mid-length*.47,s*2.73,h-.75),(x,s*2.73,h-1.22),
              (mid+length*.46,s*2.73,h-.75)],.094,5)
    return mid+length*.5


def twin():
    for s in sides:
        y=s*2.449
        plate(x,y,h,3.87,.789,1.26,0,.133)
        for v in sides:
            q=h+.36*v
            disk(x+3.758,y,q,.119,6.09,0,5,20)
            for i in range(7):
                disk(x+1.92+.247*i,y,q,.173,.151,0,1,16)
            disk(x+6.598,y,q,.176,.704,0,3)
            disk(x+6.941,y,q,.113,.066,0,4)
        vents(x-.359,y+s*.409,h,2.437,.834,13)
    bind(geo)
    t=pivot('Tourelle_02',(x,0,h+.44),turn)
    plate(x-.682,0,h+.49,.471,5.84,.397,1,.093)
    bind(t)
    p=pivot('Axe_Canon_02',(x,0,h+.94),t)
    part=pivot('Canon_02',(x,0,h+.94),p)
    from prepare_support import pod
    for i,s in enumerate(sides):
        pod(x-.458,2.619*s,h+1.257,5.632,1.372,1.254,2,2)
        pivot('Fx_Tourelle2_Tir_0'+str(i+1),(x+2.38,2.619*s,h+1.257),part)
    bind(part)
    return x+6.97


if key in armored:
    L,W,H,R,axles,x=armored[key]
    base,z=lower(armored[key])
else:
    family,L,W,H,R,axles,rear,x=trucks[key]
    base,z=frame()
if key=='EWV':
    export(L+.92,H+4.28)
else:
    turn,h=rotator()
    tilt=pivot('Axe_Canon_01',(x,0,h),turn)
    geo=pivot('Canon_01',(x,0,h),tilt)
    if key in ('HQ6A','HQ12'):
        end=rack()
    elif key=='PGZ04':
        end=twin()
    elif key in ('HQ17','HQ7B'):
        from prepare_support import pod
        for s in sides:
            if key=='HQ7B':
                pod(x,s*2.294,h,5.936,1.979,2.166,1,2)
            else:
                pod(x-.596,s*2.597,h+.27,4.887,1.117,2.51,1,4)
        end=x+2.96
    elif key in ('DF17','CJ1K'):
        from prepare_support import pod
        span=25.47 if key=='DF17' else 23.827
        mid=-L+.58+span*.5
        if key=='DF17':
            plate(mid,0,h,span,4.137,3.96,0,.503,.492)
            sidewall(0,3.122,[(mid-12,h+1.76),(mid-8,h+2.437),
                                  (mid+3,h+2.437),(mid+12,h+1.76)],14)
            for s in sides:
                for j in range(11):
                    a=mid-11.53+j*2.284
                    locker(a,s*1.99,h-.21,2.17,2.26)
                    plate(a,s*2.05,h-1.513,.19,.17,.56,1)
                rail([(mid-12,s*2.073,h+.973),(mid+11.6,s*2.073,h+.973)],.089,6)
        else:
            for s in sides:
                pod(mid,s*1.35,h,span,2.546,2.576,1,1)
                for j in range(6):
                    vents(mid-9.56+j*3.341,s*2.648,h,2.23,1.245,11)
        end=mid+span*.5
    else:
        end=canisters(*{'HQ9B':(16.97,1.159,2,2,1),'HQ9':(16.17,1.067,2,2,2),
                         'S400C':(18.79,1.193,2,2,4),'S300C':(17.211,1.169,2,2,5),
                         'HQ16A':(13.82,.829,3,2,0),'HQ16B':(14.67,.837,3,2,3),
                         'HQ16FE':(15.517,.674,4,2,1)}[key])
    for i,s in enumerate(sides,1):
        pivot('Fx_Tourelle1_Tir_0'+str(i),(end,s*(2.44 if key=='PGZ04' else 1.27),h),geo)
    if key!='PGZ04':
        bind(geo)
    export(L+1,h+(4.58 if key in armored else 2.64))
