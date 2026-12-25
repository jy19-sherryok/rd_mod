"""Assemble the three private landing models. Metres, X forward, right handed."""
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from batch46_source import ART
from landing_sources import WORK as R
from landing_views import show
import trimesh


def center(v, size, water):
    v = np.array(v, float)
    v -= (v.max((0,1))+v.min((0,1)))*[.5,.5,0]
    v[:,:,2] -= v[:,:,2].min()
    v *= np.array(size)
    v[:,:,2] -= water
    return v


def normals(v):
    return np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])


def unique(v):
    a = v.round(5).astype('f')
    a[a==0] = 0
    vi = np.unique(np.ascontiguousarray(a).view('V12'), return_inverse=True)[1].reshape(-1,3)
    ordered = np.take_along_axis(vi,(vi.argmin(1)[:,None]+np.arange(3))%3,axis=1)
    return np.sort(np.unique(ordered,axis=0,return_index=True)[1])


def save(key,v,t,parts,nodes,img):
    base=R/key
    base.mkdir(exist_ok=True)
    q=unique(v)
    q=q[np.linalg.norm(normals(v[q]),axis=1)>1.e-7]
    print(key,'source/final',len(v),len(q),np.ptp(v[q],axis=(0,1)),flush=True)
    v,t,parts=v[q],t[q],np.array(parts)[q].astype('U32')
    if len(set(parts))==1:
        parts[v[:,:,0].mean(1)<np.median(v[:,:,0].mean(1))]='Frame'
        nodes['Frame']=['Chassis',[0,0,0]]
    np.savez(base/'prepared.npz',v=v.astype('f'),t=t.astype('f'),parts=parts)
    (base/'rig.json').write_text(json.dumps(dict(kind="sea",nodes=nodes),indent=2))
    img.save(ART/(key+'_paint.png'))
    inspect(key,'prepared')


def inspect(key,stage):
    a=np.load(R/key/(stage+'.npz'))
    im=np.asarray(Image.open(ART/(key+'_paint.png')).convert('RGB'))
    u,v=(a['t'].mean(1)%1).T
    shade=im[((1-v)*(len(im)-1)).astype(int),(u*(im.shape[1]-1)).astype(int)]
    show(a['v'],key+'-'+stage,210,shade)


def palette(colors,idx):
    img=np.repeat(np.array(colors,dtype='uint8')[None,:,:],256,axis=0)
    t=np.zeros((len(idx),3,2))+.5
    t[:,:,0]=(np.asarray(idx)[:,None]+.5)/len(colors)
    return t,Image.fromarray(np.repeat(img,64,axis=1))


def yema():
    vs,ms,ps=[],[],[]
    nodes={'Chassis':[None,[0,0,0]]}
    def add(v,m,part='Chassis'):
        vs.append(v)
        ms.extend(np.broadcast_to(m,(len(v),)))
        ps.extend([part]*len(v))
    for i,z in [(2,0),(0,4.39),(1,8.78)]:
        v=center(np.load(R/f'stl{i}.npz')['v'],[-1,-1,1],0)
        x,y,h=v.mean(1).T
        if i==2:
            m=np.where(h<2,0,1)
        elif i==0:
            m=np.where((abs(y)<9)&(h<5),2,3)
        else:
            m=np.where((h>6)&(h<7.6)&(x>28),4,np.where(x<-26,5,3))
            m[(h>4.6)&(h<6)&(x>27)]=4
        v[:,:,2]+=z
        add(v*[30/87.398,16/46,.35]-[0,0,.65],m)
    for tag,(x,y,z) in enumerate([(6,5,6.04),(6,-5,6.04),(-5.8,5.1,4.86)],1):
        turret,axis,fx=f'Tourelle_{tag:02}',f'Axe_Canon_{tag:02}',f'Fx_Tourelle{tag}_Tir_01'
        nodes[turret]=['Chassis',[x,y,z]]
        nodes[axis]=[turret,[x,y,z+.77]]
        nodes[fx]=[axis,[x+1.5,y,z+.77]]
        add(trimesh.creation.cylinder(.16,1.25,sections=12).triangles+[x,y,z-.08],5,turret)
        add(trimesh.creation.box([.6,.46,.44]).triangles+[x,y,z+.58],5,turret)
        for dy in ([0] if tag<3 else [-.13,.13]):
            add(trimesh.creation.cylinder(.058,1.46,sections=8).triangles[:,:,[2,0,1]]+[x+.78,y+dy,z+.77],0,axis)
    t,img=palette([(31,34,35),(51,56,58),(85,96,99),(155,166,166),(31,52,65),(94,107,111)],ms)
    save('YEMA726',np.concatenate(vs),t,ps,nodes,img)


def atlas(key,materials,m,t):
    side=3 if key=='ZUBR' else 6
    out=Image.new('RGB',(3072,3072))
    size=3072//side
    uv=np.array(t,dtype=float)
    for i,(file,base) in enumerate(materials):
        if not (m==i).any(): continue
        if file:
            pic=Image.open(file).convert('RGB')
            pix=np.array(pic.resize((size,size)),float)
            # Convert the source albedo to the game's shaded, cool grey range.
            pix=.84*pix+.16*pix.mean(2,keepdims=True)
            if key!='ZUBR' and i==8:pix=pix*.15+[100,108,110]
            tile=Image.fromarray(np.clip(pix*.94+6,0,255).astype('uint8'))
        else:
            tile=Image.new('RGB',(size,size),base)
        x,y=i%side,i//side
        out.paste(tile,(x*size,y*size))
        local=uv[m==i]
        local-=np.floor(local.min(1,keepdims=True)+1.e-5)
        span=local.max(1,keepdims=True)
        local=np.where(span>1.001,local/np.maximum(span,1),local)
        uv[m==i]=(np.clip(local,.008,.992)+[x,side-y-1])/side
    return uv,out


def zubr():
    a=np.load(R/'zubr/raw.npz')
    v=center(a['v'][:,:,[1,0,2]],[-57.3/4634.15,25.6/2087.11,.01232],.82)
    mats=[(R/'zubr'/(s.lower()+' D.dds'),None) for s in a['mats']]
    t,img=atlas('ZUBR',mats,a['m'],a['t'])
    save('ZUBR',v,t,['Chassis']*len(v),{'Chassis':[None,[0,0,0]]},img)


def lst():
    a=np.load(R/'072/raw.npz')
    v=center(a['v'][:,:,[1,0,2]],[-119.5/106.519,16.4/15.988,1.056],3.2)
    mats=[]
    for i,(_,color,file) in enumerate(json.loads((R/'072/mats.json').read_text())):
        rgb=tuple(int(x*180+12) for x in color[:3])
        if i==32:rgb=(151,163,167)
        if i==3:rgb=(34,56,62)
        mats.append((R/'072'/file if file else None,rgb))
    t,img=atlas('LST072',mats,a['m'],a['t'])
    g=a['g']
    # SketchUp uses inside-out shells for the hull and bow doors.
    flip=np.isin(g,[131,132,133,134])
    v[flip]=v[flip,::-1]
    t[flip]=t[flip,::-1]
    gate=np.isin(g,[132,133])
    pivot=[57.12,0,8.32]
    # Original bow leaves are thin sheets. Give the open door an inside.
    u=v[gate]-pivot
    uv=t[gate].copy()
    # Keep the door's source tile and UVs in a private texture.
    door=img.copy()
    door.paste((104,116,122),(0,0,512,512))
    save('BOW072',np.concatenate([u,u[:,::-1]]),np.concatenate([uv,uv[:,::-1]]),
         ['Chassis']*(2*len(u)),{'Chassis':[None,[0,0,0]]},door)
    nodes={'Chassis':[None,[0,0,0]],'HeliSpot':['Chassis',[-45,0,11.73]],
           'BowGate':['Chassis',pivot],'Tourelle_01':['Chassis',[44.3,0,11.6]],
           'Axe_Canon_01':['Tourelle_01',[44.6,0,13.1]],'Fx_Tourelle1_Tir_01':['Axe_Canon_01',[47,0,13.1]]}
    parts=np.full(len(v),'Chassis',dtype='U24')
    parts[g==519]='Tourelle_01'
    parts[(g==519)&(v.mean(1)[:,0]>45.6)]='Axe_Canon_01'
    save('LST072',v[~gate],t[~gate],parts[~gate],nodes,img)


def hexbase():
    # Parent's offset_model socket is 920.167 SPK units above the original foot.
    # An apothem above 762 clears the circular rim on all six faces.
    from rotary_scale import units
    rings=[]
    vertices=[]
    indices=[]
    for radius,z in [(896,-38),(937,5),(937,92),(926,104),(926,180),(938,190),
                     (938,222),(897,264),(842,264),(827,253),(0,253)]:
        angles=np.arange(6)*np.pi/3
        rings.append(np.column_stack([radius*np.cos(angles),radius*np.sin(angles),
                                      np.full(6,z-920.167)])/units('HEXBASE','sea'))
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(6):
            n=(i+1)%6
            vertices.extend([[a[i],a[n],b[n]],[b[n],b[i],a[i]]])
            indices.extend([[0,1,0,2,0,1,3,2,0,1][j]]*2)
    for i in range(1,5):
        vertices.append([rings[0][0],rings[0][i+1],rings[0][i]])
        indices.append(0)
    t,img=palette([(44,34,35),(106,39,39),(180,51,45),(207,167,98)],indices)
    save('HEXBASE',np.asarray(vertices),t,['Chassis']*len(t),{'Chassis':[None,[0,0,0]]},img)


if __name__=='__main__':
    for f in sys.argv[1:]:
        globals()[f]()
