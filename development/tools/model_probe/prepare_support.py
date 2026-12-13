"""Original CHI support fleet. Blender 4.5: -- <livery key> --bridge.

Coordinates are stylised game art units. Fixed cargo and closed boxes only.
All primary axes share the same import convention as prepare_armor.py.
"""
from pathlib import Path
import sys
from math import cos, sin, pi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vehicle_art import key, pivot, plate, loft, sidewall, rail, rod, bind, export, disk
from prepare_carriers import (sides, label, panel, slats, whip, hatch, basket, bundle,
                              rear_door, lightbar, tail_lamps)
import prepare_carriers as body
import prepare_cargo as truck

# Half-length and width, roof, wheel radius, wheel centres and position of turntable.
fleet = {
    'AFT10': (8.63,3.76,4.62,.923,(5.52,3.38,1.15,-1.09,-3.33,-5.49),-1.05),
    'AFT09': (6.97,3.02,4.89,1.31,(4.12,-4.21),-1.83),
    'AFT8': (7.26,3.21,4.39,.855,(4.33,2.19,.06,-2.04,-4.19),-1.49),
    'MSAT': (6.94,2.79,5.52,1.31,(4.67,-4.59),-.83),
    'HQ17A': (10.77,3.51,5.58,1.52,(7.16,-3.99,-7.72),-.72),
    'PGZ09': (8.82,3.78,4.31,.973,(5.67,3.44,1.15,-1.13,-3.36,-5.62),-.63),
    'PLL05': (7.92,3.25,5.47,1.38,(5.09,-.14,-4.92),-1.56),
    'PPZ10': (8.47,3.61,4.44,.914,(5.52,3.29,1.04,-1.16,-3.37,-5.56),-2.21),
    'PCP001': (5.93,2.57,3.37,1.17,(3.82,-3.86),-1.05),
    'PHZ89': (8.51,3.55,4.37,.962,(5.68,3.4,1.13,-1.13,-3.42,-5.71),-4.69),
    'CLAW': (4.95,2.69,2.95,.538,(2.65,1.32,0,-1.32,-2.65),-.38),
    'CH901': (7.83,3.43,4.05,.812,(4.82,2.93,.99,-.95,-2.9,-4.8),-1.73),
}

# Cab family, rear wall and overhangs are independent of the cargo fleet.
trucks = {
    'HQ11': ('SX2300',13.41,3.31,7.87,1.53,(9.93,5.88,-6.29,-10.11),7.25,-7.45),
    'PCL181': ('SX2190',11.72,3.18,7.68,1.52,(8.29,-4.58,-8.33),5.41,-7.23),
    'PCL161': ('EQ2102',9.08,3.04,7.12,1.42,(5.86,-5.57),2.49,-5.59),
    'PCL171': ('MSLOG',8.12,2.76,5.84,1.25,(5.57,-2.67,-5.62),-.38,-5.23),
    'PHL16': ('EQ2102',13.54,3.37,7.94,1.56,(9.51,5.69,-6.37,-10.24),6.92,-6.43),
    'PHL03': ('EQ2102',13.22,3.32,7.77,1.55,(9.62,5.79,-6.32,-10.02),6.65,-6.94),
    'PHL11': ('SX2190',10.14,3.12,7.63,1.48,(6.74,-3.37,-7.09),4.69,-4.34),
    'CJ100': ('SX2300',15.48,3.48,7.44,1.61,(11.29,7.22,-3.79,-7.81,-11.82),9.36,-5.98)
}


def glass(x,y,z,w,h):
    for u,c,d in [(0,1,0),(.065,4,.119),(.096,7,.207)]:
        plate(x+u,y,z,.123,w-d,h-d,c,.034)
    plate(x+.173,y,z+h*.5,.375,w+.14,.09,0,.036)
    rod((x+.185,y-w*.42,z-h*.41),(x+.185,y+w*.02,z-h*.25),.033,3)


def vents(x,y,z,l,h,n):
    s=1 if y>0 else -1
    plate(x,y,z,l,.113,h,1)
    plate(x,y+s*.064,z,l-.114,.07,h-.102,4)
    for i in range(n):
        plate(x+(i-(n-1)*.5)*(l-.23)/n,y+s*.134,z,.075,.112,h-.157,15)


def locker(x,y,z,l,h):
    s=1 if y>0 else -1
    plate(x,y,z,l,.075,h,3)
    plate(x,y+s*.045,z,l-.073,.053,h-.079,0)
    for k in sides:
        disk(x+k*l*.34,y+s*.078,z-h*.416,.052,.254,0,6,8)
    plate(x,y+s*.093,z+h*.23,.273,.075,.096,5)


def armor():
    body.chassis()
    if key=='MSAT':
        body.utility()
        slats(-4.74,0,H+.13,1.71,2.68,8)
        whip(-5.62,1.66,H+.16,2.22)
        return
    if key=='PCP001':
        buggy()
        return
    low=2.46 if body.tracked else R*2+.32
    nose=L-({'HQ17A':1.37,'HQ7B':1.66,'PLL05':2.24,'AFT09':2.17,'CLAW':.45}.get(key,3.26))
    rear=-L+.39
    # Sloped front and stepped side facets. Preserve daylight over the wheels.
    sidewall(0,W*1.29,[(rear+.56,1.33),(rear,low+.16),(L,low+.16),(L-1.33,1.33)],1)
    def ring(a,b,w,z,d):
        return [(a,-w+d,z),(a,w-d,z),(a-d,w,z),(b+d,w,z),
                (b,w-d,z),(b,-w+d,z),(b+d,-w,z),(a-d,-w,z)]
    loft([ring(L,rear,W,low,.51),ring(L-.26,rear,W,low+.29,.45),
          ring(nose,rear+.16,W-.341,H,.39)],0,14)
    plate((nose+rear+.16)/2,0,H+.034,nose-rear-.18,W*2-.73,.086,0,.39)
    if key=='CLAW':
        plate(L-.14,0,2.22,.31,3.23,1.17,1,.1)
        for j in range(19):
            plate(L+.028,(j-9)*.151,2.17,.056,.079,.852,4)
        for y in (-1.08,0,1.08):
            disk(L-.14,y,2.986,.35 if not y else .25,.534,0,1)
            disk(L+.15,y,2.986,.259 if not y else .174,.08,0,7)
        for s in sides:
            label(s,0,W+.037,2.617,.154)
            plate(0,s*(W-.61),2.573,L*2-.45,1.29,.248,0,.084)
            slats(-3.45,s*.682,H+.08,1.39,1.12,6)
        return
    for s in sides:
        y=s*(W-.7)
        plate(-.18,y,low+.116,L*2-.57,1.44,.269,1,.13)
        lightbar(L-.301,s*(W-.81),low+.537)
        tail_lamps(rear-.03,y,low+.468)
        rail([(L-.42,y-.531,low+.18),(L-.604,y-.531,low+.948),
              (L-.604,y+.531,low+.948),(L-.42,y+.531,low+.18)],.047)
        rod((L-.96,y,low+.31),(nose-.24,y,H+.08),.049,6)
        for i in range(12):
            x=rear+.82+(nose-rear-1.5)*i/11
            disk(x,s*(W-.53),H+.096,.052,.067,2,6,8)
        n=4 if key=='AFT09' else 6
        step=(nose-rear-.85)/n
        for j in range(n):
            x=rear+.44+step*(j+.5)
            if j==n-2:
                plate(x,s*(W-.081),low+.776,step-.02,.167,.992,0)
                label(s,x,W+.011,low+.762,.266)
            elif j==n-1:
                vents(x,s*(W-.11),low+.806,step-.03,.832,10)
            else:
                locker(x,s*(W-.024),low+.73,step-.064,.87)
        rear_door(rear+.05,s*.967,(H+low)/2,1.803,H-low-.15)
        if body.tracked:
            for j in range(6):
                x=(j-2.5)*(L-.87)/3
                plate(x,s*(W+.04),low-.159,(L-.87)/3-.055,.113,.656,14,.039)
                for k in sides:
                    disk(x+k*.73,s*(W+.119),low-.01,.058,.069,1,6,8)
        else:
            for x in axles:
                plate(x,s*(W-.51),low-.04,2*R+.56,1.16,.16,0,.068)
        rail([(rear+.38,y,H+.074),(rear+.38,y,H+.278),(rear+1.44,y,H+.278),
              (rear+1.44,y,H+.074)],.049)
    if key in ('HQ17A','HQ7B','AFT09','PLL05'):
        for s in sides:
            x=nose-.31
            plate(x,s*1.32,H-.416,1.633,2.52,1.17,0,.151,.218)
            glass(x+.723,s*1.32,H-.285,2.17,1.036)
            rail([(x,s*2.78,H-.27),(x,s*(W+.39),H+.01),(x,s*(W+.39),H+.66)],.041)
            plate(x,s*(W+.39),H+.413,.134,.475,.747,4,.053)
        hatch(nose-1.79,.94,H+.08,.604)
    else:
        hatch(nose-1.19,1.36,H+.08,.71)
        slats(nose-1.33,-1.19,H+.076,2.24,2.213,11)
    if key=='PHZ89':
        plate(3.67,0,H+1.09,7.94,5.35,1.89,0,.51,.23)
        for s in sides:
            label(s,3.83,2.586,H+.979,.476)
            plate(3.6,s*2.54,H+.42,7.24,.25,.189,1)
        panel(3.56,0,H+2.045,6.48,3.68)
    else:
        for s in sides:
            panel(rear+1.63,s*1.31,H+.084,1.96,1.673,15)
        whip(rear+1.11,2.39,H+.091,2.51)


def buggy():
    plate(-.23,0,2.33,10.66,3.32,1.97,1,.31,.16)
    plate(0,0,2.927,11.31,4.84,.846,0,.29,.068)
    panel(3.789,0,3.35,2.95,3.12)
    slats(3.62,0,3.469,1.68,2.44,7)
    plate(5.683,0,2.82,.157,3.27,.747,3)
    for j in range(12):
        plate(5.779,(j-5.5)*.196,2.82,.052,.081,.661,1)
    for s in sides:
        lightbar(5.63,s*1.84,2.824)
        rail([(5.44,s*2.41,2.38),(6.11,s*2.23,2.38),(6.11,s*2.21,3.44),
              (6.11,s*1.29,3.44),(6.11,s*1.13,2.73),(6.11,0,2.73)],.081,3)
        plate(-1.886,s*2.33,3.676,7.311,.35,.841,0,.065)
        label(s,-.6,2.521,3.66,.31)
        basket(-4.62,s*1.25,3.394,1.55,1.74,.733)
        plate(1.51,s*1.19,3.721,.281,1.01,.869,4,.064)
        tail_lamps(-5.68,s*1.71,2.88)
    plate(-5.418,0,3.713,.178,4.73,.73,1,.051)
    whip(-5.29,2.067,4.01,2.57)


def transport():
    truck.chassis()
    truck.cab()
    truck.fascia()
    z=truck.bed
    end=truck.rear-.15
    length=L+end
    plate((end-L)/2,0,z-.211,length,2*W,.437,0,.083)
    for j in range(int(length)):
        plate(end-.43-j,0,z+.029,.076,2*W-.22,.074,1)
    for s in sides:
        y=s*(W+.08)
        plate((end-L)/2,y,z-.196,length,.12,.288,1)
        for j in range(12):
            disk(end-.42-j*(length-.9)/11,y+s*.076,z-.19,.056,.066,1,6,8)
        ladder=-.91 if key=='PCL171' else end-1.43
        for u in (-.43,.43):
            rod((ladder+u,y,1.15),(ladder+u,y,z),.055,6)
        for j in range(4):
            disk(ladder,y,1.19+j*.536,.042,.936,0,6)
        if key!='PCL171':
            for x in [-L+.49,axles[-2]-1.96 if len(axles)>2 else end-.55]:
                y=s*(W-.374)
                disk(x,y,2.374,.193,2.06,2,5)
                disk(x,y,2.738,.284,1.31,2,1)
                disk(x,y,1.327,.435,.151,2,14,16)
                for k in range(3):
                    disk(x,y,2.381+k*.273,.296,.074,2,6)
        if key.startswith('PCL'):
            y=s*1.69
            sidewall(y,.84,[(-L+1.69,z+.31),(-L-.37,z+.79),(-L-1.46,1.43),
                             (-L-1.09,1.25),(-L+.24,z+.14)],1)
            rod((-L+1.85,y,z+.32),(-L-1.31,y,1.81),.153,6)
            disk(-L+.18,y,z+.433,.316,1.13,1,0,16)
            plate(-L-1.35,y,1.274,.958,1.762,.196,5,.091)
    if key.startswith('PCL'):
        size={'PCL181':6.68,'PCL161':4.77,'PCL171':2.12}[key]
        for s in sides:
            y=s*(W-.85)
            plate(end-size/2,y,z+.916,size,1.59,1.89,0,.106)
            panel(end-size/2,y,z+1.87,size-.23,1.31)
            steps=int(size/.542)
            for j in range(steps):
                for i in range(3):
                    x=end-.371-j*(size-.69)/max(steps-1,1)
                    for d,r,c in [(.802,.252,3),(.899,.224,1),(.965,.161,14)]:
                        disk(x,y+s*d,z+.382+i*.544,r,.158,1,c,10)
            if size>3:
                locker(end-size*.5,s*(W-.146),z-.892,size*.59,.98)
        whip(end-.49,2.13,z+1.96,2.57)
        if key=='PCL181':
            plate(4.76,0,6.37,1.26,4.91,2.03,1,.134)
            for s in sides:
                vents(4.76,s*2.458,6.37,1.15,1.81,6)
    else:
        size={'HQ11':7.68,'PHL16':3.06,'PHL03':3.59,'PHL11':1.39,'CJ100':4.13}[key]
        x=end-size*.5
        h=H-z-.46
        plate(x,0,z+h/2,size,2*W-.59,h,0,.244,.112)
        slats(x,0,z+h,size-.31,4.31,11)
        for s in sides:
            vents(x,s*(W-.328),z+h*.767,size-.27,h*.321,round(size*4))
            locker(x,s*(W-.28),z+h*.303,size-.27,h*.51)
            if key in ('PHL03','PHL16'):
                plate(x,s*(W-.23),z+h*.758,1.796,.186,1.015,1,.073)
                plate(x,s*(W-.116),z+h*.758,1.625,.079,.857,7,.032)
            lightbar(truck.nose-.24,s*1.73,H+.47)
        if key=='HQ11':
            tower(x,0,z+h+.12,3.34,4.23,1.76)
        else:
            whip(x,2.51,z+h,2.09)
    return z+.143


def tower(x,y,z,t,w,h):
    disk(x,y,z+.193,.902,.379,2,3,24)
    disk(x,y,z+.436,.726,.147,2,1,24)
    plate(x,y,z+t*.5,.674,1.14,t,1,.092)
    for s in sides:
        rod((x-.15,y+s*.372,z+.418),(x-.29,y+s*w*.38,z+t+.135),.11,6)
        rail([(x+.31,y+s*.519,z+.635),(x-.56,y+s*.719,z+.745),
              (x-.56,y+s*.821,z+t+.296)],.074,4)
    q=z+t+h/2
    plate(x,y,q,.743,w,h,0,.158)
    plate(x+.363,y,q,.096,w-.26,h-.24,14)
    for i in range(12):
        u=y+(i-5.5)*(w-.24)/12
        plate(x-.415,u,q,.099,.086,h-.096,1)
        plate(x-.07,u,q-h*.5-.11,.515,.105,.283,6)
    for s in sides:
        plate(x-.477,y,q+s*h*.394,.147,w-.18,.135,1)


def optic(x,y,z,r):
    disk(x,y,z+r*.164,r*.832,r*.426,2,1)
    plate(x,y,z+r*1.13,r*1.86,r*2.41,r*1.72,0,r*.34,.023)
    for s in sides:
        for f,scale,c in [(.94,.46,3),(1.07,.354,7)]:
            disk(x+f*r,y+s*.524*r,z+1.136*r,r*scale,.184*r,0,c,16)
    plate(x+r*.201,y,z+1.984*r,r*2.14,r*2.353,.092,1,.037)


def turntable(x,z,r):
    for i,scale in enumerate([.939,1,.911]):
        disk(x,0,z+.074+.136*i,r*scale,.145,2,[3,1,15][i],32)
    for j in range(20):
        a=pi*j*.1
        disk(x+cos(a)*r*.952,sin(a)*r*.952,z+.308,.053,.072,2,6,6)


def turret(x,z):
    # Shape the roof and basket separately for each low, faceted or tall rotating body.
    a,b,w,h,cut={'PLL05':(2.19,2.78,2.23,1.854,.52),
                 'PPZ10':(2.44,2.99,2.512,1.592,.719),
                 'PGZ09':(2.66,3.24,2.121,2.886,.471),
                 'HQ17A':(3.17,3.617,2.88,2.41,.367),
                 'AFT10':(1.697,2.68,1.228,1.79,.27),
                 'AFT09':(1.683,2.07,1.131,1.24,.224),
                 'AFT8':(1.29,1.98,1.03,1.283,.266),
                 'CH901':(1.81,2.89,1.431,1.66,.38)}[key]
    def shape(t,k):
        f=x+a-k
        d=x-b+k
        r=w-k*.741
        return [(f,-r*.49,t),(f,r*.49,t),(f-cut,r,t),(d+.266,r,t),
                (d,r-.266,t),(d,-r+.266,t),(d+.266,-r,t),(f-cut,-r,t)]
    t=z+h
    loft([shape(z,.18),shape(z+.35,0),shape(t,cut*.761)],0,14)
    if key in ('PLL05','PPZ10','PGZ09'):
        for s in sides:
            locker(x-.645,s*(w-.065),z+.672,1.632,.812)
            rail([(x-.42,s*(w-.193),t-.17),(x-.42,s*(w+.22),t-.14),
                  (x-1.72,s*(w+.22),t-.14),(x-1.72,s*(w-.196),t-.17)],.051)
        basket(x-b-.53,0,z+.318,1.263,w*1.53,1.058)
        hatch(x-.6,.84,t,.652)
        whip(x-b+.783,-.972,t,2.88)
        if key=='PGZ09':
            optic(x+1.112,0,t,.453)
            rings=[]
            for j in range(13):
                v=1.536*j/12
                rings.append([(x+2.23+1.091*sin(v),1.191*cos(v)*cos(a*pi/16),
                               z+1.47+1.191*cos(v)*sin(a*pi/16)) for a in range(32)])
            loft(rings,14)
            for s in sides:
                vents(x-1.807,s*(w-.091),z+1.918,1.61,.85,8)
        else:
            optic(x+1.13,.64,t,.328)
    elif key=='HQ17A':
        tower(x-1.86,0,t,1.223,4.93,1.912)
        for s in sides:
            vents(x-1.38,s*(w-.075),z+1.18,3.58,1.821,16)
            locker(x+1.261,s*(w-.081),z+1.12,1.341,1.49)
            slats(x+.85,s*1.46,t,2.506,1.854,7)
    else:
        optic(x+.68,0,t,.493 if key=='AFT10' else .351)
        if key!='CH901':
            whip(x-b+.53,.476,t,2.216)
    return t


def pod(x,y,z,l,w,h,cols,rows):
    # Rectangular covers, recessed cap faces and end frames. No separate stores.
    plate(x,y,z,l,w,h,0,.099)
    for k in (-.468,-.219,.205,.463):
        plate(x+k*l,y,z,.169,w+.153,h+.162,1,.043)
        for s in sides:
            for t in sides:
                disk(x+k*l,y+s*(w*.5+.096),z+t*h*.396,.057,.074,1,6,8)
    for s in sides:
        u=x+s*l/2
        plate(u,y,z,.114,w-.084,h-.084,3)
        for i in range(cols):
            for j in range(rows):
                a=(w-.118)/cols
                b=(h-.118)/rows
                v=y+a*(i-(cols-1)/2)
                q=z+b*(j-(rows-1)/2)
                plate(u+s*.071,v,q,.139,a-.046,b-.046,1,.04)
                plate(u+s*.162,v,q,.069,a-.125,b-.125,14,.023)
                plate(u+s*.206,v,q+b*.28,.046,a*.36,.065,6)
        for t in sides:
            plate(x,y+s*w*.5,z+t*h*.386,l-.166,.176,.114,1)
        for i in range(2):
            locker(x+(-.008+i*.625)*l*.5,y+s*(w*.5+.035),z,l*.224,h*.514)


def tubes(x,y,z,l,r,coords,bands):
    for i,j in coords:
        v=y+i*r*2.126
        q=z+j*r*2.126
        disk(x,v,q,r,l,0,0,16)
        for s in sides:
            a=x+s*l*.5
            disk(a,v,q,1.033*r,.169,0,1,16)
            disk(a+s*.096,v,q,.864*r,.062,0,4,16)
            disk(a+s*.141,v,q,.691*r,.045,0,5 if s<0 else 3,16)
        for k in bands:
            disk(x+k*l,v,q,1.055*r,.133,0,1,16)


def cluster(x,z):
    if key in ('AFT10','AFT09','AFT8','CH901','MSAT'):
        l,y,w,h,n,m={'AFT10':(5.741,2.218,1.906,1.959,2,2),
                     'AFT09':(4.756,1.922,1.437,1.466,2,2),
                     'AFT8':(3.342,1.413,.872,1.353,1,2),
                     'CH901':(4.72,2.416,1.914,1.821,3,3),
                     'MSAT':(3.769,1.38,1.034,1.251,1,2)}[key]
        disk(x,0,z,.351,2*y,1,1,20)
        for s in sides:
            if key in ('AFT09','AFT8','MSAT'):
                radius=.332 if n==2 else .286
                tubes(x,s*y,z,l,radius,[(i-(n-1)*.5,j-.5) for i in range(n)
                                         for j in range(2)],[-.38,.117,.384])
                for k in (-.319,.273):
                    plate(x+k*l,s*y,z,.146,w,h,1,.055)
            else:
                pod(x,s*y,z,l,w,h,n,m)
        return x+l*.5,y
    if key=='HQ17A':
        sidewall(0,3.491,[(x+2.46,z-1.04),(x+2.46,z+.79),(x+3.134,z+1.69),
                           (x+3.64,z+1.29),(x+4.371,z-.97),(x+4.049,z-1.28)],0)
        for y in [-1.67,1.67]:
            rod((x+3.663,y,z+1.29),(x+4.396,y,z-.96),.075,1)
        return x+4.32,0
    if key=='HQ11':
        for s in sides:
            pod(x,s*1.47,z,11.18,2.707,2.92,2,1)
            y=s*2.931
            for j in range(4):
                a=x+(j-2)*2.66
                for t in sides:
                    rod((a,y,z+t*1.33),(a+2.66,y,z-t*1.33),.091,1)
                plate(a,y,z,.213,.234,3.26,14,.041)
            for t in sides:
                plate(x,y,z+t*1.524,11.04,.221,.233,1)
        return x+5.58,1.47
    if key=='CJ100':
        for s in sides:
            pod(x+.83,s*1.584,z,19.72,3.031,2.985,1,1)
            label(s,x-5.361,3.138,z,.613)
            for j in range(6):
                panel(x-7.34+j*3.173,s*1.58,z+1.507,1.95,.841)
        return x+10.69,1.584
    if key=='PHL16':
        for s in sides:
            tubes(x,s*1.682,z,14.19,.493,[(i,j) for i in (-1,0,1) for j in (-.5,.5)],
                  [-.415,-.195,.22,.411])
            for u in [-.42,-.177,.186,.421]:
                plate(x+u*14.19,s*1.682,z,.212,3.277,2.216,1,.046)
            plate(x,s*1.682,z-1.132,13.96,3.134,.184,14)
        return x+7.11,1.682
    if key=='PHL03':
        coords=[(i,j) for i in [-2.5,-1.5,1.5,2.5] for j in [-1,0,1] if abs(i)<2 or j<1]
        tubes(x-.17,0,z,14.338,.463,coords+[(-.5,1),(.5,1)],[-.312,.046,.317])
        for s in sides:
            plate(x,s*1.99,z+.474,13.67,1.966,.189,0,.084)
            for j in range(3):
                plate(x+(j-1)*4.74,s*1.986,z,.171,2.126,2.01,1)
        plate(x,0,z+1.528,13.39,3.994,.125,15)
        return x+7.03,2.01
    length=8.88 if key=='PHL11' else 7.77
    r=.266 if key=='PHL11' else .254
    tubes(x,0,z,length,r,[(i-4.5,j-1.5) for i in range(10) for j in range(4)],[])
    for u in [-.416,0,.416]:
        plate(x+u*length,0,z,.139,21.62*r,8.911*r,1)
    for s in sides:
        for j in range(4):
            plate(x,s*r*10.812,z+(j-1.5)*r*2.126,length*.921,.128,.136,1)
    return x+length*.5,0


def barrels(x,z):
    length,r,y={'PCL181':(19.817,.249,0),'PCL161':(14.98,.202,0),
                'PCL171':(12.667,.176,0),'PCP001':(5.342,.196,0),
                'PLL05':(8.34,.179,0),'PPZ10':(9.608,.197,0),
                'CLAW':(3.594,.094,0),'PGZ09':(9.39,.123,2.378)}[key]
    for v in (-y,y) if y else (0,):
        a=min(3.53,length*.38)
        plate(x+a*.334,v,z,1.28*a,r*5.61,r*4.91,1,r*.71,.068)
        disk(x+.56*length,v,z,r,length*.88,0,0,20)
        disk(x+length*.238,v,z,r*1.258,length*.312,0,14,20)
        for k in [.329,.383,.409,.612,.841]:
            disk(x+length*k,v,z,r*1.423,.106,0,6,16)
        disk(x+length*.959,v,z,r*1.349,length*.085,0,5,18)
        for i in range(5):
            disk(x+length*(.922+.017*i),v,z,r*1.434,length*.009,0,1,16)
        disk(x+length*1.003,v,z,r*.866,.066,0,4,18)
        if key.startswith('PCL') or y:
            for s in sides:
                disk(x+a*.358,v+s*r*1.812,z+r*2.44,r*.815,a*1.618,0,1,14)
                disk(x+a*1.168,v+s*r*1.812,z+r*2.44,r*.686,.133,0,6)
            plate(x-a*.571,v,z,a*.662,r*6.219,r*4.329,0,.097)
    return x+length,y


def extra(turn,x,y,z):
    axis=pivot('Tourelle_02',(x,y,z),turn)
    turntable(x,z,.45) if not y else disk(x,y,z+.21,.371,.451,2,1,16)
    plate(x,y,z+.68,.566,.498,.572,1,.071)
    optic(x,y-.556,z+.38,.271)
    bind(axis)
    q=z+.995
    tilt=pivot('Axe_Canon_02',(x,y,q),axis)
    small=pivot('Canon_02',(x,y,q),tilt)
    plate(x,y,q,1.028,.411,.433,5,.068)
    disk(x+1.463,y,q,.066,2.156,0,4)
    disk(x+.612,y,q,.113,.721,0,1)
    pivot('Fx_Tourelle2_Tir_01',(x+2.541,y,q),small)
    bind(small)


def animate(x,z):
    turn=pivot('Tourelle_01',(x,0,z),base)
    turntable(x,z,.764 if key in ('CLAW','MSAT','PCP001') else 1.634)
    if key in ('PLL05','PPZ10','PGZ09','HQ17A','AFT10','AFT09','AFT8','CH901'):
        t=turret(x,z+.37)
        h=z+.37+(t-z-.37)*(.693 if key.startswith('AFT') else .542)
    else:
        height={'MSAT':1.487,'CLAW':1.616,'PCP001':1.259,'PHZ89':3.73,
                'PCL181':4.989,'PCL161':4.435,'PCL171':3.637,
                'HQ11':2.636,'PHL11':2.658,'PHL16':2.746,'PHL03':2.93,'CJ100':3.56}[key]
        h=z+height
        width=.83 if height<2 else 1.36 if key.startswith('PCL') else 3.49
        if key=='PHZ89':
            plate(x-.29,0,z+1.419,4.87,5.26,2.211,0,.351,.067)
            for s in sides:
                vents(x-1.163,s*2.584,z+1.683,1.856,1.13,9)
            hatch(x-1.481,1.09,z+2.53,.574)
            whip(x-1.273,-1.99,z+2.56,3.117)
        plate(x,0,z+height*.414,width+.424,width+.37,height*.624,0,.083,.092)
        for s in sides:
            v=s*width*.5
            sidewall(v,.219,[(x-width*.54,z+.366),(x-.341,h+.246),
                              (x+.319,h+.246),(x+width*.65,z+.366)],1)
            for scale,c in [(1,1),(.74,6),(.417,3)]:
                disk(x,v+s*(.236-.114*scale),h,.323*scale,.168,1,c,18)
            if key.startswith('PCL'):
                rod((x+1.78,v,z+.19),(x+.24,v,h-.443),.149,6)
                rod((x+1.78,v,z+.19),(x+1.05,v,h*.51+z*.49),.221,1)
        if key=='CLAW':
            optic(x+.495,0,h-.926,.321)
            plate(x,-.914,h,.935,.766,.864,0,.11)
            whip(x-.491,.493,z+.734,2.33)
        if key=='MSAT':
            optic(x,0,h-.042,.412)
    bind(turn)
    if key=='PGZ09':
        radar=pivot('radar',(x-2.27,0,t),turn)
        tower(x-2.27,0,t,.87,3.72,1.384)
        bind(radar)
    tilt=pivot('Axe_Canon_01',(x,0,h),turn)
    geo=pivot('Canon_01',(x,0,h),tilt)
    if key.startswith(('PCL','PCP')) or key in ('PGZ09','PLL05','PPZ10','CLAW'):
        end,y=barrels(x,h)
    else:
        end,y=cluster(x,h)
    for n,s in enumerate(sides,1):
        pivot(f'Fx_Tourelle1_Tir_0{n}',(end,y*s,h),geo)
    bind(geo)
    if key in ('PLL05','PPZ10','CH901'):
        extra(turn,x-.977,0 if key=='CH901' else -.896,t)
    return max(L+.71,end*.91),max(H+2.27,h+1.88)


def lower(profile):
    global L,W,H,R,axles,tx,base
    L,W,H,R,axles,tx=profile
    base=body.configure((*profile,'support'))
    armor()
    body.finish_chassis()
    return base,H+.152


if __name__ == '__main__':
    if key in trucks:
        family,L,W,H,R,axles,rear,tx=trucks[key]
        base=truck.configure(family,(L,-L,W,R,axles,rear,H,None))
        deck=transport()
        truck.finish_chassis()
    else:
        base,deck=lower(fleet[key])
    export(*animate(tx,deck))
