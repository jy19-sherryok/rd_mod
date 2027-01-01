"""Unpack the provided SketchUp 071, excluding both complete aircraft nodes.
Run with Python, then batch46_export.py LPD071 GATE071 with Blender.
"""
from PIL import Image, ImageOps
from pathlib import Path
from lxml import etree as e
import zipfile,io,numpy as np
from model_sources import CHI
root=Path(__file__).resolve().parents[3]
art=root/'development/build/modeling/toolkit-workspace/imports/wz8'
archive=zipfile.ZipFile(CHI / "071.zip")
z=zipfile.ZipFile(io.BytesIO(archive.read('source/china+ddd+s.zip')))
x=e.fromstring(z.read('model.dae'))
for n in x.iter():n.tag=e.QName(n).localname
ids={n.get('id'):n for n in x.iter() if n.get('id')}
def walk(n,m=np.eye(4),path=''):
 if n.find('matrix') is not None:m=m@np.fromstring(n.findtext('matrix'),sep=' ').reshape(4,4)
 path+='/'+str(n.get('id','-')).removeprefix('ID')
 for g in n.findall('instance_geometry'):
  mesh=ids[g.get('url')[1:]].find('mesh')
  if not len(mesh.findall('triangles')):continue
  p=np.fromstring(mesh.findtext('source/float_array'),sep=' ').reshape(-1,3)
  p=(p@m[:3,:3].T+m[:3,3])*.0254
  yield path,g,mesh,p
 for b in n.findall('node')+[ids[i.get('url')[1:]] for i in n.findall('instance_node')]:yield from walk(b,m,path)
rows=list(walk(x.find('.//visual_scene')))

# Single material. Fold whole UV islands into atlas cells. SketchUp emits
# the back of each surface separately, often with an unrelated material.
cells={7:(0,0,2048),727:(0,0,2048),42:(2048,0,2048),1794:(0,2048,2048),
       5084:(2048,2048,1024),6552:(3072,2048,1024),9005:(2048,3072,512),
       9516:(2560,3072,512),14045:(3072,3072,512),18698:(3584,3072,512)}
atlas=Image.new('RGB',(4096,4096),(146,157,164))
for i,(u,v,w) in cells.items():
 name=ids['ID'+str(i)].get('name')
 src=next(a for a in archive.namelist() if Path(a).stem==name)
 pic=Image.open(io.BytesIO(archive.read(src))).convert('RGB')
 atlas.paste(pic.resize((w,w),Image.Resampling.LANCZOS),(u,v))
def uvmap(mid,uv):
 if mid not in cells:return np.full_like(uv,.94)*[.95,.03]
 u,v,w=cells[mid]
 uv-=np.floor(uv.mean(1))[:,None,:]
 # Wrap tiled panels with a large span onto a single tile.
 broad=(uv.max(1)>1.005)|(uv.min(1)<-.005)
 extent=np.ptp(uv,axis=1)
 uv=np.where(broad[:,None,:],(uv-uv.min(1)[:,None,:])/np.maximum(extent[:,None,:],1.e-4),uv)
 return (np.clip(uv,0,1)*(w-6)+[u+3,4096-v-w+3])/4096
out={'LPD071':[],'GATE071':[]}
excluded=set()
for path,g,m,p in rows:
 groups=path.split('/')
 heli=set(groups)&{'20565','23543'}
 if heli:
  excluded.update(heli)
  continue
 door='14631' in groups
 geom=g.get('url')
 # Large connected components, deck fittings, mast and crane groups.
 if not door and geom!='#ID1793' and np.ptp(p,axis=0).max()<1.25:continue
 for t in m.findall('triangles'):
  mapping=g.find(".//instance_material[@symbol='%s']"%t.get('material'))
  mid=int(mapping.get('target')[3:])
  v=np.fromstring(t.findtext('p'),sep=' ',dtype=int).reshape(-1,3,len(t.findall('input')))
  pts=p[v[:,:,0]]
  a=t.find("input[@semantic='TEXCOORD']")
  uv=np.zeros((*v.shape[:2],2))
  if a is not None:
   src=ids[a.get('source')[1:]]
   uv=np.fromstring(src.findtext('float_array'),sep=' ').reshape(-1,2)[v[:,:,int(a.get('offset'))]]
  normals=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
  area=np.linalg.norm(normals,axis=1)/2
  if not door and area.sum()<min(32,len(pts)*.12) and np.ptp(p,axis=0).max()<7:continue
  if mid in (17,27) and len(m.findall('triangles'))>1:continue
  if geom=='#ID1793' and mid!=1794:continue
  if len(m.findall('triangles'))>1 and mid==727 and geom!='#ID1137':continue
  if geom=='#ID1137' and mid!=727:continue
  c=pts.mean(1)
  # Cut an aperture through the inner transom, retaining outer bulwarks.
  mask=area>1.e-6
  if not door:mask&=~((c[:,1]<-96)&(abs(c[:,0])<10.8)&(c[:,2]>.05)&(c[:,2]<9.9))
  pts=pts[:,:,[1,0,2]]*[1,-1,1]
  out['GATE071' if door else 'LPD071'].append(np.dstack((pts,uvmap(mid,uv)))[mask])
assert excluded=={'20565','23543'}
# Inner surfaces of the flooded well, independent of the ramp.
def quad(a,b,c,d):
 panel=np.array([[a,b,c],[a,c,d]],dtype=float)
 for tri in (panel,panel[:,::-1]):
  out['LPD071'].append(np.dstack((tri,np.full((2,3,2),[.81,.04]))))
for sign in (-1,1):
 y=sign*11.3
 quad((-102,y,-.2),(-53,y,-.2),(-53,y,10.4),(-102,y,10.4))
quad((-53,-11.3,-.2),(-53,11.3,-.2),(-53,11.3,10.4),(-53,-11.3,10.4))
quad((-102,-11.3,10.4),(-102,11.3,10.4),(-53,11.3,10.4),(-53,-11.3,10.4))
for key,a in out.items():
 m=np.concatenate(a)
 print(key,len(m),m[:,:,:3].min((0,1)),m[:,:,:3].max((0,1)))
 np.save(art/(key+'.npy'),m)
from batch48_landing import prepare
prepare(art,atlas)
