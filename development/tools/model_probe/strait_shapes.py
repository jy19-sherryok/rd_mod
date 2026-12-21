"""Original, metre-scale low-poly meshes for missing platforms and stores.
The family tables select silhouettes, running gear and fittings, never a unit donor.
"""
from strait_mesh import *
from weapon_targets.strait_catalog import *
from batch46_checks import audit
from math import sin,cos,pi
from rotary_scale import oriented_ids

class Model:
    def __init__(self):
        self.nodes={'Chassis':[None,[0,0,0]]}
        self.data=[]
        self.part='Chassis'

    def node(self,n,pos,p='Chassis'):
        self.nodes[n]=[p,list(map(float,pos))]
        return n

    def add(self,v,c):
        self.data.append((np.asarray(v,dtype='f'),c,self.part))

    def box(self,x,y,z,l,w,h,c,tilt=0):
        m=trimesh.creation.box([l,w,h])
        if tilt:m.apply_transform(trimesh.transformations.rotation_matrix(tilt,[0,-1,0]))
        self.add(m.triangles+[x,y,z],c)

    def tube(self,a,b,r,c,n=12):
        self.add(trimesh.creation.cylinder(radius=r,segment=[a,b],sections=n).triangles,c)

    def ball(self,pos,r,c):
        self.add(trimesh.creation.icosphere(subdivisions=2).triangles*r+pos,c)

    def loft(self,sections,c):
        # Ordered rings in any plane. Welded end caps with outward winding.
        v=np.asarray(sections,float)
        m,n=v.shape[:2]
        f=[]
        for i in range(m-1):
            for j in range(n):
                a=i*n+j;b=i*n+(j+1)%n
                f.extend([(a,b,a+n),(a+n,b,b+n)])
        for i in range(1,n-1):
            f.extend([(0,i+1,i),(-n,i-n,i+1-n)])
        tri=v.reshape(-1,3)[np.asarray(f)]
        if (np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*tri[:,0]).sum()<0:tri=tri[:,::-1]
        self.add(tri,c)

    def taper(self,x,y,z,l,w,h,c,s=.8,dx=0):
        self.loft([[(x+q*l*b/2+dx*a,y+q2*w*b/2,z+h*a) for q,q2 in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                   for a,b in [(0,1),(1,s)]],c)

    def ring(self,x,y,z,r,w,c):
        self.tube((x,y-w/2,z),(x,y+w/2,z),r,c,20)

    def save(self,k,kind,photo):
        v=np.concatenate([v for v,c,p in self.data])
        m=np.concatenate([np.full(len(v),c,int) for v,c,p in self.data])
        g=np.concatenate([np.full(len(v),p,'U32') for v,c,p in self.data])
        src=OUT/'in'/('design_'+k);src.mkdir(exist_ok=True)
        audit(v,m,k,src/'source',w=252,h=160)
        ids=oriented_ids(v)
        for sub in ([False,True] if kind=='air' and k not in PODS else [False]):
            key=('LGBU' if sub else 'BU')+k
            folder=OUT/key;folder.mkdir(exist_ok=True)
            i=ids[(g[ids]=='Gear')==sub]
            a=v[i].copy();parts=g[i].copy()
            nodes=self.nodes.copy()
            if sub:
                parts[:]='Chassis';nodes={'Chassis':nodes['Chassis']}
            elif len(set(parts))==1:
                nodes['Nose']=['Chassis',[0,0,0]]
                parts[a[:,:,0].mean(1)>np.median(a[:,:,0])]='Nose'
            uv=np.zeros((*a.shape[:2],2),'f')
            paint(key,kind,[],a,uv,m[i])
            np.savez(folder/'prepared.npz',v=a,t=uv,parts=parts)
            info=dict(key=key,kind=kind,source='design_'+k,photo=photo,nodes=nodes,scale=[1]*3,textures=0,
                      size=np.ptp(a,(0,1)).tolist(),exact_removed=len(v)-len(ids))
            (folder/'rig.json').write_text(json.dumps(info,indent=2))
            print('READY',key,len(i),np.round(info['size'],2),flush=True)

def fleet(k):
    _,l,w,ref=NAVY[k]
    a=Model();box=a.box;tube=a.tube;tap=a.taper
    sea=-3
    if k=='LCAC':
        tap(0,0,-.51,l*.94,w*.96,1.68,-1,1.05)
        box(0,0,1.3,l,w,.39,-2)
        for s in [-1,1]:
            for i in range(15):box(-11+.0+i*1.57,6.85*s,.52,1.46,.61,1.16,-1)
            tap(.1,5.45*s,1.48,17.2,3.1,2.5,sea,.96)
            tap(6.7,5.45*s,3.94,4.6,3,1.85,-4,1.02)
            box(6.7,5.45*s,5.83,4.84,3.2,.17,sea)
            for i in range(7):box(.67*i-4.7,7*s,3.11,.51,.14,1.3,-1)
            for j in range(32):
                t=j*pi/16;u=t+pi/16
                tube((-9,4*s+2.85*cos(t),4.27+2.85*sin(t)),(-9,4*s+2.85*cos(u),4.27+2.85*sin(u)),.27,sea)
            for j in range(5):
                t=j*2*pi/5
                tube((-9,4*s,4.27),(-9,4*s+2.4*cos(t),4.27+2.4*sin(t)),.19,-1)
            tube((-10.21,4*s,4.27),(-7.1,4*s,4.27),.64,-2)
            box(12.32*s,0,1.8,1.8,7,.4,sea,.52*s)
        return a.save(k,'sea',ref)
    z={'HUNTER':1.8,'KUANG':2.5,'TUO':3.8,'PAN':10.,'YUSHAN':9.5}.get(k,l*.043)
    def hull(length,width,y):
        rings=[]
        for t,b,h in [(-.5,.77,1),(-.43,.94,1),(-.24,1,1),(.14,1,1),(.31,.86,1.03),(.43,.43,1.12),(.5,.013,1.21)]:
            rings.append([(length*t+max(0,t-.30)*min(0,r)*.2*length,y+width*b*q*.5,z*r*h)
                       for q,r in [(-1,1),(-.97,.25),(-.83,-.31),(-.42,-.68),(.42,-.68),(.83,-.31),(.97,.25),(1,1)]])
        a.loft(rings,sea)
        a.loft([[(x,y0,zz+.014+j*.045) for x,y0,zz in [b[0] for b in rings]+[b[-1] for b in rings[::-1]]] for j in (0,1)],-2)
    if k=='TUO':
        for s in [-1,1]:hull(l,4.35,s*4.8)
        box(-3.21,0,z-.43,50,11,.9,sea)
    else:hull(l,3.65 if k=='HUNTER' else w,0)
    if k=='HUNTER':
        for s in [-1,1]:
            hull(14,1.1,5.81*s)
            for x in [-4,4]:box(x,s*3.2,z-.22,1.58,6,.42,sea)
        tap(-1,0,z,15,3,1.69,sea,.69)
        tap(3,0,z+1.67,4,2,2,sea,.6)
        for s in [-1,1]:tube((-6,s*.9,z+1.55),(-6,s*.9,z+4.75),.06,-1)
        tube((2,0,z+3.55),(2,0,z+6.8),.11,-1)
        box(2,0,z+6.88,.38,3,.21,sea)
        return a.save(k,'sea',ref)
    h=min(w*.21,3.35)
    def cabin(x,width,length,low,n,bridge=False):
        tap(x,0,low,length,width,n*h,sea,.84)
        top=low+n*h
        box(x,0,top,length*.86,width*.86,.14,-2)
        if bridge:
            tap(x+length*.17,0,top,length*.61,width*1.01,h*.86,sea,1.07)
            for j in range(-5,6):
                box(x+length*.49+.08,j*width*.088,top+h*.5,.17,width*.071,h*.34,-1)
            for s in [-1,1]:
                for j in range(5):
                    box(x+j*length*.086,s*width*.529,top+h*.5,length*.07,.18,h*.35,-4)
            top+=h*.86
            box(x+length*.17,0,top,length*.69,width*1.14,.22,sea)
        for s in [-1,1]:
            for j in range(int(length/1.47)):
                box(x-length*.412+j*1.23,s*width*.468,low+.42*h,.65,.17,h*.29,-4)
        return top
    def mast(x,base,height,lattice):
        if lattice:
            for s in [-1,1]:
                tube((x,h*.72*s,base),(x,0,base+height),.16,-2)
                for j in range(5):
                    b=j*height/6
                    tube((x,s*.72*h*(1-j/6),base+b),(x,0,base+b+height/6),.085,sea)
        else:tap(x,0,base,1.5*h,1.3*h,height*.66,sea,.48)
        a.part=a.node('Radar'+str(len(a.nodes)),(x,0,base+height*.88))
        tube((x,0,base),(x,0,base+height*1.11),.15,-1)
        for j in range(3):
            box(x,0,base+height*(.61+j*.14),.63,h*(2.61-j*.39),.23,-2)
        box(x,0,base+height*.96,.38,h*1.43,h*.48,-4)
        a.part='Chassis'
    def funnel(x,b,ht):
        tap(x,0,b,2.7*h,1.83*h,ht,sea,.79,-h*.41)
        box(x-h*.41,0,b+ht,2.16*h,1.55*h,.46,-1)
        for i in range(4):box(x-h*.24,0,b+.5*ht+i*.32,2.53*h,1.76*h,.11,-2)
    def gun(x,sign=1):
        r=h*.56
        base=z*(1.09 if sign==1 else 1)+.04
        tube((x,0,z-.12),(x,0,base+.42),r,-2)
        a.part=a.node('Axe_Tourelle_01' if sign>0 else 'Axe_Tourelle_02',(x,0,base+.4))
        tap(x,0,base+.35,r*2.11,r*1.85,r*1.23,sea,.74)
        n='01' if sign>0 else '02'
        a.part=a.node('Axe_Canon_'+n,(x,0,base+r),a.part)
        tip=(x+3.75*r*sign,0,base+1.55*r)
        tube((x,0,base+r),tip,.078*r,-2)
        a.node('Fx_Tourelle_'+n+'_Tir_01',tip,a.part)
        a.part='Chassis'
    if k=='PAN':
        b=cabin(-l*.26,w*.88,45,z,4,True)
        mast(-l*.24,b,12,True);funnel(-l*.33,b-h*.88,7)
        for x in [-7,29,54]:
            box(x,0,z+7,.98,w*.85,.81,sea)
            for s in [-1,1]:
                box(x,s*w*.36,z+6.56,1.18,1,13,sea)
                tube((x,s*w*.36,z+12.88),(x+6,s*w*.42,z),.15,-1)
                tube((x,s*w*.36,z+11),(x,s*w*.6,z+7),.36,-2)
        for i in range(11):box(6+i*.44,0,z+1,.22,w*.85,.45,-2)
    elif k=='YUSHAN':
        b=cabin(18,19,48,z,2.45,True)
        cabin(-18,18,32,z,2.13)
        mast(22,b,14,False);funnel(-9,z+h*2.46,8)
        for s in [-1,1]:
            box(-20,s*10,z+2.2,13,1.5,3.31,-2)
            a.ball((-9,s*5,z+10),1.92,-5)
        gun(.37*l)
    elif k in ('TUO','KUANG'):
        b=cabin(.096*l,.77*w,.32*l,z,1.58,True)
        mast(.10*l,b,3.4*h,False)
        for s in [-1,1]:
            for i in range(4 if k=='TUO' else 2):
                y=s*(i*.83+.57)
                tap(-.21*l,y,z,6.1,.81,1.18,-2)
                box(-.20*l,y,z+1.12,5.5,.71,.75,sea,.20)
        if k=='TUO':gun(.347*l)
    else:
        b=cabin(.131*l,w*.81,l*.201,z,2,True)
        aft=cabin(-.143*l,w*.78,l*.206,z,1.64)
        lattice=k in ('KIDD','CHENG')
        mast(.104*l,b,h*(5.22 if lattice else 4.31),lattice)
        funnel(-.018*l,z,3.62*h)
        if k=='KIDD':
            mast(-.125*l,aft,5.35*h,True);funnel(-.195*l,aft,2.44*h)
            gun(-.302*l,-1)
        elif k=='KANG':mast(-.13*l,aft,2.67*h,False)
        elif k=='CHENG':funnel(-.121*l,aft,h*1.39)
        else:
            for s in [-1,1]:box(.34*l,w*.388*s,z*.6,3.4,.49,z*1.08,-8,-.46)
        gun(.332*l if k!='CHENG' else -.076*l)
        for s in [-1,1]:
            a.ball((.08*l,s*w*.27,b+.84),.95,-5)
            for n in range(4):
                box(-l*.038,s*(1.6+n*.77),z+2.65,5.65,.68,.72,-2,.29)
        if k in ('KIDD','CHENG'):
            box(.262*l,0,z+.68,5,4,1.02,-2)
            box(.262*l,0,z+2.17,1.15,3.1,2.44,sea)
            for s in [-1,1]:tube((.247*l,1.73*s,z+2),(.282*l,1.73*s,z+3.14),.21,-5)
    if l>100:
        for s in [-1,1]:
            box(-.398*l,s*w*.27,z+.095,.125*l,.15,.045,-5)
            for i in range(25):
                xx=l*(i*.026-.33)
                box(xx,s*w*.423,z+.68,.08,.08,1.17,sea)
            box(-.016*l,s*w*.423,z+1.15,.63*l,.07,.08,sea)
        box(-l*.4,0,z+.101,.16,w*.54,.045,-5)
    if l>90:
        # Mooring gear, davits, ventilation, bridge directors, flight deck.
        for s in [-1,1]:
            for j in range(3):
                xx=l*(.406-.017*j)
                tube((xx,s*w*.16,z*1.04),(xx,s*w*.16,z*1.22),.28,-1)
            tube((.449*l,s*w*.09,z*1.18),(.38*l,s*w*.1,z*1.11),.12,-1)
            for j in range(23):
                xx=l*(.281-.026*j)
                box(xx,s*w*.480,z*.73,.66,.23,.32,-1)
            if k not in ('PAN','YUSHAN'):
                box(-.06*l,s*w*.40,z+1.59,7.2,1.47,1.19,-1)
                a.ball((-.06*l,s*w*.40,z+2),[3.53,.78,.81],-3)
                for off in [-2.55,2.55]:tube((off-.06*l,s*w*.38,z),(off-.06*l,s*w*.44,z+4.13),.15,-2)
                for j in range(3):
                    x=l*.14+j*.95
                    tube((x,w*.396*s,b),(x,w*.396*s,b+3.6+j*.65),.07,-2)
                    box(-.14*l+j*2.1,s*w*.31,z+h*1.65,1.8,.93,.42,-2)
        if k not in ('PAN','YUSHAN'):
            for i in range(3):
                for j in range(-2,3):
                    box(.234*l+i*1.04,j*1.03,z*1.051,.94,.91,.21,-4)
            for x,zz in [(-.219*l,z+h*1.64),(.168*l,b)]:
                tube((x,0,zz),(x,0,zz+1.62),.79,-2)
                a.ball((x,0,zz+1.64),1.23,-3)
                tube((x,0,zz+2),(x,0,zz+3.41),.47,-5)
            box(-.246*l,0,z+h*.72,.22,w*.52,1.39*h,-4)
            for j in range(7):box(-.248*l,0,z+h*.17*(1+j),.13,w*.51,.09,sea)
        for j in range(24):
            t=j*pi/12;u=t+pi/12
            tube((-.395*l+w*.24*cos(t),w*.24*sin(t),z+.19),
                 (-.395*l+w*.24*cos(u),w*.24*sin(u),z+.19),.087,-5,6)
    if k not in ('LEGEND',):
        # Three-dimensional ensign kept separate from the deck nation.
        x=-l*.465;b=z+h*1.31;u=min(1.64,h*.7)
        tube((x,0,z),(x,0,b+u*.55),.052,-2)
        box(x-u*.762,0,b,u*1.5,.043,u,-13)
        box(x-u*.38,0,b+u*.25,u*.75,.056,u*.5,-9)
        a.ring(x-u*.38,0,b+u*.25,u*.146,.075,-10)
    a.save(k,'sea',ref)

def store(k):
    name,l,r,w,ref=PODS[k]
    a=Model()
    # Local +X fore. A separate forebody protects the seeker through LOD import.
    dark=k in ('HELL','JASS','JAM')
    bomb=k in ('MK82','JDAM','LGB')
    skin=-7 if bomb else -2 if dark else -15
    blunt=k in ('MAV','WIND','HELL','LGB','MAGIC','TCONE','HAR')
    profile=[(-.50,.71),(-.48,.93),(-.43,1),(.30,1),(.38,.88),(.47,.39),(.50,.022)]
    if blunt:profile=[(-.50,.92),(-.46,1),(.402,1),(.461,.9),(.49,.67),(.50,.38)]
    if bomb:profile=[(-.50,.55),(-.33,.56),(-.245,.93),(-.13,1),(.242,1),(.371,.85),(.48,.39),(.50,.15)]
    if k=='JASS':profile=[(-.5,.59),(-.37,1),(.19,1),(.42,.66),(.5,.1)]
    def cross(x,u):
        if k=='JASS':
            return [(x*l,y*r*u,z*r*u)for y,z in [(-1,-.49),(-.67,.75),(.67,.75),(1,-.49),(.5,-.66),(-.5,-.66)]]
        return [(x*l,cos(j*pi/9)*r*u,sin(j*pi/9)*r*u)for j in range(18)]
    a.loft([cross(*p) for p in profile],skin)
    a.tube((-.502*l,0,0),(-.486*l,0,0),r*profile[0][1]*.78,-1)
    if k!='JASS':
        for j,c in ((-.14,-2),(.2,-14),(.246,-2)):
            a.tube((j*l,0,0),((j+.011)*l,0,0),r*1.018,c,20)
    if blunt:a.ball((.488*l,0,0),[r*.41,r*.57,r*.57],-4)
    def vanes(x,root,tip,sweep,rad,col,n=4,rot=pi/4):
        for j in range(n):
            angle=j*2*pi/n+rot
            a.loft([[((x+u)*l,d*cos(angle)-offset*sin(angle),d*sin(angle)+offset*cos(angle))
                    for u,d in [(0,r*.38),(root,r*.38),(tip+sweep,rad),(sweep,rad)]]
                     for offset in [-.011,.011]],col)
    if k=='JAM':
        a.box(-.13,0,-.18,2.98,.39,.21,-2)
        a.tube((l*.46,0,0),(l*.52,0,0),r*.23,-1)
        vanes(.491,.028,.018,.006,.35,-1,4,0)
    elif k=='JASS':
        vanes(-.45,.25,.062,-.044,.54,-2,1,pi/2)
        a.box(-.08,0,.18,2.59,.42,.093,-3)
    else:
        vanes(-.49,.139,.065,.004,w,-3 if not dark else -1)
        if k in ('AMRA','HARM','HAR','MAV','MICA','TCTWO'):
            vanes(-.12,.24 if k!='MICA' else .32,.093,-.005,w*1.12,-3)
        elif k in ('WIND','MAGIC','TCONE','LGB','HELL'):
            vanes(.263,.11,.032,.002,w*.68,-2)
            if k=='MAGIC':vanes(.368,.055,.021,.004,w*.52,-3)
        if k in ('SDB','JDAM','MAV'):
            a.box(0,0,r,.64*l,r*.75,.055,-2)
        if k=='HAR':a.taper(-.27,0,-r*1.49,.67,.17,.136,-2)
    a.save(k,'air',ref)


def land(k):
    _,l,w,ref=ARMOR[k]
    a=Model();box=a.box;tube=a.tube;tap=a.taper
    c=-6 if k.startswith(('CM','HF','T','ACV')) or ref=='STRY' else -11
    crawler=k in ('M992','AMCV','AMMC','AMPV')
    truck=list(ARMOR).index(k)>=18
    r=.52 if not crawler else .36
    z=2.29 if ref=='ACV' else 2.04
    if truck:z=1.35
    x0=l*.5
    if not truck:
        # Rake both glacis and underside. Keep skirts above the wheels.
        rings=[]
        for p,b,hi,lo in [(-.5,.84,.95,.8),(-.42,.99,1,.42),(.2,1,1,.42),(.46,.91,.77,.74),(.5,.8,.65,1.07)]:
            deck=hi*z
            lower=min(1.13,lo+.55*(deck-lo))
            shoulder=max(lower+.065,deck-.33)
            assert deck>shoulder>lower>lo
            rings.append([(p*l,y*b*w/2,h)for y,h in [(-.79,deck),(-1,shoulder),(-.93,lower),(-.61,lo),(.61,lo),(.93,lower),(1,shoulder),(.79,deck)]])
        a.loft(rings,c)
        for s in [-1,1]:
            box(-.23,s*.472*w,1.21,l*.85,.18,.15,c)
            for i in range(7):
                x=-.39*l+i*l*.1
                tap(x,s*w*.457,1.34,l*.093,.14,.36,c,.89)
                box(x,s*w*.486,1.41,.19,.05,.04,-2)
            for i in range(5):
                x=-l*.353+i*.45
                if i<3:
                    a.ring(x,s*w*.41,z+.04,.14,.15,-7)
                box(x,s*w*.39,z+.04,.28,.11,.075,-7)
            tube((-l*.31,s*w*.33,z),(-l*.34,s*w*.34,z+1.14),.013,-1,7)
            box(.467*l,s*w*.283,1.42,.093,.27,.143,-5)
            box(-.498*l,s*w*.304,1.33,.096,.171,.10,-8)
        for i in range(9):box(.12*l+i*.063,-.56,z+.024-.029*i,.038,.86,.058,-7)
        for i in range(3):tube((.26-i*.91,.47,z),(.26-i*.91,.47,z+.071),.322,c)
        box(-.499*l,0,1.38,.091,1.38,1.21,-7)
        box(-.511*l,0,1.38,.09,1.24,1.08,c)
    else:
        box(0,0,.9,l,w*.47,.52,-7)
        box(-l*.115,0,1.211,l*.76,w*.98,.29,c)
        cabin=l*.5-1.18
        if k!='NMESIS':
            tap(cabin,0,1.12,2.41,w*.94,1.35,c,.96)
            supply=k in ('FMTV','PLS')
            if supply:
                cabin+=.31
                tap(cabin-.26,0,2.38,2.064,w*.901,.853,-4,.93,-.161)
                box(cabin+.68,0,2.31,.108,1.957,.18,c,-.17)
                for side in (-1,1):
                    box(cabin+.69,side*1.018,2.84,.109,.174,.824,c,-.2)
                    box(cabin+.801,side*.478,2.73,.047,.741,.047,-2)
            else:tap(cabin-.21,0,2.38,1.89,w*.897,.86,-4,.93,-.15)
            box(cabin-.27,0,3.25,2,w*.926,.145,c)
            for y in ([0] if supply else [-.88,-.42,0,.42,.88]):
                box(cabin+(.697 if supply else .658),y,2.86,.15,.041,.86,c,-.2)
            for s in [-1,1]:
                for i in range(2):
                    box(cabin-i*.87,s*w*.45,2.82,.078,.097,.867,c)
                tube((cabin+.33,s*w*.42,2.89),(cabin+.33,s*w*.59,2.85),.028,-7)
                box(cabin+.33,s*w*.59,2.75,.092,.173,.357,-1)
                box(cabin,s*w*.476,1.89,1.13,.036,.82,c)
        else:tap(cabin,0,1.04,2.14,2.07,.69,c,.79)
        box(x0,0,1.13,.16,w,.3,-7)
        for i in range(8):box(x0-.018,0,1.43+i*.063,.147,1.39,.036,-1)
        for s in [-1,1]:box(x0+.04,s*.92,1.42,.15,.31,.15,-5)
    axles=np.linspace(-l*.37,l*.36,7) if crawler else [-l*.32,-l*.149,l*.133,l*.314]
    if truck:
        axles=[-l*.41,-l*.41+1.22,l*.5-3.55,l*.5-1] if l>8.3 else [-l*.31,l*.303]
        if l>14:axles=[-l*.411,-l*.411+1.24,-l*.411+2.48,l*.5-5.02,l*.5-3.74,l*.5-1]
    if k=='FMTV':axles=[-2.36,-1.075,2.31]
    if k=='PLS':axles=[-4.34,-2.94,-1.46,2.015,3.43]
    for s in [-1,1]:
        if crawler:
            for h in [.082,.991]:box(0,w*.418*s,h,l*.855,.62,.15,-1)
            for i in range(31):box(l*(-.403+.027*i),s*w*.42,.134,.121,.64,.175,-2)
            box(0,w*.429*s,1.153,l*.92,.588,.39,c)
        for j,x in enumerate(axles):
            y=s*(w*.5-.214)
            zz=r+.104 if crawler else r
            a.part=a.node('Roue_'+('G_' if s==1 else 'D_')+f'{j+1:02}',(x,y,zz))
            a.ring(x,y,zz,r,.423,-1)
            a.ring(x,y+s*.217,zz,r*.63,.047,c)
            a.ring(x,y+s*.25,zz,r*.28,.059,-7)
            for i in range(8):
                u=i*pi/4
                a.ring(x+r*.45*cos(u),y+s*.247,zz+r*.45*sin(u),.024,.024,-2)
            for i in range(18):
                u=i*pi/9
                box(x+r*.982*cos(u),y,zz+r*.982*sin(u),.037,.39,.076,-1,u)
            a.part='Chassis'
    if k in ('FMTV','PLS'):
        # M1083 droppable sides vs M1075 load-handling frame and flat rack.
        long=k=='PLS'
        rear=-l*.5+.055
        front=rear+(6.07 if long else 4.13)
        span=front-rear
        middle=(rear+front)*.5
        c=-11
        for s in (-1,1):
            box(middle,s*.93,1.40,span,.136,.135,-2)
            box(middle,s*1.19,1.51,span,.081,.093,c)
            box(rear,s*.92,1.05,.105,.31,.13,-8)
            box(front,s*1.066,2.11,.104,.126,1.61,c)
            box(x0-.87,s*1.20,1.72,.067,.04,.24,-2)
            box(x0-.82,s*1.21,1.29,.61,.21,.058,-7)
            for i in range(8):
                x=rear+.05+(span-.10)*i/7
                if long:
                    box(x,s*1.223,1.505,.068,.045,.091,-3)
                else:
                    box(x,s*1.182,1.873,.072,.077,.695,c)
            if not long:
                for i in range(4):
                    box(middle,s*1.151,1.64+i*.155,span,.043,.144,c)
                for dx in [-.37,.44]:
                    box(front+.32+dx*.67,s*.89,1.10,.401,.46,.616,-7)
            else:
                tube((front+.19,s*.72,1.37),(front+.43,s*.72,2.705),.128,-2)
                tube((front+.19,s*.79,2.5),(front+1.32,s*.79,1.31),.087,-3)
                box(front+.59,s*.697,1.69,.631,.586,.53,c)
        box(middle,0,1.464,span,2.32,.127,-7)
        box(front,0,2.68,.085,2.20,.115,c)
        box(front,0,2.04,.084,2.15,.911,c)
        if long:
            box(front+.45,0,2.71,.27,1.60,.16,-2)
            box(front+.216,0,2.78,.489,.153,.111,-3)
            box(front+1.32,0,1.99,1.136,2.17,1.24,c)
            for i in range(11):
                box(front+1.29,1.10,1.53+i*.084,.811,.049,.04,-2)
            a.ring(front+1.41,-1.017,2.21,.54,.431,-1)
            a.ring(front+1.41,-1.039,2.21,.247,.452,c)
        else:
            box(rear,0,1.899,.061,2.35,.639,c)
        for row in range(3 if long else 2):
            x=rear+1.+row*(1.91 if long else 1.88)
            for side in (-1,1):
                h=.775+(.22 if (row+side)%3 else 0)
                box(x,side*.535,1.543+h*.5,1.733,.979,h,-6)
                for dx in (-.551,.566):
                    box(x+dx,side*.535,1.541+h*.5,.053,1.003,h+.028,-7)
                box(x,side*.535,1.544+h,1.755,.993,.039,-11)
    elif truck and k!='CRAM':
        n,rows={'NMESIS':(2,1),'MRC':(2,2),'LRHW':(2,1),'IFPC':(6,3),'TBOLT':(6,3),'TC2':(4,2)}.get(k,(2,2))
        span=w*.84/n
        x=-l*.135;barrel=l*(.69 if l>13 else .624)
        a.part=a.node('Axe_Tourelle_01',(x,0,1.4))
        tube((x,0,1.3),(x,0,1.71),.8,-2)
        a.part=a.node('Axe_Canon_01',(x-barrel*.44,0,1.71),'Axe_Tourelle_01')
        for i in range(n):
            y=(i-(n-1)*.5)*span
            for j in range(rows):
                h=1.71+span*(j+.505)
                if k=='LRHW':
                    tube((x-.5*barrel,y,h),(x+.5*barrel,y,h),.48*span,c,22)
                else:box(x,y,h,barrel,span*.961,span*.959,c)
                for end in [-1,1]:
                    xx=x+end*barrel*.5
                    box(xx,y,h,.086,.84*span,.84*span,-7)
                    if k in ('TBOLT','IFPC'):tube((xx,y,h),(xx+.075*end,y,h),span*.34,-1)
                for off in [-.4,-.17,.14,.4]:
                    box(x+barrel*off,y,h,.097,span*.997,span*.997,-7)
        a.node('Fx_Tourelle_01_Tir_01',(x+barrel*.5,0,1.71+span*.5),a.part)
    elif k in ('MCV','AMMC'):
        box(-1.47,0,z,.98,1.16,.076,-1)
        a.part=a.node('Axe_Tourelle_01',(-1.45,0,z))
        tube((-1.46,0,z),(-.98,0,z+.87),.104,-2)
    elif k in ('M992','AMCV','STRCV','TLS','ACVC','CM32'):
        tap(-.86,0,z-.04,l*.553,w*.81,.762,c,.93)
        box(-.86,0,z+.72,l*.52,w*.79,.09,-7)
        for j in range(2):
            x=-1.41+j*1.43
            tube((x,0,z+.81),(x,0,z+1.16),.467,c)
            tube((x,.31,z+.81),(x,.31,z+2.25),.018,-1)
            if k=='TLS':
                a.ball((x,0,z+1.31),.29,-5)
                box(x,.31,z+2.12,.126,.692,.47,-3)
    else:
        x=-.59
        large=k in ('DRAG','ACV30','CM34','STOUT','TOW')
        if k=='CRAM':
            x=-1.63
            box(x,0,2.1,2.45,2.2,1.47,c)
            box(.92,0,1.98,2.28,2,1.32,c)
            z=2.82
        a.part=a.node('Axe_Tourelle_01',(x,0,z))
        ht=.69 if large else .46
        if k=='CRAM':
            tube((x,0,z),(x,0,z+2.18),.66,-3)
            tube((x,0,z+2.15),(x,0,z+3.46),.61,-5)
            a.ball((x,0,z+3.46),.607,-5)
            ht=1.45
        else:
            tap(x,0,z,1.76 if large else .79,1.64 if large else .71,ht,c,.78)
            box(x,.17,z+ht+.142,.32,.24,.291,c)
            box(x+.15,.17,z+ht+.14,.065,.183,.174,-1)
            tube((x-.14,-.14,z+ht),(x-.14,-.14,z+ht+.18),.14,-7)
        a.part=a.node('Axe_Canon_01',(x,0,z+ht*.72),'Axe_Tourelle_01')
        if k in ('STOUT','TOW'):
            for s in [-1,1]:
                for j in range(2 if k=='STOUT' else 1):
                    yy=s*(.98+j*.23)
                    tube((x-.683,yy,z+.56),(x+.748,yy,z+.56),.111,-7)
                    tube((x+.68,yy,z+.56),(x+.79,yy,z+.56),.093,-1)
            if k=='STOUT':box(x-.48,0,z+.93,.19,.68,.37,-2)
        if k!='TOW':
            ht=z+ht*.77
            xx=x+(2.66 if large or k=='CRAM' else 1.14)
            box(x+.47,0,ht,.891,.231,.212,-7)
            tube((x+.51,0,ht),(xx,0,ht),.116 if k=='CRAM' else .047,-1)
            tube((xx-.19,0,ht),(xx+.02,0,ht),.141 if k=='CRAM' else .066,-2)
            a.node('Fx_Tourelle_01_Tir_01',(xx,0,ht),a.part)
    a.save(k,'land',ref)


def plane(k):
    _,l,w,ref=AIR[k]
    a=Model();tube=a.tube;box=a.box
    small=k not in ('P3','EA37','IDF')
    grey=-3 if k!='EA37' else -15
    r={'P3':1.78,'EA37':1.32,'IDF':.84}.get(k,l*.056)
    def ellipse(x,yy,z,ry,rz,n=20):
        return [(x,yy+ry*cos(i*pi*2/n),z+rz*sin(i*pi*2/n))for i in range(n)]
    profile=[(-.5,.064,.48),(-.358,.294,.37),(-.21,.83,.12),(-.158,1,0),(.274,1,0),(.37,.87,0),(.463,.53,-.14),(.5,.083,-.19)]
    if k=='IDF':profile=[(-.5,1,-.2),(-.32,1.32,.04),(.08,1.07,.15),(.3,.635,.12),(.42,.38,.14),(.5,.02,.15)]
    if k.startswith('SB'):profile=[(-.5,.8,0),(-.434,1,0),(.427,1,0),(.5,.48,0)]
    a.loft([ellipse(x*l,0,dz*r,br*r,br*r*.97) for x,br,dz in profile],grey)
    def blade(sections,col):
        a.loft([[(x-u*.5,y,z),(x-u*.12,y,z+t),(x+u*.5,y,z),(x-u*.12,y,z-t*.65)]for x,y,z,u,t in sections],col)
    for s in [-1,1]:
        if k=='IDF':
            blade([(-1.1,.48*s,0,6.82,.22),(-1.9,4.54*s,.074,1.3,.068),(-1.99,4.72*s,.075,1.14,.04)],-3)
            tube((-2.9,4.67*s,0),(-1.1,4.67*s,0),.072,-2)
            a.loft([ellipse(x,.59*s,z,b,b*.83)for x,z,b in [(-7.12,-.26,.465),(-5.6,-.21,.619),(-.16,-.19,.73),(1.61,-.34,.51)]],grey)
            for x,c in [(-7.01,-1),(-6.68,-2),(1.62,-1)]:
                tube((x-.32,.59*s,-.27),(x+.034,.59*s,-.27),.434,c)
            for i,yy in enumerate([4.61,3.07,2.08]):
                a.node(f'AA_1_{2*i+1+(s<0)}',(-1.93,s*yy,-.285))
                a.node(f'AS_1_{2*i+1+(s<0)}',(-1.93,s*yy,-.285))
            blade([(-5,.73*s,.12,2.76,.141),(-6.12,2.62*s,.22,1.04,.066)],grey)
        else:
            sweep=.032 if k=='P3' else .225 if k=='EA37' else .062
            level=(-.42 if not small else .5)*r
            if k.startswith('SB'):
                for t in [-1,1]:blade([(.28*l*t,.01*s,r*.73*t,l*.095,r*.16),(.242*l*t,s*w*.5,r*.73*t,l*.072,r*.07)],-2)
                continue
            blade([(.071*l,.012*s,level,.196*l,.285*r),((.07-sweep*.58)*l,s*w*.30,level+.25*r,l*.106,.141*r),
                   ((.071-sweep)*l,s*w*.50,level+.51*r,l*.044,.054*r)],grey)
            h=.46*r if k!='EA37' else 4.11*r
            blade([(-.34*l,.02*s,h,.116*l,.119*r),(-.407*l,s*w*.206,h+r*.18,l*.049,r*.047)],grey)
        if k in ('P3','EA37'):
            for j in range(13):
                x=(.286-.031*j)*l
                if k=='P3' and j%3:continue
                a.ball((x,s*r*.974,r*.19),[.174,.061,.219],-4)
            for j in range(4):a.ball(((.376+.012*j)*l,s*r*(.57-.132*j),r*.53),[r*.27,.24,.255],-4)
        if k=='P3':
            a.node(f'AA_1_{1+(s<0)}',(2.9,s*6.36,-1.07))
            a.node(f'AS_1_{1+(s<0)}',(2.9,s*6.36,-1.07))
            for yy in (3.96,8.73):
                tube((-.41,s*yy,-.37),(5.31,yy*s,-.37),.796,grey,20)
                tube((4.94,s*yy,-.37),(5.73,yy*s,-.37),.544,-2,20)
        if k=='EA37':
            tube((-9.71,2.03*s,.79),(-5.34,2.03*s,.79),.884,grey,24)
            tube((-5.47,2.03*s,.79),(-5.31,2.03*s,.79),.766,-1,24)
            a.ball((.5,s*1.3,.089),[6.51,.456,.799],grey)
            tube((-.99,.01*s,1.43),(3.12,.01*s,1.43),.33,-3)
            tube((-4.53,s*w*.498,0),(-5.01,s*w*.512,1.58),.124,-3)
    if k=='IDF':
        a.ball((2.76,0,.65),[1.77,.544,.553],-4)
        a.ball((2.32,0,.65),[.113,.564,.585],-3)
    if not k.startswith('SB'):
        a.loft([[(x*l,s*r*.075,z*r) for s in (-1,1) for x,z in ([(u,h),(v,h)] if s<0 else [(v,h),(u,h)])]
                 for u,v,h in [(-.46,-.23,.24),(-.467,-.39,4.19 if k=='EA37' else 3.75)]],grey)
    if small:
        a.ball((l*.28,0,-r*.91),r*.669,-4)
    if k=='P3' or small:
        pts=[(5.89,s*y,-.37)for s in [-1,1]for y in (3.96,8.73)] if k=='P3' else [((-.483 if k!='PUMA' else .49)*l,0,0)]
        radius=2.01 if k=='P3' else l*.146
        for n,(x,y,z) in enumerate(pts,1):
            a.part=a.node('Prop'+str(n),(x,y,z))
            tube((x-radius*.269,y,z),(x+radius*.17,y,z),radius*.147,-2)
            for j in range(4 if not small else 2):
                t=j*pi/2 if not small else j*pi
                tube((x,y,z),(x,y+radius*cos(t),z+radius*sin(t)),radius*.049,-1)
        a.part='Chassis'
    a.node('LandingGear',(0,0,0));a.node('Train',(0,0,0))
    a.part='Gear'
    floor={'IDF':-2.25,'P3':-3.56,'EA37':-2.71}.get(k,-r*2.12)
    for x,y in [(.35,0),(-.075,.101),(-.075,-.101)]:
        xx=x*l;yy=y*w
        rad=min(l*.024,.488)*(.74 if not y else 1)
        zz=floor+rad
        tube((xx,yy,zz),(xx-rad*.26,yy*.87,0),rad*.149,-3)
        a.ring(xx,yy,zz,rad,rad*.58,-1)
        a.ring(xx,yy,zz,rad*.56,rad*.61,-3)
    a.save(k,'air',ref)
