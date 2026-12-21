"""Render the actual platform on each private deck card. No reference photo in the pack."""
from strait_mesh import *
from batch46_checks import raster
from weapon_targets import strait
from strait_sources import WS
from PIL import ImageDraw,ImageFont
import re
from math import pi,sin,cos

F=OUT/'cards'
F.mkdir(exist_ok=True)
def donor_sources():
    # Bootstrap from the previous or freshly packed unit graph, before Blender.
    from weapon_targets.build_data import APSEditor,Edat,MEMBER,STAGE
    from weapon_targets.c625 import appearance,mesh
    db=APSEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    rows=json.loads((STAGE/'report.json').read_bytes())['strait']['cards']
    files={}
    for c in rows:
        if c['index'] or c['code'] in strait.ART or c['code'] in strait.UNIFORM:continue
        modules=dict(db.read(c['unit'])['Modules'])
        root=db.read(appearance(db,modules['ApparenceModel']))
        files[c['code']]=db.read(mesh(db,root)['ref'])['FileName']
    (OUT/'donor.json').write_text(json.dumps(files))
if __name__=='__main__' and sys.argv[1:]==['donors']:
    donor_sources()
    sys.exit()
natives=json.loads((OUT/'donor.json').read_bytes())
aliases=json.loads((OUT/'card_sources.json').read_bytes())
def geometry(code):
    if code in strait.UNIFORM:
        k=strait.ART[strait.UNIFORM[code]][0]
        a=np.load(WS.parent/'people/local'/(k+'.npz'))
        v=a['v'][a['f']][:,:,[0,2,1]]*[1,-1,1]
        # Portrait closeup. Exclude extended forearms and the rifle in bind pose.
        # Lower the upper sleeves around the shoulder seam for the portrait.
        # The animation mesh retains its rest pose.
        spread=np.maximum(abs(v[:,:,1])-.38,0)
        v[:,:,2]-=spread*1.25
        v[:,:,1]-=np.sign(v[:,:,1])*spread*.32
        keep=(v.mean(1)[:,2]>2.89)&(abs(v.mean(1)[:,1])<.70)
        return v[keep],a['uv'][keep],np.asarray(Image.open(ART/(k+'_paint.png')))
    k=strait.ART.get(code)
    if k or code=='US181':
        file=OUT/k if k else OUT.parent/'chi47/FPVFO'
        a=np.load(file/'prepared.npz')
        return a['v'],a['t'],np.asarray(Image.open(ART/((k or 'FPVFO')+'_paint.png')))
    if code in ('US146','TW007'):
        from strait_shapes import Model
        a=Model()
        for j in range(4):
            for sign in [-1,1]:
                a.box(5*j,sign*6,1.5,4.9,4.6,3,-6)
                a.taper(5*j,sign*6,3,4.9,4.6,1.95,-7,.55)
        for x in (1,13):
            for s in [-1,1]:a.tube((x,s*1.3,0),(x,0,9),.13,-3)
            a.box(x,0,8.9,3.4,.2,1.2,-1)
        v=np.concatenate([v for v,c,p in a.data]);m=np.concatenate([np.full(len(v),c)for v,c,p in a.data])
        uv=np.zeros((*v.shape[:2],2),'f')
        paint('localFOB','land',[],v,uv,m)
        return v,uv,np.asarray(Image.open(ART/'localFOB_paint.png'))
    key=re.sub('[^a-z0-9_]', '_','_'.join(natives[code].lower().split('/')[-2:]).split('.')[0]).replace('super_chinook','chinook')
    src=aliases[key]
    d,v,t,o,m=read(src)
    j=max(range(len(d['objects'])),key=lambda j:d['objects'][j][1])
    v,t,m=[z[o==j] for z in (v,t,m)]
    tex=[]
    for idx in np.unique(m):
        link=next((p for b,f,p,targets in d['mats'][idx][1] if 'Base Color' in targets and p),None)
        image=Image.open(OUT/'in'/src/link).convert('RGB').resize((768,768)) if link else Image.new('RGB',(768,768),(115,118,94))
        t[m==idx,:,0]=t[m==idx,:,0].clip(0,1)+len(tex)
        tex.append(np.asarray(image))
    t[:,:,0]/=len(tex)
    return v,t,np.concatenate(tex,1)

def render(c):
    code=c['code']
    v,t,tex=geometry(code)
    inf=code in strait.UNIFORM
    fly=c['branch']=='AIR' or strait.ART.get(code,'--')[2:] in strait.GEARS or c['rotary'] or code in ('US049','US050','US181')
    sea=c['branch']=='NAV' and not fly
    seed=int(hashlib.sha256(c['source'].encode()).hexdigest()[:8],16)
    rng=np.random.default_rng(seed)
    az,el=np.radians([(rng.uniform(22,48) if inf else rng.uniform(49,69) if not sea else rng.uniform(56,76))*(1 if seed%3 else -1),
                      rng.uniform(12,23) if not inf else rng.uniform(-7,5)])
    x=np.array([sin(az),cos(az),0]);z=np.array([cos(az)*cos(el),-sin(az)*cos(el),sin(el)])
    rot=np.stack([x,-np.cross(z,x),z],axis=1)
    v=v/np.ptp(v,(0,1)).max()
    q=v@rot;lo=q.min((0,1));hi=q.max((0,1))
    width,h=656,336
    scale=min(625/(hi[0]-lo[0]),(412 if inf else 293)/(hi[1]-lo[1]))
    q[:,:,:2]=(q[:,:,:2]-(hi[:2]+lo[:2])/2)*scale+[329.3,215.2 if inf else 165.1]
    depth,_,face,_=raster(q.astype('f'),width,h)
    yy,xx=np.indices((h,width));y=yy/h
    horizon=.57 if not fly else 1.18
    clouds=np.zeros_like(y)
    for size in [5,14,35,80]:
        clouds+=np.asarray(Image.fromarray(rng.normal(0,1,(size,size)).astype('f')).resize((width,h),Image.Resampling.BICUBIC))*27/size**.34
    sky=(np.array([78,117,146])+np.clip(y/horizon,0,1)[:,:,None]*[122,94,71]+clouds[:,:,None])
    if not fly:
        if sea:
            water=np.array([52,100,123])+(clouds*.5+rng.normal(0,8,y.shape)+np.sin(yy*.36)*8)[:,:,None]
            sky[y>horizon]=water[y>horizon]
        else:
            ground=np.array([128,122,90])+(clouds+18*y+rng.normal(0,10,y.shape))[:,:,None]
            edge=horizon+.003*clouds
            ground[y<edge+.065]*=.54
            sky[y>edge]=ground[y>edge]
            sky*=1-.61*np.exp(-((xx-321)/239)**2-((yy-268)/36)**2)[:,:,None]
    mask=face>=0
    if sea:mask&=yy<274
    ids=face[mask];p=q[ids,:,:2]
    m=np.stack([xx[mask],yy[mask]],1)+.5-p[:,0]
    b=p[:,1]-p[:,0];a=p[:,2]-p[:,0]
    def det(u,v):return u[:,0]*v[:,1]-u[:,1]*v[:,0]
    n=det(a,b);u=det(m,b)/n;w=det(a,m)/n
    uv=(t[ids]*np.stack([1-u-w,w,u],1)[:,:,None]).sum(1)
    ix=np.nan_to_num(uv[:,0]).clip(0,1)*(tex.shape[1]-1);iy=(1-np.nan_to_num(uv[:,1]).clip(0,1))*(tex.shape[0]-1)
    rgb=tex[iy.astype(int),ix.astype(int),:3].astype(float)
    normals=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    normals/=np.maximum(1e-10,np.linalg.norm(normals,axis=1,keepdims=True))
    light=np.clip(.64+.69*normals@np.array([.48,-.37,.76])+.26*normals@z,.38,1.55)
    sky[mask]=rgb*light[ids,None]+[6,7,8]
    sky+=rng.normal(0,4,y.shape)[:,:,None]
    im=Image.fromarray(sky.clip(0,255).astype('B')).resize((164,84),Image.Resampling.LANCZOS).filter(ImageFilter.UnsharpMask(1,74,2))
    d=ImageDraw.Draw(im)
    # The UI places its own flag over the portrait.
    if c['index'] or inf or c['tags']:
        badge=' '.join(c['tags']) or (c['name'].split(" '")[0] if inf else c['name'].split(' ',1)[-1])
        if c['index'] and 'LINK' in c['name']:badge='LINK'
        font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',10)
        d.rectangle((0,70,min(160,font.getlength(badge)+8),83),fill='#162a33')
        d.text((4,71),badge,font=font,fill='#e9eee5')
    im.save(F/(c['source']+'.png'))
    return im

if __name__=='__main__':
    from weapon_targets.build_data import STAGE
    rows=json.loads((STAGE/'report.json').read_bytes())['strait']['cards']
    board=Image.new('RGB',(164*9,84*math.ceil(len(rows)/9)))
    for i,c in enumerate(rows):
        print(i,c['source'],flush=True)
        board.paste(render(c),(i%9*164,i//9*84))
    board.save(OUT/'deck.jpg',quality=94)
