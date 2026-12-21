"""Transfer six uniforms onto the native 41-bone Marine rig. Local inputs only."""
from strait_mesh import *
from strait_sources import WS
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from batch46_checks import audit

local=WS.parent/'people/local'
base=np.load(local/'base.npz')
keys={'TARM':'TWHEAVY','TLIT':'TWLIGHT','UARM':'HEAVY','ULIT':'LIGHT','UMAR':'MAR','USOF':'SOF'}
def build(uniform,secondary):
    src=keys[uniform];key='BU'+uniform+('B' if secondary else 'A')
    root=OUT/key;root.mkdir(exist_ok=True)
    tiles=[];data=[]
    def add(k,v,t,m,weights=None):
        if weights is None:
            idx=cKDTree(base['v']).query(v[:,:,[0,2,1]].reshape(-1,3)*[1,1,-1])[1]
            weights=base['weights'][idx].reshape(-1,3,41)
            head=(v[:,:,2]>3.32)&(abs(v[:,:,1])<.36)
            weights[head]=0;weights[:,:,6][head]=1
        elif isinstance(weights,int):
            w=np.zeros((*v.shape[:2],41),'f');w[:,:,weights]=1;weights=w
        m=np.broadcast_to(m,len(v)).copy()
        if k:
            d=json.loads((OUT/'in'/k/'meta.json').read_bytes())
            m[m>=0]+=len(tiles);tiles.extend((k,r)for r in d['mats'])
        data.append((v,t,m,weights))
    def geo(mesh,c):
        a=mesh.triangles
        add(None,a,np.zeros((len(a),3,2)),c,6)
    def solid(rings,color):
        pts=[[x+rx*np.cos(u),ry*np.sin(u),z]for x,z,rx,ry in rings for u in np.arange(24)*np.pi/12]
        geo(trimesh.convex.convex_hull(np.asarray(pts)),color)
    donor='TWLIGHT' if uniform=='TLIT' else 'TWHEAVY'
    d,v,t,o,m=read(donor);v=v*100
    if uniform.startswith('T'):
        a=np.load(OUT/'in'/donor/'skin0.npz')
        weights=np.zeros((len(a['verts']),41),'f')
        for j,n in enumerate(d['objects'][0][6]):weights[:,base['names'].tolist().index(n)]=a['weights'][:,j]
        x,ids=np.unique(a['verts'].round(5),axis=0,return_inverse=True)
        f=ids[a['faces']];i=f.ravel();j=np.roll(f,1,axis=1).ravel()
        n,group=connected_components(coo_matrix((np.ones(len(i)),(i,j)),shape=(len(x),len(x))),directed=False)
        helmet=[z for z in range(n)if x[group==z,2].min()>.032 and x[group==z,2].max()>.035]
        assert len(helmet)==2
        keep=~np.isin(group[f[:,0]],helmet)
        add(donor,v[o==0][keep],t[o==0][keep],m[o==0][keep],weights[a['faces'][keep]])
        if uniform=='TARM':
            solid([(.01,3.56,.327,.284),(.01,3.7,.32,.29),(.01,3.84,.26,.23),(.01,3.933,.15,.135),(.01,3.95,.07,.065)],-5)
            solid([(.01,3.55,.35,.306),(.01,3.59,.341,.296)],-10)
            for sign in [-1,1]:
                geo(trimesh.creation.cylinder(segment=[[.025,.24*sign,3.59],[.119,.133*sign,3.323]],radius=.019,sections=7),-7)
        else:
            solid([(.025,3.634,.298,.255),(.002,3.856,.258,.216),(-.04,3.91,.155,.167)],-6)
            solid([(.294,3.61,.212,.23),(.268,3.65,.197,.242)],-7)
        x=.329 if uniform=='TARM' else .30
        geo(trimesh.creation.cylinder(segment=[[x-.046,0,3.724],[x+.008,0,3.724]],radius=.069,sections=18),-9)
        geo(trimesh.creation.cylinder(segment=[[x+.007,0,3.724],[x+.012,0,3.724]],radius=.035,sections=12),-10)
    else:
        detail,model,uv,obj,mat=read(src)
        keep=np.ones(len(model),bool)
        if src=='MAR':
            keep=mat!=1
            # Open the arms from the relaxed pose, retaining sleeve and glove UVs.
            for i in (14,15,16):
                q=model[obj==i].copy()
                sign=np.sign(q[:,:,0])
                dx=abs(q[:,:,0])-.197;dz=q[:,:,2]-1.493
                angle=.658
                q[:,:,0]=sign*(.194+dx*np.cos(angle)-dz*np.sin(angle))
                q[:,:,2]=1.433+dx*np.sin(angle)+dz*np.cos(angle)
                model[obj==i]=q
        if src=='SOF':
            p=model.mean(1)
            keep=(mat>=2)&(mat!=6)&~(np.isin(mat,[2,4])&(abs(p[:,0])>19.7)&(p[:,2]>91))
        w=model[keep][:,:,[1,0,2]]*[-1,1,1]
        w[:,:,2]-=w[:,:,2].min()
        w*=3.94/w[:,:,2].max()
        if src=='SOF':
            # The original SWAT model is posed holding a weapon. Use the straight sleeves of the US T-pose.
            _,a,b,c,h=read('HEAVY')
            arm=(abs(a[:,:,0].mean(1))>.171)&(a[:,:,2].mean(1)>1.23)
            arms=a[arm][:,:,[1,0,2]]*[-1,1,1]*2.08
            arms[:,:,2]+=.068
            add('HEAVY',arms,b[arm],h[arm])
        else:
            u=np.abs(w[:,:,1])
            w[:,:,1]*=1.93/u.max()
            blend=np.clip((u-.32)/.46,0,1)
            w[:,:,2]+=blend*(3.015-np.median(w[:,:,2][u>u.max()*.92]))
        add(src,w,uv[keep],mat[keep])
    weapon=3 if secondary or uniform=='TLIT' else 2
    add(donor,v[o==weapon],t[o==weapon],m[o==weapon],21)
    if secondary:
        _,a,b,c,h=read('TWHEAVY')
        add('TWHEAVY',a[c==4]*100,b[c==4],h[c==4],23)
    v,t,m,w=[np.concatenate(a) for a in zip(*data)]
    ids=oriented_ids(v);v,t,m,w=[a[ids]for a in (v,t,m,w)]
    assert np.isfinite(v).all() and np.min(w.sum(2))>.95
    w/=w.sum(2,keepdims=True)
    paint(key,'inf',tiles,v,t,m,2048)
    pix=np.array(Image.open(ART/(key+'_paint.png')))
    pos=(t.mean(1)*[1,-1]+[0,1])*(len(pix)-1)
    colors=pix[pos[:,1].astype(int),pos[:,0].astype(int)]
    audit(v,m,key,root/'check',w=292,h=241,shade=colors)
    # Preserve weapon hand and back assignments across the welded seams.
    v=v[:,:,[0,2,1]]*[1,1,-1]
    pool,idx=np.unique(np.concatenate([v,w],axis=2).reshape(-1,44).round(6),axis=0,return_inverse=True)
    np.savez(local/(key+'.npz'),v=pool[:,:3],f=idx.reshape(-1,3),uv=t,weights=pool[:,3:])
    print(key,len(v),len(pool),flush=True)
if __name__=='__main__':
    for uniform in sys.argv[1:] or keys:
        for secondary in (False,True):build(uniform,secondary)
    pic=Image.new('RGB',(3*292,2*241))
    for j,k in enumerate(keys):
        a=Image.open(OUT/('BU'+k+'A')/'check.jpg')
        pic.paste(a.crop((0,482,292,723)),(j%3*292,j//3*241))
    pic.save(OUT/'troops.jpg',quality=94)
