"""Blender 4.5 background build: -- <vehicle key> --bridge.

Original miniatures using the local CHI photo references. Coordinates are game art
units. The generated mesh carries no ammunition or inventory data.
"""
from pathlib import Path
from math import sin, cos, pi
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from vehicle_art import (key, pivot, loft, plate, disk, rod, rail, sidewall, marking,
                         bind, livery, tire, cover, export)

# Half length, half beam, deck, tire radius, axles, roof station, roof style.
fleet = {
    'MSREC': (6.67, 2.72, 5.26, 1.30, (4.41,-4.32), 1.09, 'light'),
    'MSCMD': (6.96, 2.81, 5.66, 1.32, (4.56,-4.41), 1.14, 'light'),
    'MSAPC': (7.31, 2.84, 5.58, 1.35, (4.81,-4.82), .91, 'light'),
    'Z89LOG': (7.24, 3.31, 4.77, .826, (4.19,2.08,0,-2.06,-4.16), 0, 'cargo'),
    'ZSD89': (7.12, 3.26, 4.53, .851, (4.16,2.02,0,-2.06,-4.15), 1.21, 'shield'),
    'ZBD86A': (7.75, 3.36, 4.24, .827, (4.81,2.91,.99,-.96,-2.89,-4.83), -.25, 'single'),
    'ZBD04A': (8.61, 3.79, 4.86, .924, (5.51,3.35,1.16,-1.05,-3.26,-5.48), -.91, 'large'),
    'ZSL92': (7.61, 3.18, 5.38, 1.31, (4.98,-.84,-4.88), -.91, 'round'),
    'ZSL92B': (7.89, 3.26, 5.57, 1.39, (5.14,-.76,-5.04), -1.14, 'facet'),
    'Z09REC': (9.25, 3.59, 5.64, 1.46, (6.22,2.43,-2.39,-6.14), -.48, 'scout'),
    'Z09CMD': (9.52, 3.61, 5.85, 1.48, (6.37,2.51,-2.52,-6.34), 1.81, 'shield'),
    'ZBL09': (9.41, 3.63, 5.52, 1.48, (6.38,2.52,-2.48,-6.27), -.87, 'facet'),
    'Z10CMD': (9.71, 3.65, 5.88, 1.49, (6.46,2.63,-2.62,-6.37), 1.75, 'light'),
    'ZSL10': (9.49, 3.62, 5.76, 1.47, (6.35,2.54,-2.56,-6.33), .32, 'shield'),
}
def configure(profile):
    global L,W,H,R,axles,tx,style,base,tracked,jeep,six,command,wide,dual
    L,W,H,R,axles,tx,style = profile
    base = pivot('Chassis',(0,0,0))
    tracked = len(axles)>4
    jeep = len(axles)==2
    six = len(axles)==3
    command = key.endswith('CMD')
    wide = len(axles)==4
    dual = key in ('ZBL09','Z09REC')
    return base


sides = (-1,1)


def label(sign,x,y,z,size=.35):
    for j,ch in enumerate(livery['number']):
        marking(sign,x-sign*(j-1)*size,y,z,size*.98,size*1.34,ch)
    marking(sign,x+sign*size*2.85,y,z,size*2.12,size*2.01,livery['insignia'])


def panel(x,y,z,l,w,ink=0):
    plate(x,y,z+.034,l,w,.068,3,.07)
    plate(x,y,z+.082,l-.074,w-.074,.06,ink,.074)
    for i in sides:
        for j in sides:
            disk(x+i*(l*.5-.128),y+j*(w*.5-.128),z+.13,.046,.043,2,6,6)


def slats(x,y,z,l,w,n):
    panel(x,y,z,l,w,4)
    for i in range(n):
        plate(x+(i-(n-1)*.5)*(l-.23)/n,y,z+.15,(l-.23)/n*.58,w-.26,.091,1,.031)
    for s in sides:
        plate(x,y+s*w*.291,z+.211,l-.14,.039,.047,6)


def whip(x,y,z,height):
    for r,h in [(.21,.24),(.17,.52),(.115,.73)]:
        disk(x,y,z+h/2,r,h,2,1,12)
    for i in range(6):
        disk(x,y,z+.38+i*.067,.129,.03,2,4)
    rod((x,y,z+.6),(x-.23,y,z+height),.021,3,6)
    disk(x-.23,y,z+height,.044,.099,2,5,8)


def hatch(x,y,z,r=.79):
    for k,th,tone in [(1,.12,3),(.933,.23,1),(.894,.288,0)]:
        disk(x,y,z+th/2,k*r,th,2,tone,28)
    rail([(x-.2,y,z+.27),(x-.2,y,z+.41),(x+.2,y,z+.41),(x+.2,y,z+.27)],.037,6)
    for k in sides:
        disk(x-r*.86,y+k*r*.36,z+.198,.084,r*.36,1,6)
    for i in range(5):
        a=(i-2)*.516
        plate(x+1.07*r*cos(a),y+1.07*r*sin(a),z+.144,.22,.25,.26,1,.036)
        plate(x+1.07*r*cos(a)+.028,y+1.07*r*sin(a),z+.19,.221,.256,.094,7)


def bundle(x,y,z,l,w,h):
    plate(x,y,z+h*.428,l,w,h*.856,1,.19,.055)
    for k in range(4):
        disk(x,y+w*(k-1.5)/4,z+h*.77,w*.145,l-.16,0,14 if k%2 else 15)
    for a in [-.28,.28]:
        plate(x+a*l,y,z+h*.51,.106,w+.043,h+.067,3,.024)
        plate(x+a*l,y-w*.51,z+h*.59,.15,.046,.135,6)


def basket(x,y,z,l,w,h):
    plate(x,y,z,l,w,.072,1,.036)
    for a in [0,.5,1]:
        rail([(x+l*i/2,y+w*j/2,z+h*a) for i,j in ((1,1),(-1,1),(-1,-1),(1,-1),(1,1))],.036,3)
    for s in sides:
        for j in range(5):
            u=x+l*(j-2)/4
            rod((u,y+w*s*.5,z),(u,y+w*s*.5,z+h),.035,3)
    bundle(x,y,z+.04,l-.27,w-.21,h*.92)


def mast(x,y,z,height):
    panel(x,y,z,1.16,1.05)
    for i in range(4):
        h=height*(.46+i*.18)
        disk(x,y,z+.5*h,.31-i*.059,h,2,14 if i%2 else 1,16)
        disk(x,y,z+h,.335-i*.06,.107,2,6,16)
    plate(x,y,z+height+.36,1.04,.96,.70,0,.16,.081)
    for j in sides:
        disk(x+.498,y+j*.203,z+height+.369,.18,.108,0,3)
        disk(x+.563,y+j*.203,z+height+.369,.132,.062,0,7)


def rear_door(x,y,z,w,h):
    plate(x,y,z,.14,w,h,3,.043)
    plate(x-.08,y,z,.093,w-.13,h-.127,0,.036)
    for j in sides:
        disk(x-.143,y+w*.439,z+j*h*.317,.057,.36,2,6,10)
        plate(x-.131,y+w*.39,z+j*h*.317,.083,.29,.121,1)
    rail([(x-.14,y-w*.31,z+.19),(x-.267,y-w*.31,z+.19),
          (x-.267,y-w*.31,z-.19),(x-.14,y-w*.31,z-.19)],.037,6)


def lightbar(x,y,z):
    plate(x,y,z,.41,.98,.54,3,.108)
    for s in sides:
        for offset,r,c in [(.216,.218,1),(.267,.176,6),(.299,.146,9 if s==1 else 11)]:
            disk(x+offset,y+.229*s,z,r,.058,0,c,16)
    for j in range(5):
        rod((x+.34,y+(j-2)*.202,z-.28),(x+.34,y+(j-2)*.202,z+.28),.023,3)


def tail_lamps(x,y,z):
    plate(x,y,z,.21,.74,.42,3,.072)
    for j in [-1,0,1]:
        disk(x-.122,y+j*.227,z,.098,.062,0,[10,10,11][j+1])


def chassis():
    belly=.94 if tracked else 1.19
    plate(-.32,0,belly+.43,2*L-2.63,W*1.31,.94,3,.26,.086)
    for s in sides:
        plate(-.087,1.28*s,belly+.21,2*L-2.67,.24,.57,5,.091)
    if not tracked:
        disk(0,0,R,.151,L*1.68,0,5)
        for x in axles:
            disk(x,0,R,.22,W*2-1.21,1,3)
            disk(x,0,R,.467,.81,1,5,16)
            for s in sides:
                for j in sides:
                    rod((x+.66*j,s*(W-1.69),R+.71),(x,s*(W-.61),R),.099,6)
                plate(x-R-.18,s*(W-.59),R+.094,.089,1.09,R*1.21,4)
                for j in range(4):
                    disk(x-R-.232,s*(W-.974+.256*j),R*1.58,.048,.048,0,6,6)
                if jeep:
                    continue
                # Arched wheel wells along the lower edge of the side hull.
                a=R+.112
                sidewall(s*(W-.49),1.03,[(x-a,R+.17),(x-a*.72,R*1.77),(x-a*.35,R*2.03),
                         (x+a*.35,R*2.03),(x+a*.72,R*1.77),(x+a,R+.17),
                         (x+a,R*2.18),(x-a,R*2.18)],1)
                for j in [-1,1]:
                    rod((x+j*a*.73,s*W,R*1.77),(x+j*a*.34,s*W,R*2.04),.053,6)
        for a,b in zip(axles,axles[1:]):
            gap=a-b-2*R-.26
            if gap>.15 and not jeep:
                for s in sides:
                    plate((a+b)/2,s*(W-.55),R*1.58,gap,1.04,R*.98,0,.05,.02)
                    plate((a+b)/2,s*(W-.029),R*1.72,gap*.87,.05,.55,1)


def running_gear():
    for side,s in [('G',1),('D',-1)]:
        if tracked:
            track(s,side)
        for j,x in enumerate(axles,1):
            z=R+.14 if tracked else R
            y=s*(W-(.63 if tracked else .444*R))
            node=pivot('Roue_Elev_'+side+str(j),(x,y,z),base)
            wheel=pivot('Roue_'+side+str(j),(x,y,z),node)
            if not tracked:
                tire(x,y,z,s,R)
            else:
                wheel_disc(x,y,z,R,s)
            bind(wheel)


def wheel_disc(x,y,z,r,s):
    for d,t,c in [(-.31,1,4),(.29,1,4),(.395,.908,1),(.469,.844,0),(.49,.662,14),(.526,.304,1),(.559,.227,6)]:
        disk(x,y+s*d,z,r*t,.24 if abs(d)<.32 else .074,1,c,24)
    disk(x,y,z,r*.72,.44,1,3,20)
    for i in range(8):
        a=pi*i/4
        disk(x+r*.489*cos(a),y+s*.55,z+r*.489*sin(a),r*.063,.061,1,6,6)


def track(s,side):
    y=s*(W-.63)
    end=abs(axles[-1])+1.38
    for sign in sides:
        x=end*sign
        wheel_disc(x,y,1.64,.646,s)
        for j in range(16):
            a=j*pi/8
            plate(x+.649*cos(a),y,1.64+.649*sin(a),.142,.77,.134,6)
    # Continuous belt with individual pads following the sloped ends.
    points=[(-end+.94,.133),(end-.94,.133),(end+.37,1.04)]
    for i in range(1,10):
        a=-.981+i*2.55/9
        points.append((end+.722*cos(a),1.64+.722*sin(a)))
    points.extend([(-x,z) for x,z in reversed(points[2:])])
    for (x,z),(u,t) in zip(points,points[1:]+points[:1]):
        dx,dz=u-x,t-z
        length=(dx**2+dz**2)**.5
        n=max(1,round(length/.343))
        for j in range(n):
            def piece(a,b,w,c):
                shape=[(x+dx*(j+i)/n+dz*o/length,z+dz*(j+i)/n-dx*o/length)
                       for i,o in [(0,a),(.984,a),(.984,b),(0,b)]]
                sidewall(y,w,shape,c)
            piece(-.094,.046,1.22,5)
            piece(.044,.121,.914,4)
            disk(x+dx*j/n,y,z+dz*j/n,.066,1.258,1,6,6)
    name='Chenille_'+('Gauche' if s>0 else 'Droite')+'_01'
    bind(pivot(name,(0,0,0),base))


def utility():
    # Three bodies: sloping scout back, raised command cabin, troop carrier.
    scout=key=='MSREC'
    hood=3.51 if scout else 3.69
    cowl=L-3.41
    rear=-L+.42
    belt=3.72
    plate(-.26,0,2.61,L*2-2.42,3.37,2.34,1,.196)
    plate(-.21,0,3.158,L*2-1.76,W*2-.13,.838,0,.17,.085)
    for s in sides:
        for x in axles:
            a=R+.084
            sidewall(s*(W-.569),1.32,[(x-a,1.78),(x-a+.091,3.26),(x+a-.091,3.26),
                (x+a,1.78),(x+a*.76,2.461),(x+a*.476,R*2+.208),
                (x-a*.476,R*2+.208),(x-a*.76,2.461)],0)
            rail([(x+a,s*(W+.068),1.78),(x+a*.76,s*(W+.068),2.461),
                  (x+a*.476,s*(W+.068),R*2+.208),(x-a*.476,s*(W+.068),R*2+.208),
                  (x-a*.76,s*(W+.068),2.461),(x-a,s*(W+.068),1.78)],.072,1)
        plate(0,s*(W-.39),2.178,axles[0]-axles[1]-2*R-.36,.56,1.44,0,.086)
    end=-2.11 if scout else rear
    top=H-.22 if command else H
    sidewall(0,2*W-.272,[(rear,2.88),(cowl,2.88),(cowl,belt),(cowl-.916,top),
                            (end,top),(rear,3.89 if scout else top-.46)],0)
    plate((end+cowl-.91)/2,0,top,cowl-.89-end,2*W-.13,.194,14,.168,.083)
    if scout:
        sidewall(0,2*W-.135,[(end-.06,top-.07),(end-.06,top+.11),(rear,4.08),(rear,3.9)],14)
        basket(-4.54,0,4.89,2.67,3.41,.41)
        for s in sides:
            rod((rear+.61,s*1.49,4.04),(-5.62,s*1.49,4.92),.077,1)
    elif command:
        plate(-3.37,0,H+.122,5.37,2*W-.21,.646,0,.24,.122)
        slats(-4.72,0,H+.45,1.68,2.39,10)
        mast(-2.23,-.52,H+.45,1.804)
        for j in sides:
            whip(-5.36,j*1.86,H+.45,3.47+j*.66)
    else:
        basket(-3.49,.02,H+.18,4.23,3.96,.656)
        whip(-5.89,-1.88,H+.092,2.76)
    # Hood ridges, grille bars, tow loops, headlamp cages and a front skid.
    plate((L+cowl)/2-.26,0,hood-.363,L-cowl-.22,2*W-.536,.772,0,.193,.093)
    slats(cowl+.83,0,max(hood+.028,3.598),.91,2.93,7)
    for j in range(-4,5):
        plate(L-1.19,j*.461,hood+.04,1.32,.083,.077,14,.023)
    plate(L-.37,0,hood-.711,.436,2*W-.96,1.34,4,.073)
    for j in range(11):
        plate(L-.109,0,hood-1.276+j*.112,.112,2*W-1.04,.052,14)
    for j in (-1,0,1):
        plate(L-.144,j*.847,hood-.73,.095,.083,1.27,1)
    disk(L-.032,0,hood-.695,.389,.091,0,1,24)
    disk(L+.034,0,hood-.695,.286,.059,0,6,24)
    plate(L-.24,0,1.804,.66,2*W-.35,.61,3,.158)
    plate(L+.112,0,1.81,.108,2.63,.416,14,.041)
    for s in sides:
        for j in range(4):
            plate(L+.185,s*(.36+j*.266),1.795,.05,.17,.247,4)
        rail([(L-.3,1.858*s,1.77),(L+.37,1.858*s,1.77),(L+.37,1.858*s,1.414),
              (L-.23,1.858*s,1.414)],.091,6)
        lightbar(L-.35,s*(W-.671),hood-.681)
        for woff,off,ink in [(.12,.015,4),(.244,.062,7)]:
            b=belt-.02+woff*.48
            t=top+.024-woff*.49
            sidewall(s*(W-.168)*.484,W-.19-woff,[(cowl+off-.62*(b-belt),b),
                    (cowl+off-.62*(t-belt),t),(cowl+off-.62*(t-belt)-.08,t),
                    (cowl+off-.62*(b-belt)-.08,b)],ink)
        rod((cowl+.104,s*.27,belt+.041),(cowl-.144,s*1.51,belt+.42),.04,4)
        plate(cowl-.766,s*1.38,top+.081,.67,2.411,.102,1,.046)
        # Multi-piece doors, raised hinge barrels and framed vision blocks.
        coords=([1.02,-1.316] if scout else [1.131,-1.466,-3.79])
        for j,x in enumerate(coords):
            y=s*(W-.12)
            width=2.255 if j<2 else 1.728
            lo=1.744 if j<2 else 3.074
            for off,dec,c in [(0,0,3),(.057,.106,0)]:
                plate(x,y+s*off,(lo+top-.1)/2,width-dec,.089,top-.1-lo-dec,c,.041)
            for off,d,c in [(.104,0,1),(.152,.109,4),(.179,.197,7)]:
                plate(x,y+s*off,(top+belt)/2,width*.688-d,.051,top-belt-.28-d,c,.022)
            if j<2:
                for z in (2.098,3.223):
                    plate(x+width*.476,y+s*.132,z,.352,.119,.165,1)
                    disk(x+width*.466,y+s*.216,z,.047,.247,2,6)
                plate(x-width*.347,y+s*.136,belt-.269,.412,.13,.113,3)
                plate(x,y-s*.091,1.458,width-.156,.973,.144,3,.069)
                for k in range(8):
                    plate(x+(k-3.5)*.211,y+s*.243,1.541,.056,.37,.046,6)
        label(s,1.093,W+.009,2.711,.297)
        outer=s*(W+.67)
        rail([(2.16,s*W,3.69),(2.39,outer,3.92),(2.33,outer,top-.324),(1.89,s*W,top-.29)],.049,4)
        plate(2.331,outer,top-.86,.226,.55,.868,4,.087)
        plate(2.212,outer,top-.86,.052,.452,.75,6)
        for k in range(3):
            disk(-5.31,s*(W-.076),3.35+.134*k,.066,2.379,0,1)
        tail_lamps(rear-.036,s*1.935,3.422)
        rear_door(rear-.032,s*.852,3.152,1.649,2.44 if scout else 3.1)
    if scout:
        mast(-1.282,0,H+.107,1.55)
        whip(-1.86,1.93,H+.095,3.24)
    plate(rear-.048,0,1.567,.51,W*1.908,.354,1,.072)



def hull():
    # Six- and eight-wheel hulls, short tracked carriers and low sloped decks.
    nose = L-(1.33 if six else 2.86 if wide else 3.33 if key.startswith('ZBD') else 2.04)
    deck = H
    if key=='ZBD86A':
        nose-=1.28
    waist=R*2+.123 if not tracked else 2.38
    shoulder=waist+.61
    aft=-L+.239
    topw=W-(.663 if six else .46 if tracked else .293)
    def tier(x,b,w,z,r):
        return [(x,-w+r,z),(x,w-r,z),(x-r,w,z),(b+r,w,z),(b,w-r,z),
                (b,-w+r,z),(b+r,-w,z),(x-r,-w,z)]
    loft([tier(L-1.87,aft+.695,W*.666,1.15 if not tracked else .89,.458),
          tier(L-.15,aft,W*.745,shoulder-.04,.35)],1)
    loft([tier(L-.41,aft,W-.09,waist,.34),tier(L,aft-.13,W,shoulder,.27),
          tier(L-.096,aft-.13,W,shoulder+.247,.27),
          tier(nose,aft,topw,deck,.191)],0)
    plate((nose+aft)/2,0,deck+.041,nose-aft,2*topw,.107,0,.22)
    # Inclined nose plate, recessed seams, hinge pairs.
    a=L-.094
    b=nose
    z=shoulder+.23
    sidewall(0,2*topw-.43,[(a+.116,z+.064),(b+.007,H+.064),
                            (b+.007,H-.074),(a+.116,z-.074)],14)
    for f in (.196,.817):
        x=a+(b-a)*f
        h=z+(H-z)*f
        disk(x,0,h+.132,.04,1.66*topw,1,1)
        for s in sides:
            disk(x,s*topw*.689,h+.137,.076,.52,1,6)
    for s in sides:
        lightbar(L-.41,s*(W-.878),shoulder+.43)
        rail([(L-.17,s*(W-.354),shoulder+.079),(L-.17,s*(W-.354),shoulder+.81),
              (L-.17,s*(W-1.379),shoulder+.81),(L-.17,s*(W-1.379),shoulder+.221)],.044,1)
        y=s*W
        tail_lamps(aft-.196,s*(W-.822),shoulder+.189)
        rail([(aft-.181,s*(W-.976),waist+.12),(aft-.486,s*(W-.976),waist+.06),
              (aft-.486,s*(W-1.506),waist+.06),(aft-.147,s*(W-1.506),waist+.12)],.055,6)
        # Broken side skirts with bolts, hinged service panels and lifting eyes.
        panels=7 if wide else 6
        span=(L*2-1.271)/panels
        for j in range(panels):
            x=aft+.48+span*(j+.5)
            plate(x,y,waist+.309,span-.034,.115,.704,14 if key=='ZBD04A' else 0,.04)
            for side in sides:
                disk(x+side*span*.399,y+s*.065,waist+.53,.047,.043,1,6,6)
            if j%2:
                rail([(x-.211,y+s*.04,waist+.117),(x-.211,y+s*.153,waist+.255),
                      (x+.211,y+s*.153,waist+.255),(x+.211,y+s*.041,waist+.116)],.032,1)
        x=-2.777 if six else -3.186 if tracked else -3.932
        offset=.18 if tracked else .091
        plate(x,y+s*offset,waist+.369,2.6,.101,.773,1)
        label(s,x,W+offset+.056,waist+.363,.332)
        # Faceted upper side doors follow the sloped hull.
        for j in range(4 if wide else 3):
            cx=aft+1.21+j*(1.96 if tracked else 2.07)
            z0=shoulder+.39
            z1=H-.18
            d=(z0-shoulder-.247)/(H-shoulder-.247)
            def rim(t):
                z=z0+(z1-z0)*t
                p=s*(W+.043-(W-topw)*(z-shoulder-.247)/(H-shoulder-.247))
                return [(cx-.761,p,z),(cx+.761,p,z),(cx+.761,p-s*.071,z),(cx-.761,p-s*.071,z)]
            loft([rim(0),rim(1)],0)
            disk(cx,s*(W+.055-(W-topw)*d),z0,.061,.53,0,6)
            if j<3:
                y0=s*(topw+.035+(W-topw)*.544/(H-shoulder-.247))
                plate(cx,y0,H-.543,.746,.126,.266,1,.036)
                plate(cx,y0+s*.067,H-.526,.565,.073,.134,7)
            for v in sides:
                disk(cx+v*.55,s*(topw+.122),H-.203,.062,.268,0,1)
        for j in range(3):
            u=aft+.88+j*1.99
            rail([(u,topw*s,H-.13),(u,s*(topw-.083),H+.215),
                  (u+.48,s*(topw-.083),H+.215),(u+.48,topw*s,H-.13)],.043,1)
    if tracked:
        for s in sides:
            plate(-.136,s*(W-.49),2.625,L*2-.57,1.218,.371,1,.073)
            for j in range(3):
                plate(-.164,s*(W+.131),2.49+.133*j,L*2-1.04,.059,.054,14)
            for x in axles[::2]:
                disk(x,s*(W-.49),2.004,.246,.227,1,6)
            plate(-L+.44,s*(W-.63),2.053,.122,1.21,1.02,4)
    if six:
        for s in sides:
            # Twin windows in a separate forward cabin.
            y=1.149*s
            plate(nose-.526,y,H+.063,1.538,1.899,.219,1,.117)
            for w,off,ink in [(2.113,.046,1),(1.917,.122,4),(1.76,.184,7)]:
                low=shoulder+.61+off
                high=H-.043-off
                def slope(h):
                    return nose+.192+off+(H-h)*(L-.094-nose)/(H-shoulder-.23)
                sidewall(y,w,[(slope(low),low),(slope(high),high),
                               (slope(high)-.253,high),(slope(low)-.253,low)],ink)
            plate(nose+.362,y,H+.061,1.055,2.078,.127,1,.026)
            cover(nose-.711,y,H+.182,1.084,1.207)
            rod((slope(shoulder+.515)+.072,y-.543,shoulder+.515),
                 (slope(H-.401)+.072,y+.27,H-.401),.027,4)
        slats(nose-2.21,1.281,H+.081,1.257,1.762,8)
        slats(nose-2.21,-1.281,H+.081,1.257,1.762,8)
    else:
        hatch(nose-1.22,1.38,H+.078,.751)
        slats(nose-1.62,-1.301,H+.094,2.712,2.082,15)
        if tracked:
            slats(nose-3.386,-1.657,H+.101,.621,1.441,5)
        else:
            disk(nose-.463,-2.777,H+.39,.174,.72,2,1)
            rod((nose-.463,-2.777,H+.69),(nose-.233,-2.777,H+.934),.172,1)
        for side in sides:
            y=side*(topw-.261)
            rail([(nose-.6,y,H),(nose-.652,y+.163*side,H+.429),(nose-.379,y+.396*side,H+.818)],.044,6)
            plate(nose-.37,y+.396*side,H+.833,.133,.552,.486,3,.044)
            plate(nose-.446,y+.396*side,H+.823,.042,.459,.395,7)
    if key=='Z89LOG':
        # Raised box body, double side access, roll-up doors and tied-down supplies.
        plate(-3.039,0,H+.618,7.334,5.244,1.209,0,.161,.132)
        for s in sides:
            for j in range(3):
                x=-5.345+j*2.304
                plate(x,s*2.618,H+.63,2.148,.123,1.016,1,.05)
                for k in range(6):
                    plate(x,s*2.689,H+.213+.149*k,1.989,.034,.112,14)
            rear_door(aft-.169,s*1.122,3.833,2.17,3.664)
            basket(-3.174,s*1.18,H+1.262,6.318,2.149,.907)
        return
    if command:
        length=7.86 if wide and key=='Z09CMD' else 9.21
        x=aft+length/2+.156
        height=1.345 if key=='Z10CMD' else .883
        plate(x,0,H+height/2,length,2*topw-.064,height,0,.231,.169)
        for s in sides:
            for j in range(4):
                plate(aft+1.42+j*1.65,s*(topw-.054),H+height*.51,1.393,.14,height*.731,1,.041)
                plate(aft+1.42+j*1.65,s*(topw+.024),H+height*.51,1.219,.051,height*.592,14)
            whip(aft+1.221,s*2.281,H+height,4.753+s*.59)
        if key=='Z10CMD':
            mast(x+1.814,.203,H+height,1.712)
            basket(x-1.748,.132,H+height+.056,3.59,3.761,.643)
        else:
            for s in sides:
                slats(x-.67,s*1.371,H+height,2.664,1.786,11)
                disk(x+2.508,s*1.715,H+height+.166,.516,.342,2,1,24)
                disk(x+2.508,s*1.715,H+height+.354,.49,.111,2,14,24)
    elif key=='Z09REC':
        plate(-6.28,0,H+.367,4.65,5.895,.725,0,.201,.088)
        mast(-5.803,.186,H+.729,2.351)
        whip(-8.06,2.294,H+.722,3.272)
        whip(-8.06,-2.294,H+.722,3.894)
        slats(-5.653,-1.788,H+.724,2.781,1.419,12)
    elif key=='ZSL10':
        plate(-5.237,0,H+.437,7.21,6.277,.818,0,.17,.193)
        for s in sides:
            panel(-5.141,s*1.459,H+.833,4.457,2.453)
            cover(-5.141,s*1.46,H+.946,3.011,2.042)
            whip(-8.236,s*2.423,H+.794,2.62)
    else:
        for s in sides:
            x=-L+1.756
            cover(x,s*1.354,H+.113,2.018 if tracked else 2.344,2.018)
            if key=='ZSD89':
                hatch(-2.864,s*1.16,H+.132,.837)
            if key=='ZBD04A' or key=='ZSL92B':
                basket(x+.19,s*(topw-.239),H+.123,2.169,.902,.696)
            if key=='ZBL09':
                slats(-5.167,s*1.89,H+.098,1.141,1.369,8)
        whip(aft+.52,2.312,H+.07,3.15)
    if key in ('ZBD86A','ZSL92','ZSL92B'):
        for s in sides:
            rear_door(aft-.156,s*.929,2.92,1.811,2.38)
    else:
        rear_door(aft-.173,0,3.22 if tracked else 3.53,3.332,2.693 if tracked else 3.24)
        for s in sides:
            plate(aft-.251,s*1.943,2.884,.16,.225,1.508,1,.041)
            for j in range(4):
                disk(aft-.344,s*1.973,2.347+j*.368,.066,.143,0,6)


def station():
    # Moving visual pieces use named game pivots, with no foreign passengers.
    small=style in ('light','shield')
    z=H+(.094 if not (jeep and command) else -.112)
    y=-.47 if style=='shield' else 0
    turn=pivot('Tourelle_01',(tx,y,z),base)
    radius=(.92 if small else 2.137 if style=='large' else 1.767)
    disk(tx,y,z+.084,radius,.204,2,3,40)
    disk(tx,y,z+.207,radius*.943,.148,2,14,40)
    for j in range(20):
        a=j*pi/10
        disk(tx+radius*.966*cos(a),y+radius*.966*sin(a),z+.191,.042,.059,2,6,6)
    if small:
        h=z+1.073
        for s in sides:
            plate(tx,y+.341*s,z+.573,.752,.205,.723,1,.071)
            disk(tx,y+.438*s,h,.203,.213,1,6,18)
            if style=='shield':
                sidewall(y+s*.628,.104,[(tx-.591,z+.324),(tx+.61,z+.324),
                         (tx+.458,z+1.60),(tx-.262,z+1.432)],0)
                plate(tx+.583,y+s*.496,h,.11,.653,1.109,14,.045)
        plate(tx-.372,y,z+.61,1.05,.416,.513,3,.091)
        if style=='light':
            plate(tx-.596,y+.553,z+.874,1.041,.665,.989,0,.083)
            disk(tx-.07,y+.59,h+.128,.172,.125,0,7,16)
    else:
        h=z+(1.286 if style=='large' else 1.121)
        a=radius
        if style=='round':
            disk(tx,y,z+.731,1.393,1.006,2,0,32)
            disk(tx,y,z+1.252,1.34,.095,2,1,32)
            for s in sides:
                disk(tx,y+1.243*s,z+.949,.666,.671,1,14,24)
                disk(tx,y+1.608*s,z+.949,.599,.109,1,1,24)
        else:
            def ring(size,t):
                return [(tx+u*size,y+w*size,z+t) for u,w in
                        [(1,.385),(.44,.907),(-.69,.923),(-1,.633),(-1,-.633),
                         (-.69,-.923),(.44,-.907),(1,-.385)]]
            loft([ring(a*.91,.252),ring(a*1.067,.826),ring(a*.824,1.592)],0,14)
            for s in sides:
                for j in range(5):
                    x=tx-.92+j*.374
                    disk(x,y+s*a*.979,z+.812,.051,.078,1,6,6)
                plate(tx-.224,y+s*a*.818,z+1.32,1.891,.152,.396,1,.039)
            basket(tx-a-.234,y,z+.56,1.04,2.89,.783)
        t=z+(1.33 if style=='round' else 1.602)
        hatch(tx-.416,y+.483,t,.607)
        panel(tx+.212,y-.764,t,1.003,.621)
        plate(tx+.437,y-.734,t+.317,.64,.639,.59,1,.066)
        plate(tx+.779,y-.734,t+.348,.072,.493,.302,7)
        whip(tx-1.054,y-.813,t,2.418)
        if style=='scout':
            plate(tx-.399,y-1.478,z+1.206,1.724,.774,.926,0,.138)
        if style=='large':
            hatch(tx-.703,y-.668,t,.537)
    bind(turn)
    root=pivot('Axe_Canon_01',(tx,y,h),turn)
    tip=pivot('Canon_01',(tx,y,h),root)
    end=tx+({'shield':2.736,'light':2.43,'single':6.618,'facet':6.3,
             'large':7.843,'round':5.327,'scout':5.936}[style])
    r=.087 if small else .192 if style=='large' else .122
    plate(tx+.367,y,h,1.104 if small else 2.728,.452 if small else .769,
          .348 if small else .669,1,.088)
    disk((tx+end)/2,y,h,r,end-tx,0,5,18)
    for f in [.42,.51,.86,.952]:
        disk(tx+(end-tx)*f,y,h,r*1.29,.094,0,6,16)
    disk(end-.053,y,h,1.185*r,.189,0,1,16)
    disk(end+.049,y,h,.861*r,.029,0,4,16)
    if style=='large':
        disk(tx+2.947,y-.438,h,.108,5.742,0,5,16)
    pivot('Fx_Tourelle1_Tir_01',(end,y,h),tip)
    pivot('Fx_Tourelle1_Tir_02',(end,y,h),tip)
    bind(tip)
    if dual:
        z=h+.801
        x=tx+.065
        y=-.796
        node=pivot('Tourelle_02',(x,y,z),turn)
        disk(x,y,z,.417,.161,2,3)
        bind(node)
        tilt=pivot('Axe_Canon_02',(x,y,z+.231),node)
        bar=pivot('Canon_02',(x,y,z+.231),tilt)
        plate(x,y,z+.231,.736,.37,.325,1,.032)
        disk(x+1.129,y,z+.231,.066,2.213,0,4)
        pivot('Fx_Tourelle2_Tir_01',(x+2.25,y,z+.231),bar)
        bind(bar)


def finish_chassis():
    for name,position in {'Fx_Stress_01':(L-1,0,H),'Fx_Stress_02':(-L+1,0,H),
                          'Fx_Incendie':(0,0,H),'Fx_Moteur':(L-2,0,H)}.items():
        pivot(name,position,base)
    for side,s in [('G',1),('D',-1)]:
        for node in ['Fx_Fumee_Chenille_','FX_Fumee_Roue_']:
            pivot(node+side+'1',(axles[-1],s*(W-.54),.135),base)
    bind(base)
    running_gear()


if __name__ == '__main__':
    configure(fleet[key])
    chassis()
    if jeep:
        utility()
    else:
        hull()
    finish_chassis()
    if style!='cargo':
        station()
    export(L,H+2.121)
