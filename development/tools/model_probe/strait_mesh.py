"""Build private, metric, Z-up meshes. Inputs and photo boards live only under build/ustw."""
from strait_sources import OUT, ART
from rotary_scale import oriented_ids
from PIL import Image,ImageEnhance,ImageFilter
import numpy as np, trimesh, sys,json,math,hashlib,traceback
from pathlib import Path
# length, nose, use, and (for aeroplanes) wing span
SIZES={
 'HIM':(7,'x','land'),'MTVR':(8.12,'-y','land'),'JLTV':(6.2,'y','land'),'THAAD':(11.2,'-y','land'),
 'DDG':(155.29,'-y','sea'),'CG':(172.8,'-y','sea'),'SAN':(208.5,'x','sea'),
 'ZUM':(190,'-y','sea'),'LCS':(127.4,'-y','sea'),'V22':(17.5,'-x','heli'),
 'F22':(18.9,'x','air',13.6),'F35':(15.7,'-y','air',10.7),'F35C':(15.7,'-y','air',13.1),
 'B1':(44.5,'y','air',41.8),'B2':(21,'x','air',52.4),'B52':(48.5,'y','air',56.4),
 'C17':(53,'-y','air',51.75),'C130':(34.37,'-y','air',40.41),'KC135':(41.5,'-y','air',39.88),
 'E2D':(17.6,'-y','air',24.56),'P8':(39.47,'-y','air',37.64),
 'RQ4':(14.5,'-y','air',39.9),'MQ1':(8.5,'x','air',17),'MQ9':(11,'-x','air',20.12),
 'SCAN':(1.55,'y','air',3.11)}
from weapon_targets.strait_catalog import NAVY,ARMOR,AIR,PODS
for collection,cat in [(NAVY,'sea'),(ARMOR,'land'),(AIR,'air'),(PODS,'store')]:
    for key,spec in collection.items():
        SIZES[key]=(spec[1],'x',cat,spec[2])
def names(keys):
    return [prefix+k for k in keys for prefix in (['BU','LGBU'] if SIZES[k][2]=='air' else ['BU'])]
def read(k):
    root=OUT/'in'/k
    d=json.loads((root/'meta.json').read_bytes())
    q=np.load(root/'data.npz')
    return d,q['v'],q['t'],q['obj'],q['mat']

def paint(key,kind,tiles,v,t,m,limit=2048):
    # Preserve original UV islands. Deduplicate texture *within* the model only.
    seed=int(hashlib.sha256(key.encode()).hexdigest()[:8],16)
    prng=np.random.default_rng(seed)
    swatches={-1:(41,44,44),-2:(88,94,95),-3:(120,127,129),-4:(61,76,83),-5:(212,214,200),
              -6:(74,82,61),-7:(52,60,51),-8:(137,54,43),-9:(38,63,112),-10:(225,225,220),-11:(146,132,100),-12:(116,119,89),-13:(169,37,36),-14:(204,159,55),-15:(158,170,170),
              -16:(145,125,104),-17:(135,127,109),-18:(119,122,100),-19:(62,66,60)}
    records={};textures={}
    for i in np.unique(m):
        if i<0:records[i]=swatches[i];continue
        k,(name,links,base)=tiles[i]
        paths=[p for n,src,dst,sockets in links if 'Base Color'in sockets for p in
               [OUT/'in'/k/(dst or 'none'),OUT/'raw'/k/Path(src.replace('\\','/')).name] if p.is_file()]
        aliases={'MTVR':['*01_diff.png'],'RQ4':['*BaseColor.png'],'ZUM':['zumwalt_d.png'],
                 'KC135':['cockpit_low.jpg','glass.jpg','body.jpg','wings.jpg','int_low.jpg','cok_int.jpg','refueling.jpg'],
                 'E2D':['RGB_*FuzE2.jpeg','RGB_*Radar.jpeg','RGB_*intE2.jpeg','RGB_*Glass.jpeg'],
                 'B1':['B-1Bv2_'+str(j)+'.png' for j in [3,2,1,1,1,1,1,1,1,5,4,1,1,1,1,1,1,1,2,1,1,1,1,3,6,1,2,2,1]]}
        aliases['MAR']=['L_DefaultMaterial_BaseColor.png','LT_ar15_txtr.001_BaseColor.png','L_DefaultMaterial_BaseColor2.png']
        aliases['SOF']=['*'+name+'_BaseColor.jpeg' for name in ['rifle','gun','uniform','pouch','pouch','goggles','glove','mask','helmet','face','boot_lp','goggles','goggles']]
        if not paths and k in aliases and i<len(aliases[k]) and np.ptp(t[m==i])>.01:
            paths=list((OUT/'raw'/k).glob(aliases[k][i]))
        if paths:
            records[i]=paths[0];textures.setdefault(paths[0],0);textures[paths[0]]+=int((m==i).sum())
        elif any(z in name.lower() for z in ('glass','vitre','window','canopy')):records[i]=swatches[-4]
        elif any(z in name.lower() for z in ('tire','tyre','rubber','wheel','black')):records[i]=swatches[-1]
        else:
            target=np.array({'land':[103,104,79],'sea':[125,137,141],'air':[132,139,141],'heli':[116,128,132],'inf':[86,88,69]}[kind])
            c=np.array(base[:3] or [.4]*3)**.45
            if c.mean()<.23:target=target*.37
            elif np.ptp(c)>.05:target=.45*c*180+.55*target
            records[i]=tuple((target*prng.uniform(.87,1.07)).astype(int))
    # Reserve the bottom strip for untextured alloy, rubber and fabric.
    size=limit if textures else min(limit,1024)
    atlas=Image.new('RGB',(size,size));rows=math.ceil(math.sqrt(len(textures)))
    hh=size-(256 if kind == 'inf' else 128) if textures else 0
    cols=math.ceil(len(textures)/max(1,rows));coords={}
    for i,path in enumerate(sorted(textures,key=textures.get,reverse=True)):
        w,h=size//cols,hh//rows
        src=Image.open(path).convert('RGB').resize((w-8,h-8),Image.Resampling.LANCZOS)
        src=ImageEnhance.Color(src).enhance(.86)
        src=ImageEnhance.Contrast(src).enhance(.95)
        src=src.point(lambda x: 7+x*.92)
        pix=np.array(src).astype('f')
        if key in ('BUV22','BUC130','BUP8','BUC17','BUB1') and not any(n in path.name.lower() for n in ('glass','ckpit','cock','int','pilot','light')):
            grey=pix.mean(2,keepdims=True)
            pix=.65*pix+.35*(grey*np.array([.90,.97,1.0]))
        if key in ('BUP8','BUE2D') and kind=='air':pix=.66*pix+.32*pix.mean(2,keepdims=True)*np.array([.96,.99,1.])
        if key.startswith('BUUSOF') and 'HEAVY' in str(path):
            pix=pix*.21+np.array([19,22,22])
        pix+=prng.normal(0,1.55,pix.shape[:2])[:,:,None]
        tex=Image.fromarray(np.pad(pix.clip(0,255).astype('B'),((4,4),(4,4),(0,0)),mode='edge'))
        x,y=i%cols*w,i//cols*h;atlas.paste(tex,(x,y));coords[path]=(x,y,w,h)
    plain=list(dict.fromkeys(c for c in records.values() if isinstance(c,tuple)))
    n=max(1,math.ceil(len(plain)/4));w=size//n;h=(size-hh)//4
    if kind == 'inf':
        # Fabric needs two-dimensional room for the print, including at
        # lower mip levels. A full-width 32px strip stretched into streaks.
        n = max(1, len(plain))
        w, h = min(384, size // n), min(256, size - hh)
    for j,c in enumerate(plain):
        x=j%n*w;y=hh+j//n*h
        a=np.indices((h,w))
        grain=prng.normal(0,3.2,(h,w))+np.sin(a[0]*.2+a[1]*.08)*2
        if (kind=='land' and c in [swatches[t] for t in (-6,-7,-11,-12)]) or (kind=='inf' and c in [swatches[t] for t in (-6,-16,-17,-18,-19)]):
            yy,xx=a//(7 if key.startswith(('BUCM','BUT','BUHF')) else 1)
            f=7 if key.startswith(('BUCM','BUT','BUHF')) else 1
            wave=np.sin(xx*f*.037)+np.cos(yy*f*.1)+np.sin((xx+yy)*f*.065)
            if kind == 'inf':
                y0,x0=a//4
                wave=np.sin(x0*.41)+np.cos(y0*.57)+np.sin((x0+y0)*.62)+np.cos(x0*.76-y0*.45)
            grain+=np.where(wave>1,14,np.where(wave<-.45,-16,0))
        if h>100 and (c not in swatches.values() or kind in ('land','sea','air') and c in [swatches[t]for t in (-2,-3,-6,-11,-12,-15)]):
            grain[(a[0]%56<2)|(a[1]%112<2)]-=13
            grain[(a[0]%56==2)|(a[1]%112==2)]+=9
        tile=np.clip(np.array(c)+grain[:,:,None],0,255).astype('B')
        atlas.paste(Image.fromarray(tile),(x,y));coords[c]=(x,y,w,h)
    for mid,c in records.items():
        x,y,w,h=coords[c];sel=m==mid
        if isinstance(c,tuple):
            q=v[sel]
            normal=np.abs(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
            axis=normal.argmax(1)
            if kind == 'inf':
                # Project each fabric/gear swatch in its own bounds. A soldier
                # stands above the origin, so centring on zero clipped whole
                # sleeves to the edge of the tile and collapsed their UVs.
                low = q.min((0, 1))
                span = np.maximum(np.ptp(q, (0, 1)), .001)
                q = (q - low) / span - .5
                axis = (normal * span).argmax(1)
            uv=np.take_along_axis(q,(axis[:,None,None]+[1,2])%3,axis=2)
            uv=uv/(1.06 if kind == 'inf' else np.ptp(v,(0,1)).max()*1.06)+.5
            uv=np.clip(uv,.01,.99)
        else:
            uv=np.nan_to_num(t[sel])
            if np.max(np.abs(uv))>1.001 or np.min(uv)<-.001:
                uv-=np.floor(uv.mean(1))[:,None,:]
        t[sel]=(uv.clip(0,1)*[w-8,h-8]+[x+4,size-y-h+4])/size
    atlas.save(ART/(key+'_paint.png'),compress_level=2)
    return len(textures)
def build(k):
    if k in (*NAVY,*ARMOR,*AIR,*PODS):
        import strait_shapes as shapes
        return dict(sea=shapes.fleet,land=shapes.land,air=shapes.plane,store=shapes.store)[SIZES[k][2]](k)
    src='F35' if k=='F35C' else k
    d,v,t,o,m=read(src)
    length,nose,kind,*span=SIZES[k]
    keep=np.ones(len(v),bool);gear=~keep
    if k=='SAN':
        keep=np.isin(o,[1,2]);v[o==2,:,2]*=-1
        v[o==2,:,1]=220.034-v[o==2,:,1]
        keep&=np.max(abs(v[:,:,2]),1)>.01
    if k=='CG':
        keep=np.isin(o,[0,4,7])
        v[o==4]-=[17388.8,70490,-26000]
        v[o==0]-=[15389.1,314740.34,0];v[o==7]-=[26728.76,83027.39,-2858.9238]
        keep&=~(np.max(abs(v[:,:,1]),1)<.25)
    if k=='RQ4':keep=m==0
    if k=='F22':keep=o!=5;gear=o>=6
    if k.startswith('F35'):keep=~np.isin(o,[4,7]);gear=o>=10  # visor, tub, seat and HUD stay
    if k=='B2':keep=o!=2;gear=o>=3
    if k=='B1':gear=np.isin(o,[13,14,24,25,26,27,28,29,30,31]);keep=~np.isin(o,[35])
    if k=='V22':
        keep=~np.isin(o,[i for i,a in enumerate(d['objects']) if any(s in a[0].lower() for s in ['pilot','crew','background','proxy'])])
    q=v.mean(1)
    if k=='C17':
        gear=np.isin(m,[3,4])
        keep=~np.isin(m,[1,8,14,16,17,18,19,20,21,22,24,25,27,29,31])
    if k=='MQ9':
        keep=~((abs(q[:,1])>410)&(q[:,2]<274))
        keep&=~np.isin(o,[i for i,a in enumerate(d['objects']) if a[2][2]<185 and (a[2][1]>310 or a[3][1]<-310)])
        keep&=~((abs(q[:,1])>150)&(q[:,2]<245)&(q[:,0]<-340))
        v[m==6]=v[m==6,::-1];t[m==6]=t[m==6,::-1]
    if k=='F22':
        v[gear]=v[gear,::-1];t[gear]=t[gear,::-1]
    if k=='C130':gear=(m==0)&(q[:,2]<1.85)&(abs(q[:,0])<3)
    if k=='E2D':gear=(q[:,2]<-5.4)&(abs(q[:,0])<21)&((abs(q[:,0])>13)|(q[:,1]<-28))
    if k=='KC135':gear=(q[:,2]<1.28)&(abs(q[:,0])<5)
    if k=='P8':gear=(q[:,2]<1.155)&(abs(q[:,0]-3.32)<.20)
    if k=='MQ1':gear=np.zeros(len(v),bool) # inverted V tail is not the undercarriage
    if k=='MQ9':gear=(q[:,2]<238)&((abs(q[:,1])>110)|(q[:,0]<-420))&(abs(q[:,1])<405)
    if k=='MQ9':gear|=(q[:,2]<180)&(abs(q[:,1])<85)&(q[:,0]<-390)
    v,t,o,m,gear=[a[keep] for a in (v,t,o,m,gear)]
    basis={'x':np.eye(3),'-x':np.diag([-1,-1,1]),'y':[[0,-1,0],[1,0,0],[0,0,1]],'-y':[[0,1,0],[-1,0,0],[0,0,1]]}[nose]
    v=v@np.array(basis,dtype='f')
    lo,hi=v.min((0,1)),v.max((0,1))
    center=(lo+hi)/2
    if kind=='land':center[2]=lo[2]
    if kind=='sea':center[2]={'CG':7800,'DDG':0,'ZUM':0,'SAN':-10.5,'LCS':lo[2]+16}[k]
    scale=np.full(3,length/(hi[0]-lo[0]))
    if span:scale[1]=span[0]/(hi[1]-lo[1])
    if k=='THAAD':scale[1]=3.4/(hi[1]-lo[1])
    v=(v-center)*scale
    if k.startswith('F35'):
        # Source F-35 is stored wheels up. Swing the textured wheel
        # assemblies out of the open bays. Keep axle and tyre circular.
        for j in (10,11,18):
            a=v[o==j].copy()
            x,y,z=a.copy().transpose(2,0,1)
            if j==10:
                a[:,:,0]=4.32+z+.99
                a[:,:,1]=y
                a[:,:,2]=-x
            else:
                side=1 if j==11 else -1
                # The fore/aft axis runs along the folded leg. Before
                # unfolding, the main axle is vertical, not fore/aft.
                # Retain the circular tyre even on the wider carrier wing.
                centre=(3.345 if j==11 else 3.59)*scale[1]
                a[:,:,0]=-1.33+(side*y-centre)*scale[0]/scale[1]
                a[:,:,1]=side*(1.80-(z+.657))
                a[:,:,2]=-x
            a[:,:,2]+=-2.69-a[:,:,2].min()
            v[o==j]=a
        for j in range(12,18):
            a=v[o==j].copy()
            y=a[:,:,1].copy()
            side=np.sign(y.mean())
            a[:,:,1]=side*(abs(y).max()-.075)+side*(a[:,:,2]-a[:,:,2].mean())*.27
            a[:,:,2]=(-1.19 if j<14 else -.68)-(abs(y).max()-abs(y))*1.33
            v[o==j]=a
    if k in ('C17','P8'):
        # Keep the nose wheel at exactly the same datum as the bogies.
        forward=gear&(v[:,:,0].mean(1)>length*.31)
        target=v[gear&~forward,:,2].min()
        v[forward,:,2]+=target-v[forward,:,2].min()-(.069 if k=='P8' else .015)
    if k in ('B1','E2D','F22','B2','MQ9'):
        for select in (gear&(v[:,:,0].mean(1)>length*.13),gear&(v[:,:,0].mean(1)<=length*.13)):
            if select.any():
                dz=v[gear,:,2].min()-v[select,:,2].min()
                if -.42<dz<0:v[select,:,2]+=dz
    g=np.full(len(v),'Chassis','U32');g[gear]='Gear'
    nodes={'Chassis':[None,[0.,0.,0.]]}
    def node(n,c=(0,0,0),parent='Chassis',sel=None):
        nodes[n]=[parent,[float(x) for x in c]]
        if sel is not None:g[:len(sel)][sel]=n
        return n
    def extra(mesh,col,part):
        nonlocal v,t,g,m
        f=mesh.triangles
        v=np.concatenate([v,f]);t=np.concatenate([t,np.zeros((len(f),3,2))]);g=np.r_[g,np.full(len(f),part)];m=np.r_[m,np.full(len(f),col)]
    def cylinder(a,b,r,color,part='Gear'):
        extra(trimesh.creation.cylinder(radius=r,sections=14,segment=[a,b]),color,part)
    p=v.mean(1);x,y,z=p.T
    if kind=='air':
        node('LandingGear');node('Train')
        if k.startswith('F35'):
            for xx,yy in [(4.32,0),(-1.33,1.8),(-1.33,-1.8)]:
                cylinder([xx,yy,-2.32],[xx+.09,yy*.85,-.65],.058,-3)
                cylinder([xx,yy,-1.85],[xx-.68,yy*.76,-.68],.037,-2)
                cylinder([xx,yy,-1.68],[xx+.01,yy*.97,-1.01],.083,-5)
        if k in ('P8','MQ1','MQ9','B52'):
            # First magazine, even pairs, relative to the actual wing, X forward.
            for j,(xx,yy,zz) in enumerate({'P8':[(1.8,7.4,-3.90),(.86,9,-3.77)],
                    'MQ1':[(.12,1.58,-.32),(.09,1.95,-.32)],
                    'MQ9':[(.24,2.50,-.42),(.15,3.17,-.39)],
                    'B52':[(3.2,5.4,-1.67),(3.2,6.19,-1.67),(3.2,6.98,-1.67),
                           (3.2,5.4,-2.58),(3.2,6.19,-2.58),(3.2,6.98,-2.58)]}[k]):
                for a,sign in enumerate([1,-1]):
                    axis=abs(y-sign*yy)<(.3 if k.startswith('MQ') else .7)
                    band=z[axis&(abs(x-xx)<(1.35 if k.startswith('MQ') else 4.2))]
                    h=np.percentile(band,40) if len(band) else zz+.48
                    dy=(.31 if k.startswith('MQ') else .61)
                    if k=='B52' and j>=3:dy+=.91
                    node(f'AA_1_{2*j+a+1}',(xx,sign*yy,h-dy))
                    node(f'AS_1_{2*j+a+1}',(xx,sign*yy,h-dy))
                    if j<3:
                        extra(trimesh.creation.box([.78 if k.startswith('MQ') else 1.84,.088,dy],
                              trimesh.transformations.translation_matrix([xx,sign*yy,h-.38*dy])),-3,'Chassis')
        if not gear.any():
            bottom=v[:,:,2].min()
            if k=='SCAN':bottom-=.05
            height=.185 if k=='MQ1' else min(1.95,length*.047)
            for xx,yy in ([(.24,.022),(.24,-.022),(-.09,.022),(-.09,-.022)] if k=='B52' else [(.32,0),(-.08,.084),(-.08,-.084)]):
                xx*=length;yy*=length;r=.145 if k=='MQ1' else height*.26;zz=bottom-height+r
                cylinder([xx,yy,zz],[xx,yy*.75,0],r*.17,-3)
                for sign in (-1,1):
                    cylinder([xx,yy+r*.12*sign,zz],[xx,yy+r*.75*sign,zz],r,-1)
        if k=='MQ1':node('Prop1',(v[:len(o)][o==4].min((0,1))+v[:len(o)][o==4].max((0,1)))/2,sel=o==4)
        if k in ('C130','E2D'):
            for j,c in enumerate(([(4.9,-5.59,4),(9.87,-5.59,4)] if k=='C130' else [(17.42,-14.65,5)])):
                for index,sign in enumerate((-1,1)):
                    pt=(np.array([-c[1],c[0]*sign,c[2]])-center)*scale
                    sel=(abs(x-pt[0])<.63)&(abs(y-pt[1])<2.32)&(abs(z-pt[2])<2.35)
                    if k=='C130':sel&=m==0
                    if sel.any():node('Prop'+str(1+2*j+index),pt,sel=sel)
        if k=='MQ9':
            pt=(np.array([-945,0,355])-center)*scale
            sel=(x<pt[0]+.58)&(abs(y)<1.79)
            node('Prop1',pt,sel=sel)
    if k=='V22':
        for j,sign in enumerate([-1,1],1):
            pt=(np.array([1.56,sign*7,2.52])-center)*scale
            node('Bloc_Moteur_'+str(j),pt)
            node('Helice_Ls_'+str(j),pt,'Bloc_Moteur_'+str(j),np.isin(o,[114,115,116,122,123,124] if j==1 else [117,118,119,125,126,127]))
    if k=='HIM':
        for j in range(1,5):node(d['objects'][j][0],(v[o==j].max((0,1))+v[o==j].min((0,1)))/2,sel=o==j)
        node('Axe_Tourelle_01',(-1.6,0,1.1),sel=o==6)
        node('Axe_Canon_01',(-2.63,0,1.55),'Axe_Tourelle_01',o==5)
        node('Fx_Tourelle_01_Tir_01',(.6,0,1.87),'Axe_Canon_01')
    if k=='JLTV':
        m[z<.99]=-1
        node('Axe_Tourelle_01',(0,0,2.45),sel=(z>2.63)&(o!=0))
    if k=='MTVR':m[z<1.03]=-1
    if k=='THAAD':m[z<1.08]=-1
    if kind=='sea':
        if k in ('CG','ZUM','SAN','LCS'):
            norm=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
            m[norm[:,2]>.8*np.linalg.norm(norm,axis=1)]=-2
        m[z<-1.6]=-8
        if k=='CG':
            node('AftMast',(-19,0,18),sel=o==4)
            # Keep long waterline triangles in a fixed island. Decimating the printed
            # seam together with the superstructure collapses the keel.
            node('Hull',(0,0,0),sel=(v[:,:,2].min(1)<6.6)&(o!=4))
    if k in ('B2','ZUM','MTVR'):
        # Single rigid meshes otherwise shed the skeleton and runway anchors.
        sel=(x>length*.22)&(g[:len(x)]=='Chassis')
        node('Forebody',(0,0,0),sel=sel)
    ids=oriented_ids(v)
    for sub in ([False,True] if kind=='air' else [False]):
        key=('LGBU' if sub else 'BU')+k
        ix=ids[(g[ids]=='Gear')==sub]
        root=OUT/key;root.mkdir(exist_ok=True)
        parts=g[ix].copy()
        if sub:parts[:]='Chassis'
        a,uv=v[ix].astype('f'),t[ix].astype('f')
        nt=paint(key,kind,[(src,mat) for mat in d['mats']],a,uv,m[ix],2048 if sub else 4096 if kind=='air' else 2048)
        np.savez(root/'prepared.npz',v=a,t=uv,parts=parts)
        rig=dict(source=src,key=key,kind=kind,nodes={'Chassis':nodes['Chassis']} if sub else nodes,
                 textures=nt,scale=scale.tolist(),size=np.ptp(a,(0,1)).tolist(),exact_removed=len(v)-len(ids))
        (root/'rig.json').write_text(json.dumps(rig,indent=2))
        print('PREP',key,len(ix),nt,np.round(rig['size'],2),flush=True)
if __name__=='__main__':
    for k in sys.argv[1:] or SIZES:
        build(k)
