"""Original CHI miniatures for the second ground batch.

Blender 4.5 background: -P prepare_armor.py -- Z96A --bridge
All coordinates are stylised scene units. No crew or detachable stores in these meshes.
"""
from math import pi, sin, cos
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vehicle_art import (key, pivot, loft, plate, disk, rod, rail, sidewall,
                         bind, cover, export)
from prepare_carriers import (configure, chassis, finish_chassis, slats, label, panel,
                              basket, lightbar, tail_lamps, rear_door, whip, hatch, sides)

# Authoring dimensions, axle centres, roof centre and silhouette.
fleet = {
    'Z96':    (8.06,3.84,3.70,.936,(5.13,3.01,1.01,-1.01,-3.08,-5.17), .42,'round'),
    'Z96A':   (8.19,3.95,3.81,.95,(5.26,3.17,1.04,-1.02,-3.11,-5.23), .48,'cheek'),
    'Z96B':   (8.38,4.00,3.77,.92,(5.41,3.24,1.09,-1,-3.17,-5.34), .33,'sprint'),
    'Z99':    (9.13,4.12,3.96,1.01,(6,3.56,1.23,-1.16,-3.54,-5.97), .11,'wedge'),
    'Z99B':   (9.38,4.21,4.13,1.02,(6.2,3.73,1.33,-1.10,-3.61,-6.11), .38,'block'),
    'Z100':   (8.77,4.29,4.24,.974,(5.81,3.44,1.12,-1.24,-3.52,-5.74),-.18,'low'),
    'Z100FS': (8.83,4.17,4.34,.97,(5.84,3.56,1.26,-1.13,-3.43,-5.81),-.61,'twin'),
    'ZTL11':  (9.65,3.68,5.30,1.48,(6.44,2.69,-2.57,-6.52),-.28,'wheel'),
    'ZTD05':  (9.95,3.99,5.39,.936,(5.84,3.52,1.21,-1.04,-3.35,-5.69),-.84,'surf'),
    'ZBD05':  (9.78,3.94,5.58,.924,(5.82,3.61,1.29,-1.05,-3.39,-5.62),-1.33,'marine'),
    'ZBD05A': (9.93,4.03,5.68,.929,(5.89,3.62,1.32,-1.07,-3.38,-5.76),-1.61,'marine2'),
    'ZBD04':  (8.25,3.60,4.61,.891,(5.26,3.13,1.01,-1.08,-3.21,-5.19),-.63,'dome'),
    'ZBD03':  (7.05,3.29,4.04,.816,(4.21,2.11,-.03,-2.08,-4.12),-.42,'air'),
    'VN20':   (9.51,4.32,5.30,.99,(6.33,3.85,1.36,-1.17,-3.65,-6.16),-.88,'heavy'),
    'Z92FS':  (7.85,3.22,5.37,1.36,(5.10,-.72,-4.98),-1.37,'short'),
    'PLZ05':  (9.37,3.95,4.48,.99,(6.04,3.75,1.49,-.73,-3.12,-6.09),-2.13,'tall'),
    'PLZ05B': (9.87,4.09,4.59,.94,(6.74,4.56,2.36,.18,-2.01,-4.27,-6.64),-2.51,'deep'),
    'PLL09':  (9.62,3.71,5.49,1.47,(6.35,2.49,-2.58,-6.48),-1.73,'octagon'),
    'PLZ89':  (8.13,3.47,4.07,.88,(5.34,2.98,.93,-1.07,-3.08,-5.13),-2.16,'drum'),
    'PLZ07':  (8.56,3.72,4.39,.907,(5.55,3.41,1.24,-.95,-3.08,-5.54),-2.31,'cab'),
}
base = configure(fleet[key])
L,W,H,R,axles,tx,style = fleet[key]
modern = style in ('low','twin')
tank = key.startswith(('Z96','Z99','Z100'))
marine = key in ('ZTD05','ZBD05','ZBD05A')
wheels = len(axles)<5
support = key.startswith('PL')
secondary = tank or style in ('wheel','surf','short','tall','deep','octagon')
waist = 2*R+.13 if wheels else 2.37
bow = L-(3.83 if marine else 3.28 if tank else 2.38 if wheels else 3.04)
rear = -L+.13
edge = W-(.18 if modern or marine else .34)


def tier(front,back,width,z,cut,tail=.24):
    return [(front,-width+cut,z),(front,width-cut,z),(front-cut,width,z),
            (back+tail,width,z),(back,width-tail,z),(back,-width+tail,z),
            (back+tail,-width,z),(front-cut,-width,z)]


def grip(x,y,z,s):
    rail([(x-.26,y,z),(x-.24,y+.129*s,z+.077),
          (x+.24,y+.129*s,z+.077),(x+.26,y,z)],.031,6)


def locker(x,y,z,l,w,h,s):
    plate(x,y,z,l,w,h,0,.052,.022)
    a=y+s*w/2
    plate(x,a,z,l-.092,.064,h-.093,1)
    plate(x,a+s*.034,z,l-.16,.045,h-.16,14)
    for i in sides:
        disk(x+i*l*.32,a+s*.056,z-h*.38,.044,.21,0,6,8)
    grip(x,a+s*.047,z+h*.206,s)


def trim():
    # Segmented valances and soft-edged mudguards. The track belt is a separate mesh.
    for s in sides:
        y=s*W
        low={'sprint':2.21,'low':1.25,'twin':1.34,'heavy':1.65,
             'block':1.46,'round':1.74,'cheek':1.61,'wedge':1.55}.get(style,2.41)
        high=H-.04 if modern else waist+.74
        start=rear+.21
        stop=L-(2.29 if marine else .62)
        count=8 if modern or key.startswith('Z99') else 6 if tank else 7
        step=(stop-start)/count
        plate((stop+start)/2,y,high-.14,stop-start,.16,.31,1,.052)
        for j in range(count):
            x=start+step*(j+.5)
            g=step*.489
            h=low+(.26 if j==0 and tank else .0)
            tip=.22 if tank and not modern else .074
            sidewall(y,.147,[(x-g,h+tip),(x,h),(x+g,h+tip),(x+g,high),(x-g,high)],0)
            for k in sides:
                disk(x+k*g*.74,y+s*.094,high-.123,.046,.064,1,6,8)
            if tank:
                if not modern:
                    plate(x,y+s*.083,h+.49,.278,.042,.268,3)
                    plate(x,y+s*.113,h+.487,.141,.049,.164,4)
                else:
                    plate(x,y+s*.072,high-.47,step-.144,.098,.76,0,.034)
                    grip(x,y+s*.113,high-.52,s)
            elif j%2==1:
                grip(x,y+s*.077,high-.41,s)
        if style=='heavy':
            for q in range(7):
                plate(-1.12,y+s*.194,1.53+.194*q,13.72,.128,.082,1)
            for i in range(9):
                plate(-7.69+i*1.64,y+s*.126,2.12,.088,.139,1.33,5)
        if tank and not modern:
            for j in range(4):
                x=rear+1.34+2.003*j
                locker(x,s*(W-.539),H-.203,1.965,1.13,.647,s)
            # Rolled front corners with separate stiffening strips.
            for j in range(6):
                a,b=j*pi/12,(j+1)*pi/12
                x=L-1.08
                z=waist+.239
                sidewall(s*(W-.604),1.346,[(x+r*sin(t),z+r*cos(t))
                         for t,r in [(a,.862),(b,.862),(b,.959),(a,.959)]],14)
                for v in (-.415,0,.415):
                    rail([(x+.969*sin(t),s*(W-.617)+v,z+.969*cos(t)) for t in [a,b]],.033)
        if not tank:
            x=-L*.46
            z=waist+.421
            a=W+(.35 if style=='heavy' else .249)
            plate(x,s*(a-.054),z,2.45,.118,.714,1,.034)
            label(s,x,a+.009,z,.392)


def nose():
    x0=L-.08
    z0=waist+(.277 if tank else .591)
    # Flat clean top with separate flanges, access seams and raised latches.
    loft([tier(L-1.79,rear+.52,W*.646,1.11 if wheels else .85,.49),
          tier(L-.27,rear,W*.733,waist+.24,.41)],1)
    loft([tier(L-.37,rear,W-.051,waist,.319),
          tier(x0,rear-.065,W,z0,.239),
          tier(bow,rear,edge,H,.30)],0)
    plate((bow+rear)/2,0,H+.037,bow-rear,2*edge,.095,0,.24)
    def rise(x):
        return H+(z0-H)*(x-bow)/(x0-bow)
    def slope(x1,x2,y,w,offset,ink):
        sidewall(y,w,[(x,rise(x)+offset+dz) for x,dz in
                      ((x1,0),(x2,0),(x2,.085),(x1,.085))],ink)
    if marine:
        slope(bow,x0,0,2*edge-.37,.026,0)
        sidewall(0,2*edge-.176,[(L-2.83,1.37),(L+.91,H-.345),
                                 (L+.91,H-.18),(L-2.87,1.642)],1)
        for s in sides:
            sidewall(s*(edge-.142),.205,[(L-2.79,1.62),(L+.865,H-.229),
                                          (L-2.75,H-.219)],0)
        plate(L-.83,0,H-.172,3.65,2*edge-.097,.126,0,.122)
        disk(L-2.61,0,H-.093,.082,edge*1.89,1,5)
        for s in sides:
            for j in range(4):
                disk(L-2.612,s*(.45+.81*j),H-.088,.115,.392,1,6)
            rail([(L-2.77,s*(edge-.205),H-.01),(L+.81,s*(edge-.205),H-.055)],.046)
    else:
        count=6 if key.startswith('Z99') else 4 if style in ('cheek','sprint','heavy') else 1
        w=(2*edge-.51)/count
        for i in range(count):
            y=(i-(count-1)/2)*w
            slope(bow,x0,y,w-.036,.019,14 if i%2 else 0)
            if count>1:
                for j in range(3):
                    x=bow+.23+j*.77
                    slope(x,x+.744,y,w-.063,.117,0)
                    for t in sides:
                        disk(x+.348,y+t*w*.36,rise(x+.348)+.218,.044,.044,2,6,6)
        for s in sides:
            x=bow+.591
            rail([(x,s*1.67,rise(x)),(x,s*1.67,rise(x)+.34),
                  (x,s*2.18,rise(x)+.34),(x,s*2.18,rise(x))],.044,6)
    for s in sides:
        x=bow-.311 if marine else L-.624
        y=s*(edge-(1.281 if tank else .724))
        z=H+.277 if marine else rise(x)+.472
        plate(x-.054,y,z-.347,.623,1.084,.302,1,.068)
        lightbar(x,y,z)
        rail([(x+.17,y-.552,z-.24),(x+.17,y-.552,z+.411),
              (x+.17,y+.552,z+.411),(x+.17,y+.552,z-.24)],.041,1)
        tail_lamps(rear-.165,s*(W-.859),waist+.57)
        for x,t in [(rear,-1),(L-1.229,1)]:
            y=s*1.691
            rail([(x,y-.234,1.97),(x+.384*t,y-.234,1.82),
                  (x+.384*t,y+.234,1.82),(x,y+.234,1.97)],.063,6)


def deck():
    z=H+.093
    if tank:
        for s in sides:
            y=s*1.389
            slats(rear+1.57,y,z,2.721,2.42,14 if key.startswith('Z96') else 18)
            if not modern:
                disk(rear-.397,y,2.87,.588,2.38,1,1,24)
                for d in (-1.08,-.636,.636,1.08):
                    disk(rear-.397,y+d,2.87,.621,.082,1,3,24)
            else:
                rear_door(rear-.093,y,2.89,2.47,1.71)
            for i in range(4 if modern else 3):
                x=rear+1.321+i*2.023
                cover(x,s*(edge-.493),z,1.927,.871)
        hatch(bow-.777,0,z,.626)
        if modern:
            for s in sides:
                cover(bow-.966,1.754*s,z,1.673,1.22)
                for j in range(3):
                    plate(bow-.247,s*(1.42+.324*j),z+.201,.266,.251,.21,7)
        return
    hatch(bow-.872,1.163,z,.661)
    slats(bow-1.27,-1.273,z,2.274,2.132,13)
    if support:
        rear_door(rear-.111,0,waist+.607,1.923,1.826)
        panel(bow-2.88,-1.328,z,.762,2.034)
        for s in sides:
            plate(rear-.219,s*2.096,2.243,.427,.799,1.807,1,.067)
            for n in range(4):
                disk(rear-.461,s*2.096,1.581+n*.43,.069,.671,1,6)
    elif style!='surf':
        rear_door(rear-.125,0,(1.366+H)/2,2.98,H-1.546)
        for s in sides:
            cover(rear+1.421,s*1.168,z,2.39,1.731)
    if wheels or marine:
        for s in sides:
            for n in range(3):
                disk(rear-.214-n*.116,s*(W-.881),2.094,.55-.088*n,.156,0,[1,3,4][n],18)
            y=s*(W+.06)
            for j in range(2):
                x=-L+1.312+j*6.98
                rail([(x+i*.803,y+s*.096*sin(i*pi/8),H-.43-.635*sin(i*pi/8))
                      for i in range(9)],.051,15 if style=='marine' else 5)
                for t in (0,6.427):
                    disk(x+t,y,H-.43,.122,.199,1,6)
    if style=='heavy':
        for s in sides:
            for j in range(6):
                x=rear+1.391+j*2.041
                locker(x,s*(W-.145),H-1.084,1.99,.574,1.704,s)
                for i in range(7):
                    plate(x,s*(W+.206),H-1.391+i*.139,1.29,.07,.081,3)
    if style=='air':
        for s in sides:
            rail([(rear+.451,s*edge,z),(rear+.451,s*edge,z+.253),
                  (-1.97,s*edge,z+.253),(-1.97,s*edge,z)],.038)
    if style=='marine2':
        for s in sides:
            locker(rear+.687,s*2.567,H+.413,1.34,1.164,.893,s)
            for j in range(5):
                plate(rear-.038,s*2.567,H+.174+j*.136,.122,.931,.068,3)


def pod(x,y,z,r):
    disk(x,y,z+.21,r,.42,2,1,16)
    disk(x,y,z+.51,r*.76,.217,2,3,16)
    plate(x,y,z+.817,r*1.91,r*1.89,.683,0,.081,.045)
    plate(x+r*.931,y,z+.867,.131,r*1.629,.453,3)
    for s in sides:
        disk(x+r*1.097,y+s*r*.334,z+.854,r*.291,.081,0,7,16)
        disk(x+r*1.19,y+s*r*.334,z+.87,r*.159,.037,0,8,12)


def fittings():
    """Rim fasteners, tie-downs and tow lines belong to the fixed hull."""
    for s in sides:
        rim=s*(edge-.192)
        for j in range(16):
            x=rear+.589+j*(bow-rear-1.17)/15
            disk(x,rim,H+.104,.051,.061,2,6,6)
        if not tank:
            for i in range(4):
                x=rear+.87+i*(bow-rear-1.79)/3
                rail([(x-.241,rim,H+.054),(x-.241,rim,H+.269),
                      (x+.241,rim,H+.269),(x+.241,rim,H+.054)],.037,6)
            for i in range(3):
                plate(rear+.051+i*.331,s*2.059,H+.149,.191,.883,.151,1,.052)
        if not wheels:
            for j in range(len(axles)-1):
                x=(axles[j]+axles[j+1])/2
                disk(x,s*(W-.673),1.989,.28,.792,1,5,16)
                disk(x,s*(W-.242),1.989,.191,.088,1,1,12)
        if tank:
            y=s*(edge-1.198)
            rail([(1.936,y,H+.111),(3.21,y,H+.172),
                  (bow-.731,y,H+.137),(bow-.297,y-.131*s,H+.131)],.055,5)
            for x in (2.338,3.361,bow-.883):
                plate(x,y,H+.162,.158,.311,.183,1,.054)
        elif marine or style=='heavy':
            for j in range(6):
                v=1.219+j*.26
                plate(rear+.051,s*v,waist+.442,.304,.174,.929,1,.038)
        else:
            rail([(bow-.713,rim,H+.107),(bow-.591,rim+s*.243,H+.491),
                  (bow-.377,rim+s*.391,H+.957)],.04,6)
            plate(bow-.366,rim+s*.391,H+.986,.126,.519,.461,3,.039)
            plate(bow-.438,rim+s*.391,H+.987,.049,.436,.351,7)


def tiles(x,y,z,s,l,h,n):
    for i in range(n):
        u=x+(i-(n-1)*.5)*l/n
        plate(u,y,z,l/n-.032,.233,h,0,.061,.042)
        for t in sides:
            disk(u+t*l/n*.324,y+.135*s,z+h*.31,.047,.049,1,6,6)


def upper_tank(z):
    x=tx
    length,width,height = {
        'round':(2.74,2.64,1.96),'cheek':(3.16,2.81,1.966),'sprint':(3.31,2.85,1.86),
        'wedge':(3.67,3.02,2.116),'block':(3.43,3.19,2.19),
        'low':(2.93,2.879,1.841),'twin':(2.73,2.673,1.928)}[style]
    t=z+height
    aft=x-(3.58 if modern else 3.013)
    if style=='round':
        def oval(r,h):
            return [(x+r*length*cos(i*pi/14),r*width*sin(i*pi/14),z+h) for i in range(28)]
        loft([oval(.91,.06),oval(1,.68),oval(.961,1.15),oval(.773,height)],0)
    else:
        loft([tier(x+length-.534,aft,width-.33,z+.068,.807),
              tier(x+length,aft,width,z+.726,1.02 if modern else 1.448,.566),
              tier(x+length-(.59 if style=='block' else 1.285),aft+.174,width-.484,t,.861,.644)],0)
    for s in sides:
        y=s*width
        if not modern and style!='round':
            # A separate faceted cheek on each side, with clipped outside corners.
            a=length+(.72 if style=='wedge' else .276)
            def wing(f,b,h):
                return [(x+u,s*v,z+h) for u,v in
                        [(f,.678),(f-.256,1.941),(f-1.336,b),(0,b),(.062,.753)]]
            loft([wing(a-.508,width+.087,.191),wing(a,width+.326,.877),
                  wing(a-(.453 if style=='block' else 1.069),width+.042,height-.162)],0)
            for n in range(4):
                disk(x+a-1.606-n*.281,y+s*.247,z+.897,.059,.244,1,6,8)
        if modern:
            tiles(x-1.06,y-.116*s,z+.924,s,3.968,1.094,3)
            plate(x-1.209,y+s*.035,z+.949,2.492,.113,.74,1)
            label(s,x-1.209,width+.109,z+.952,.397)
            if style=='twin':
                locker(x-1.002,y+s*.121,t+.003,2.761,.92,.661,s)
        else:
            for i in range(3):
                u=x-3.912+i*1.205
                locker(u,y-s*.379,z+1.054,1.171,1.009,1.437,s)
            if style=='round':
                for i in range(5):
                    plate(x-2.988,y+s*.219,z+.413+.246*i,3.19,.087,.073,5)
            plate(x-3.103,y+s*.296,z+1.10,2.697,.09,.924,1,.034)
            label(s,x-3.103,width+.36,z+1.101,.451)
        if style in ('block','sprint'):
            for j in range(3):
                plate(x-.42+j*.58,s*1.653,t+.084,.553,1.019,.152,14,.057)
        if style!='round':
            for j in range(4):
                disk(x-2.54+j*.629,s*(width-.516),t-.04,.065,.119,2,6,8)
        whip(x-2.177,s*1.538,t,3.81 if s==1 else 2.771)
    if modern:
        panel(aft+.766,0,t,1.11,2.37)
        pod(x+.094,1.106,t,.445)
        pod(x+.547,-1.163,t,.353)
        for j in range(5):
            disk(aft-.051,-1.204+j*.602,z+.911,.119,.218,0,4,10)
    else:
        basket(x-3.996,0,z+.313,1.859,4.186,1.144)
        hatch(x-.691,1.029,t,.672)
        hatch(x-.861,-1.044,t,.63)
        pod(x+.466,-1.092,t,.427)
        if key.startswith('Z99'):
            pod(x-2.116,.002,t,.502)
            for s in sides:
                for j in range(6):
                    plate(x-2.869+j*.874,s*1.872,t+.028,.793,.612,.092,0,.042)
        if style=='sprint':
            slats(x-2.34,0,t,.961,1.722,7)
    return t


def upper_box(z):
    x=tx
    # Different roof profiles, side access doors, boxes and rails per silhouette.
    a,b,w,h={
        'wheel':(2.88,3.151,2.693,2.123),'surf':(3.012,3.03,2.732,2.141),
        'marine':(2.141,2.101,2.019,1.451),'marine2':(2.145,2.378,2.247,1.736),
        'air':(1.844,1.91,1.673,1.364),'dome':(1.984,2.087,2.056,1.597),
        'heavy':(2.439,2.411,2.379,1.924),'short':(2.211,2.334,2.107,1.609),
        'tall':(3.486,4.618,3.124,3.638),'deep':(3.716,4.779,3.312,3.457),
        'drum':(2.494,2.703,2.537,1.977),'cab':(2.813,2.902,2.788,2.287),
        'octagon':(2.631,2.921,2.579,2.072)}[style]
    tall=style in ('tall','deep')
    t=z+h
    if style in ('dome','drum'):
        loft([[(x+cos(i*pi/14)*a*r,sin(i*pi/14)*w*r,z+dz) for i in range(28)]
              for dz,r in [(0,1),(.383,1),(h,.851)]],0)
    else:
        bevel=.57 if tall else .742
        top=.143 if tall else .39
        loft([tier(x+a-.14,x-b,w-.126,z,bevel,.43),
              tier(x+a,x-b,w,z+h*.356,bevel,.374),
              tier(x+a-.462,x-b+.097,w-top,t-.432,bevel,.324),
              tier(x+a-.691,x-b+.31,w-top-.229,t,bevel,.483)],0)
    if tall:
        rear_door(x-b-.071,0,z+1.494,1.982,2.679)
        for s in sides:
            locker(x-b-.477,s*1.823,z+1.858,1.41,1.403,2.364,s)
            for j in range(3):
                u=x-b+1.596+j*1.993
                locker(u,s*(w-.041),z+1.538,1.904,.238,2.152,s)
                for i in range(3):
                    disk(u-.737,s*(w+.138),z+.952+.58*i,.069,.208,2,6)
            if style=='deep':
                tiles(x-b+.693,s*(w+.031),z+2.876,s,2.168,.737,2)
                slats(x-2.283,s*1.426,t,2.34,1.369,12)
            else:
                basket(x-2.738,s*1.329,t,2.234,1.472,.663)
            rail([(x-1.327,(w-.482)*s,t-.44),(x-1.327,w*s,t+.138),
                  (x+1.966,w*s,t+.138),(x+1.966,(w-.482)*s,t-.44)],.046)
            for i in range(3):
                u=x+1.433+i*.313
                disk(u,s*1.082,t+.184,.104,.246,2,6)
            plate(x+2.269,s*1.373,t+.086,.867,1.051,.166,1,.044)
            disk(x+2.269,s*1.373,t+.23,.344,.193,2,0,20)
    else:
        if style in ('wheel','surf','cab','octagon'):
            basket(x-b-.592,0,z+.643,1.525,3.917,.994)
        elif style=='heavy':
            for s in sides:
                locker(x-1.292,s*w,z+.822,2.12,.894,1.423,s)
        elif style in ('marine2','air'):
            plate(x-b-.196,0,z+.786,.657,2.062,1.029,1,.106)
            for i in range(6):
                plate(x-b-.557,0,z+.416+i*.142,.089,1.78,.051,5)
        elif style=='short':
            for s in sides:
                tiles(x-.26,s*w,z+.611,s,2.55,.759,3)
        for s in sides:
            if style=='marine2':
                plate(x+.271,s*(w-.166),z+h*.665,.904,.175,.539,1,.034)
                plate(x+.271,s*(w-.042),z+h*.665,.742,.081,.368,7)
            elif style in ('cab','drum','surf','wheel','octagon'):
                for j in range(2):
                    u=x-.845+j*.723
                    disk(u,s*w,z+.713,.071,.163,1,6,8)
                rail([(x-1.46,s*(w-.262),z+1.032),(x-1.461,s*(w+.169),z+1.14),
                      (x+.606,s*(w+.169),z+1.14),(x+.606,s*(w-.104),z+.944)],.034)
    hatch(x-.424,.663,t,.598 if a>2 else .489)
    pod(x+.08,-.743,t,.316 if w<2.5 else .415)
    whip(x-b+.971,-.738,t,2.696)
    if tall or style in ('marine2','heavy','surf'):
        whip(x-b+.766,1.193,t,3.104)
    if style=='dome':
        hatch(x-.604,-.79,t,.51)
    return t


def animate():
    z=H+.249
    turn=pivot('Tourelle_01',(tx,0,z),base)
    for i,r in enumerate((1.531,1.663,1.522)):
        disk(tx,0,z-.096+i*.093,r,.121,2,[3,1,5][i],32)
    t=upper_tank(z) if tank else upper_box(z)
    bind(turn)
    h=z+(t-z)*(.538 if style!='twin' else .66)
    tilt=pivot('Axe_Canon_01',(tx,0,h),turn)
    geo=pivot('Canon_01',(tx,0,h),tilt)
    length={'round':12.62,'cheek':12.85,'sprint':13.18,'wedge':14.36,'block':14.033,
            'low':12.79,'twin':8.86,'wheel':12.15,'surf':12.81,'marine':7.822,
            'marine2':8.23,'air':6.372,'dome':7.501,'heavy':8.363,'short':7.142,
            'tall':17.1,'deep':17.98,'octagon':10.73,'drum':10.363,'cab':10.94}[style]
    r=.248 if tank or support else .203 if style in ('surf','wheel','dome') else .121
    pairs=style in ('twin','dome')
    x=tx
    plate(x+1.48,0,h,3.134,1.283,1.14,1,.173,.092)
    for i in range(2 if pairs else 1):
        y=(i-.5)*.614 if pairs else 0
        dist=length-(i*1.793 if style=='dome' else 0)
        radius=r*(.578 if i and style=='dome' else .62 if style=='twin' else 1)
        for start,end,scale,color in [(0,.326,1.533,1),(.321,.998,1,0),(.981,1,1.213,5),
                                      (.45,.55,1.234,14),(.999,1.002,.878,4)]:
            disk(x+dist*(start+end)/2,y,h,radius*scale,dist*(end-start),0,color,20)
        for f in (.329,.343,.449,.551,.808,.916):
            disk(x+dist*f,y,h,1.203*radius,.087,0,6,18)
        if support:
            for n in range(6):
                disk(x+dist-.846+.146*n,y,h,1.265*radius,.069,0,1,16)
    for i in (1,2):
        pivot(f'Fx_Tourelle1_Tir_0{i}',(x+length,0,h),geo)
    bind(geo)
    if secondary:
        u,v=x-.49,-.034 if modern else .976
        if not modern:
            u-=1.117
        axis=pivot('Tourelle_02',(u,v,t),turn)
        disk(u,v,t+.136,.391,.272,2,3,18)
        disk(u,v,t+.411,.311,.312,2,1,14)
        for s in sides:
            plate(u,v+s*.276,t+.708,.461,.109,.638,1,.056)
        if modern:
            plate(u,v-.696,t+.731,.972,.622,.777,0,.068)
            plate(u+.483,v-.706,t+.758,.123,.516,.467,7)
        bind(axis)
        q=t+.866
        tilt2=pivot('Axe_Canon_02',(u,v,q),axis)
        small=pivot('Canon_02',(u,v,q),tilt2)
        plate(u,v,q,1.068,.337,.408,5,.047)
        disk(u+1.449,v,q,.065,2.102,0,4,12)
        disk(u+.762,v,q,.096,.461,0,5)
        pivot('Fx_Tourelle2_Tir_01',(u+2.498,v,q),small)
        bind(small)
    return length


chassis()
nose()
trim()
deck()
fittings()
finish_chassis()
reach=animate()
export(max(L+.52,(L+tx+reach)*.403,(tx+reach)*.755),H+2.748)
