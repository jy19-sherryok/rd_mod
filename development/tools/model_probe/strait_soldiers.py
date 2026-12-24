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


def sleeves():
    """Close each native sleeve under the vest, without the donor's torso flaps."""
    from squad_body import shells

    bv, bf = base['v'], base['f']
    shell = np.isin(np.arange(len(bv)), shells(bv, bf)[0])
    arms = shell & (abs(bv[:, 2]) > .285) & (bv[:, 1] > 2.63) & (bv[:, 1] < 3.29)
    faces = bf[arms[bf].any(1)]
    # The nine-edge seams precede the shoulder on both sides of this bind pose.
    faces = faces[abs(bv[faces, 2].mean(1)) > .43]
    ref = np.load(local / 'S02191.npz')
    mask = np.flatnonzero(ref['weights'][:, [21, 23]].sum(1) < .01)
    points, idx = np.unique(bv[faces].reshape(-1, 3), axis=0, return_inverse=True)
    dist, index = cKDTree(ref['v'][mask]).query(points)
    assert dist.max() < .00001
    weights = ref['weights'][mask[index]]
    f = idx.reshape(-1, 3)
    edges = np.concatenate([f[:, [i, (i+1) % 3]] for i in range(3)])
    _, ids, counts = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    seam = edges[ids[counts == 1]]
    assert counts.max() == 2 and len(seam) == 18
    # Keep the inner edge on the upper spine. Let the outer edge rotate with
    # the original clavicle and arm. No doubled faces or motion-root weights.
    for sign in (-1, 1):
        border = seam[points[seam[:, 0], 2] * sign > 0]
        a, b = border.T
        assert len(a) == 9 and set(a) == set(b)
        inset = points[a].copy()
        inset[:, :2] = (inset[:, :2] - [-.095, 3.06]) * [1.02, 1.20] + [-.055, 3.065]
        inset[:, 2] = sign * .26
        center = len(points) + len(a)
        lookup = dict(zip(a, range(len(points), center)))
        points = np.vstack([points, inset, [-.055, 3.045, sign * .18]])
        inner = np.zeros((len(a)+1, 41))
        inner[:, 4] = 1
        weights = np.vstack([weights, inner])
        for u, v in border:
            i, j = lookup[u], lookup[v]
            f = np.vstack([f, [v, u, i], [v, i, j], [j, i, center]])
    mesh = trimesh.Trimesh(points, f, process=False)
    assert mesh.is_volume and mesh.body_count == 2
    assert not weights[:, [0, 21, 23]].any()
    return points[f][:, :, [0, 2, 1]] * [1, -1, 1], weights[f]


def fit_body(v):
    # Work in the same T-pose coordinates as S02191. Nearest vertex alone
    # assigned waist kit to the motion root and hands to the forearm.
    q=v.reshape(-1,3)
    x,y,z=q.T
    side=np.where(y<0,-1.,1.)
    span=np.abs(y)
    arm=np.clip((span-.47)/.35,0,1)*np.clip((z-2.15)/.35,0,1)
    leg=np.clip((1.94-z)/.63,0,1)
    z+=arm*(3.00-np.median(z[span>1.63])) if np.any(span>1.63) else 0
    for sign in (-1,1):
        tips=(span>1.6)&(side==sign)&(arm>.9)
        if tips.any():
            x+=arm*(side==sign)*(.235-np.median(x[tips]))*np.clip((span-.64)/.99,0,1)
        boots=(z<.4)&(side==sign)
        if boots.any():
            y+=leg*(side==sign)*(.336*sign-np.median(y[boots]))
    # Search the actual Chinese body. Exclude carried objects, face and
    # motion root from elbow, leg and torso matches, even at seam vertices.
    ref=np.load(local/'S02191.npz')
    bones=ref['weights'].argmax(1)
    out=np.zeros((len(q),41),'f')
    def transfer(mask,allowed):
        indices=np.flatnonzero(np.isin(bones,allowed))
        p=q[mask][:,[0,2,1]]*[1,1,-1]
        dist,ix=cKDTree(ref['v'][indices]).query(p,k=5)
        coeff=(dist+.008)**-2
        weights=(ref['weights'][indices[ix]]*coeff[:,:,None]).sum(1)
        weights[:,~np.isin(np.arange(41),allowed)]=0
        weights[weights<np.sort(weights,axis=1)[:,-3,None]]=0
        out[mask]=weights/weights.sum(1,keepdims=True)
    for sign in (-1,1):
        left=sign>0
        offset=0 if left else 4
        shoulder=7 if left else 17
        half=side==sign
        arms=half&(span>.39)&(z>2.58)&(z<3.38)
        legs=half&(z<1.96)
        transfer(legs,[2,*range(32+offset,36+offset)])
        transfer(arms,[4,*range(shoulder,shoulder+4)])
        hand=arms&(span>1.55)
        out[hand]=0;out[hand,shoulder+3]=1
        transfer(half&~arms&~legs,[2,3,4,5])
    head=(z>3.30)&(span<.48)
    out[head]=0;out[head,6]=1
    assert np.isfinite(out).all() and not out[:,[0,21,23]].any()
    return out.reshape(-1,3,41)

def build(uniform,secondary):
    src=keys[uniform];key='BU'+uniform+('B' if secondary else 'A')
    root=OUT/key;root.mkdir(exist_ok=True)
    tiles=[];data=[]
    def add(k,v,t,m,weights=None):
        if weights is None:
            v=np.ascontiguousarray(v)
            weights=fit_body(v)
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
    limbs,skin=sleeves()
    tone={'UMAR':-16,'UARM':-17,'ULIT':-18,'USOF':-19,'TARM':-6,'TLIT':-6}[uniform]
    material=np.where(abs(limbs[:,:,1].mean(1))>1.54,-7,tone)
    add(None,limbs,np.zeros((*limbs.shape[:2],2)),material,skin)
    # Retain original collar and armour. Cut inside the new sleeve cap.
    def outside_sleeve(model):
        centre=model.mean(1)
        return ~((np.abs(centre[:,1])>.39)&(centre[:,2]>2.59)&(centre[:,2]<3.38))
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
        # A joined crown and visor remain on the face island after the
        # separate helmet objects are gone. Trim inside the new brim.
        body=v[o==0].copy()
        limit=3.685 if uniform=='TARM' else 3.702
        keep&=outside_sleeve(body)
        keep&=body[:,:,2].min(1)<limit
        top=body[:,:,2]>limit-.068
        body[:,:,2]=np.minimum(body[:,:,2],limit+.009)
        for axis,cap in [(0,.266),(1,.212)]:
            body[:,:,axis][top]=body[:,:,axis][top].clip(-cap,cap)
        w=weights[a['faces']]
        w[top]=0;w[:,:,6][top]=1
        add(donor,body[keep],t[o==0][keep],m[o==0][keep],w[keep])
        if uniform=='TARM':
            solid([(.01,3.66,.289,.246),(.01,3.76,.283,.247),(.01,3.86,.24,.213),(.01,3.938,.151,.133),(.01,3.962,.07,.065)],-5)
            solid([(.01,3.646,.311,.26),(.01,3.678,.304,.257)],-10)
            for sign in [-1,1]:
                geo(trimesh.creation.cylinder(segment=[[.025,.221*sign,3.679],[.119,.133*sign,3.323]],radius=.019,sections=7),-7)
        else:
            solid([(.025,3.67,.267,.218),(.002,3.84,.254,.211),(-.04,3.893,.169,.16)],-6)
            solid([(.276,3.662,.179,.201),(.254,3.699,.176,.213)],-7)
        x=.289 if uniform=='TARM' else .267
        geo(trimesh.creation.cylinder(segment=[[x-.046,0,3.769],[x+.008,0,3.769]],radius=.069,sections=18),-9)
        geo(trimesh.creation.cylinder(segment=[[x+.007,0,3.769],[x+.012,0,3.769]],radius=.035,sections=12),-10)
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
        if src!='SOF':
            u=np.abs(w[:,:,1])
            w[:,:,1]*=1.93/u.max()
            blend=np.clip((u-.32)/.46,0,1)
            w[:,:,2]+=blend*(3.015-np.median(w[:,:,2][u>u.max()*.92]))
        core=outside_sleeve(w)
        add(src,w[core],uv[keep][core],mat[keep][core])
    weapon=3 if secondary or uniform=='TLIT' else 2
    rifle=v[o==weapon].copy()
    rifle=(rifle-[.218,-1.789,3.015])*.85+[.218,-1.789,3.015]
    add(donor,rifle,t[o==weapon],m[o==weapon],21)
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
