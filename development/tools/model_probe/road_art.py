"""CN003/013/034. Run with the segment_chi dependencies, then prepare_road.py."""
import json
import numpy as np
import trimesh
from PIL import Image, ImageFilter
from segment_chi import read, segment, source, SPEC, OUT, DEV

ART=DEV/'build/modeling/toolkit-workspace/imports/wz8'
MODELS={3:('Z09CMD','ZBL09'),13:('SX2300',),34:('PCL161','PCL161L')}


def finish(img,i,j,key):
    # Retain the supplied UV artwork. Local contrast restores hatch edges
    # without crushing the shadow detail in rubber or engine parts.
    width=2048 if i==3 else 1024
    img=img.convert('RGB').resize((width,width),Image.Resampling.LANCZOS)
    a=np.asarray(img,dtype=np.float32)
    light=a.mean(2)
    blur=np.asarray(img.filter(ImageFilter.GaussianBlur(4)),dtype=np.float32).mean(2)
    grain=np.random.default_rng(i*100+j).standard_normal(light.shape,dtype=np.float32)
    shade=1.09*light+.55*(light-blur)+grain*2.4+4
    color=a-light[:,:,None]
    if i==3:
        # Preserve red insignia and the black rubber in the common UV sheet.
        mask=np.clip((a[:,:,1]-a[:,:,2]-2)/16,0,1)*np.clip((a[:,:,1]-a[:,:,0]+25)/20,0,1)
        hue=[-.13,.08,.04] if key=='Z09CMD' else [-.08,.04,.15]
        color+=mask[:,:,None]*light[:,:,None]*np.asarray(hue)
    elif i==13:
        if j in (2,3,10,11,12,14):
            color+=light[:,:,None]*np.array([-.09,.045,.085])
        if j==15:
            color[:]=[-16,3,14]
    elif i==34:
        # Several supplied sheets encode luminance only.
        if j==7:
            shade+=29
            color[:]=[-3,2,-4]
        if j==13:
            shade+=23
            color[:]=[-13,2,14]
        if j in (0,3,4,6,9,14,15):
            if key=='PCL161L':
                # Warm sand paint, keeping the supplied cab and bed hues.
                shade+=light*.18
                color+=light[:,:,None]*np.array([.19,.055,-.17])
            else:
                color=color*.29+light[:,:,None]*np.array([-.075,.115,-.15])
    return Image.fromarray(np.clip(shade[:,:,None]+color,5,250).astype('uint8'))


def build(i):
    spec=json.loads(SPEC.read_bytes())[str(i)]
    v,f,g,m=read(i,spec['hash'])
    part,p=segment(i,v,f,g,m)
    scene=trimesh.load_scene(source(i),process=False)
    uv=[]
    images={}
    for j,n in enumerate(scene.graph.nodes_geometry):
        obj=scene.geometry[scene.graph[n][1]]
        assert len(obj.faces)==(m==j).sum()
        material=obj.visual.material
        tile=0 if i==3 else j
        if tile not in images:
            images[tile]=material.baseColorTexture or Image.new('RGB',(32,32),tuple(material.main_color[:3]))
        # Capture corner UVs before welding coincident vertices.
        coords=obj.visual.uv[obj.faces].copy()
        if i!=3:
            coords=(np.clip(coords,0,1)*.984+.008+[tile%4,3-tile//4])/4
        uv.append(coords)
    uv=np.vstack(uv)
    for key in MODELS[i]:
        atlas=Image.new('RGB',(4096,4096)) if i!=3 else finish(images[0],3,0,key)
        if i!=3:
            for tile,img in images.items():
                t=finish(img,i,tile,key)
                t=Image.fromarray(np.pad(np.asarray(t.resize((1008,1008),Image.Resampling.LANCZOS)),
                                        ((8,8),(8,8),(0,0)),mode='edge'))
                atlas.paste(t,(tile%4*1024,tile//4*1024))
        atlas.save(ART/(key+'_paint.png'),compress_level=2)
    if i==3:
        # Both HJ-73 bodies, tail fins and nose cones are separate islands.
        part[np.isin(g,np.arange(140,154))]=''
        part[np.isin(g,[160,161,165,166,167,168])]='Rails'
        for n,s in enumerate((-1,1),1):
            p[f'AA_1_{n}']=(-15.9,s*15.075,33)
    if i==34:
        # Keep the side handling mechanism attached to its cradle. Set
        # a neutral barrel elevation that clears the armoured cab roof.
        part[(part=='Canon_01')&(v[f].mean(1)[:,0]>32.5)&(g!=198)]='Tourelle_01'
        part[(part=='Tourelle_01')&(m!=9)]='Chassis'
        p['Canon_01']=(17.5,-1.75,23.35)
        p['Fx_Tourelle1_Tir_01']=(-50,-1.75,35.1)
    scale=spec['length']/100
    def world(points):
        return (points-spec.get('center',np.zeros(3)))*scale*([-1,-1,1] if i==34 else [1,1,1])
    v=world(v)
    piv={k:world(np.asarray(val)).tolist() for k,val in p.items()}
    if i==34:
        # The 180-degree change of forward direction also swaps wheel sides.
        for side,other in (('G','D'),('D','G')):
            for n in (1,2,3):
                name=f'Roue_{side}{n}'
                piv[name]=world(np.array(p[f'Roue_{other}{n}'])).tolist()
        left=part.copy()
        for side,other in (('G','D'),('D','G')):
            for n in (1,2,3):
                part[left==f'Roue_{side}{n}']=f'Roue_{other}{n}'
    # Preserve the UV seams of the high-detail truck. Rigid subassemblies
    # keep each skinned vertex buffer within the packed-format budget.
    fixed=part=='Chassis'
    if i==13:
        part[fixed & (m==3)]='Cab'
        part[fixed & (m==8)]='Engine'
        part[fixed & (m==11)]='Bed'
        part[fixed & (m==5) & (v[f].mean(1)[:,0]<0)]='FrameRear'
        part[fixed & (m==5) & (v[f].mean(1)[:,0]>=0)]='FrameFront'
    if i==34:
        part[fixed & np.isin(m,[0,5,6,10,11,12,13,15])]='Cab'
    out={}
    names=sorted(set(part)-{''})
    for name in names:
        rows=np.flatnonzero(part==name)
        idx,faces=np.unique(f[rows],return_inverse=True)
        verts=v[idx]
        faces=faces.reshape(-1,3)
        if name=='Canon_01' and i==34:
            origin=piv[name]
            axis=np.array(piv['Fx_Tourelle1_Tir_01'])-origin
            a=np.arctan2(axis[2],axis[0])-np.deg2rad(16)
            c,s=np.cos(a),np.sin(a)
            verts=(verts-origin)@np.array([[c,0,-s],[0,1,0],[s,0,c]])+origin
            piv['Fx_Tourelle1_Tir_01']=(origin+axis@np.array([[c,0,-s],[0,1,0],[s,0,c]])).tolist()
        t=verts[faces]
        ok=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)>1e-8
        out[name+'_v']=verts
        out[name+'_f']=faces[ok]
        out[name+'_uv']=uv[rows][ok]
    if i==34:
        # Recess glazing inside the empty armoured window apertures.
        panes=[]
        for y in (-12.9,9.2):
            panes.append([(-26.35,y,21.32),(-18.1,y,21.32),(-18.1,y,25.1),(-25.35,y,25.1)])
        for low,high in [(-12.3,-.22),(1.45,8.9)]:
            panes.append([(-27.95,low,21.8),(-27.95,high,21.8),(-26.57,high,26.4),(-26.57,low,26.4)])
        q=np.array([[0,1,2],[0,2,3],[2,1,0],[3,2,0]])
        faces=np.vstack([q+4*n for n in range(len(panes))])
        out['Cab_f']=np.vstack([out['Cab_f'],faces+len(out['Cab_v'])])
        out['Cab_v']=np.vstack([out['Cab_v'],world(np.array(panes).reshape(-1,3))])
        out['Cab_uv']=np.vstack([out['Cab_uv'],np.tile([.375,.125],(len(faces),3,1))])
    np.savez(OUT/f'road{i}.npz',meta=json.dumps(dict(names=names,pivots=piv)),**out)
    print(i,len(f),names,flush=True)


if __name__=='__main__':
    for index in MODELS:
        build(index)
