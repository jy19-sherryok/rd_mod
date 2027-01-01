"""Segment the supplied CHI game art into rigid parts before reduction.

Run with Python 3.11, trimesh 5.2.5, scipy, numpy and fast-simplification.
Coordinates are in the imported artwork's bounding box (100 units wide).
"""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import trimesh
import fast_simplification
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from model_sources import CHI

DEV = Path(__file__).resolve().parents[2]
SRC = CHI
OUT = DEV/'build/modeling/chi-parts'
SPEC = DEV/'mod/chi_models.json'
CH, YAW, PITCH = 'Chassis','Tourelle_01','Canon_01'


def source(i):
    path, = SRC.glob(f'CN{i:03d}_*')
    if path.is_file():
        return path
    if i==50:
        return next(path.glob('*.gltf'))
    p, = [p for p in path.glob('*.obj') if not p.stem.endswith('_view')]
    return p


def read(i,expected):
    p=source(i)
    sha=hashlib.sha256(p.read_bytes())
    if p.suffix=='.gltf':
        sha.update(p.with_suffix('.bin').read_bytes())
    if sha.hexdigest()!=expected:
        raise ValueError(f'{p.name} changed. Review mesh groups before importing.')
    scene=trimesh.load_scene(p,process=False,skip_materials=True)
    vs,fs,ids=[],[],[]
    for node in scene.graph.nodes_geometry:
        t,key=scene.graph[node]
        mesh=scene.geometry[key]
        if not hasattr(mesh,'faces'):
            continue
        fs.append(mesh.faces+sum(map(len,vs)))
        vs.append(trimesh.transform_points(mesh.vertices,t))
        ids.append(np.full(len(mesh.faces),len(ids)))
    v,ix=np.unique(np.round(np.concatenate(vs),6),axis=0,return_inverse=True)
    f=ix[np.concatenate(fs)]
    a,b,c=f.T
    edges=coo_matrix((np.ones(f.size),(np.r_[a,b,c],np.r_[b,c,a])),shape=(len(v),len(v)))
    _,groups=connected_components(edges,directed=False)
    v=v[:,[0,2,1]]*[1,-1,1] if i in (2,3,38,50) else v[:,[2,0,1]]
    v-=(v.min(0)+v.max(0))/2
    v[:,2]-=v[:,2].min()
    v*=100/np.ptp(v[:,0])
    return v,f,groups[a],np.concatenate(ids)


def segment(i,v,f,g,m):
    # Group disconnected islands by their bounds, not the triangle centroid.
    # Wheels, rotor blades and long tubes must remain whole when they rotate.
    lo=np.full((max(g)+1,3),np.inf)
    hi=-lo.copy()
    np.minimum.at(lo,g,v[f].min(1))
    np.maximum.at(hi,g,v[f].max(1))
    x,y,z=((hi+lo)/2)[g].T
    dx,dy,dz=(hi-lo)[g].T
    part=np.full(len(f),CH,dtype='U24')
    pivots={}
    def turret(turn,tilt,end):
        pivots[YAW]=turn
        pivots[PITCH]=tilt
        pivots['Fx_Tourelle1_Tir_01']=end
    if i in (1,2):
        if i==1:
            hub=(9.24,-.22,20.36)
            tail=(-41.24,-2.72,18.44)
            part[(lo[g,2]>=19.8)&(x>-35)]='Helice_LS_1'
            part[np.isin(m,[19,20])]='Helice_LS_2'
        else:
            hub=(-12.32,0,22.1)
            tail=(40.91,-2.74,20.7)
            part[np.isin(g,[0,14,15,35,36,43,44,45,46,47,48,49,50])]='Helice_LS_1'
            part[np.isin(g,[65,66,68,69,70,71])]='Helice_LS_2'
            part[np.isin(g,[16,17,*range(20,30),*range(31,35),*range(37,43)])]='Rack'
            part[np.isin(g,[3,4,5,56,57,58,59])]='Wheels'
        pivots.update(Helice_LS_1=hub,Helice_LS_2=tail)
    if i==3:
        part[m==10]=YAW
        part[(m==8)|(m==0)]=PITCH
        turret((-16,0,26),(-5,0,30.7),(20.4,0,30.7))
    if i==8:
        part[(abs(x)<15)&(lo[g,2]>35)]=''
    if i in (31,32):
        # The two closed cases were laid out beside the cab in the OBJ.
        cases=np.isin(g,[*range(24),*range(32,40),46,47,49,50,*range(51,58)])
        part[cases]=PITCH
        part[g==58]=YAW
        v[np.unique(f[cases])]+=(-43,10.04,10.1)
        turret((-31,4.96,10),(-31,4.96,16.2),(6.7,4.96,16.2))
    if i==33:
        # A single welded shell. Partition in side view, retaining the cab
        # and the empty support on the chassis. Export the load separately.
        a,b,c=v[f].mean(1).T
        line=np.interp(a,[-50,-44,-14,1,13,23,34,46],[22,14,15.5,16.5,17.75,18.35,18.65,20])
        take=(c>line)&(abs(b)<5.8)&(a>-44)
        part[take]='Load'
        part[(~take)&(c>13.25)&(a<-15)&(abs(b)<5.2)]=YAW
        turret((-36,0,13),(-36,0,15),(41,0,22))
        pivots['AA_1_1']=(0,0,20)
    if i==34:
        part[(x>10)&(z>16)&(abs(y+1.85)<9)]=YAW
        part[(m==9)&((z>21)|(g==198))]=PITCH
        turret((21,-1.85,16),(20,-1.85,23.2),(-50,-1.85,35))
    if i==38:
        part[(x<-9)&(z>13)&(abs(y)<11)]=YAW
        part[(x<-6)&(z>18)&(abs(y)<11)]=PITCH
        part[g<=60]=PITCH
        turret((-24,0,13),(-26,0,21),(14,0,21))
    if i==49:
        part[m==2]=YAW
        part[(m==2)&(x>1)&(abs(y+.53)<3.2)&(z>30)&(z<38)]=PITCH
        part[(m==2)&(x<-18)&(z>44)&(abs(y)<10)]='radar'
        part[(abs(y+.53)>14)&(z>29)&(z<39)&(x>-22)&(x<16)]='Canon_02'
        # All eight cylinders, including their inner shells, are replaced
        # by stock-controlled native subdepictions. Keep only the frame.
        part[np.isin(g,[127,128,155,156,188,189,194,195,502,503,506,507,532,533,538,539])]=''
        turret((-6,-.53,27.3),(2,-.53,33.8),(22.7,-.53,33.8))
        pivots.update(Tourelle_02=pivots[YAW],Canon_02=(-4,-.53,34.1),radar=(-23,-.53,44))
        for j in range(8):
            pivots[f'AA_1_{j+1}']=(-2.5,(-1)**j*(18.55 if j%4<2 else 15.8)-.53,36 if j<4 else 32.2)
        pivots['Fx_Tourelle2_Tir_01']=(15,16,34)
    if i==50:
        # The supplied rear pack is posed vertically. Rotate its complete
        # closed assembly back onto the bed around the same game pivot.
        part[x<-35]=PITCH
        part[(x<-29)&(x>=-35)&(z>10)]=YAW
        ix=np.unique(f[part==PITCH])
        v[ix,0],v[ix,2]=v[ix,2]-39,16.9-(v[ix,0]+43.5)
        turret((-37,0,10),(-37,0,16.9),(-9,0,16.9))
    if i not in (1,2):
        centers={3:([29.05,11.2,-12.55,-29.95],7.65,17.4),
          7:([34.45,-15.85,-34.95],8.14,14),8:([36.55,-30.35],9.05,17.4),
          12:([30.15,-13.8,-32.15],7.65,12),13:([25.7,-15.7,-33.1],7.3,13),
          31:([19.9,5.75,-19.15,-30.15,-41.15],4.45,7.8),
          33:([32.1,18.6,-7.5,-21.2,-37.3],3.9,7.65),
          34:([-29.85,11.5,25.75],5.55,10.75),38:([25.8,9,-18.95,-35.75],5.95,10.1),
          49:([35.35,15.35,-16.75,-37.05],7.65,18.2),50:([33.65,19.65,-13.45,-23.75],4.45,8.75)}
        xs,r,w=centers[31 if i==32 else i]
        mid={13:-.75,31:4.96,32:4.96,34:-1.85,49:-.53}.get(i,0)
        for j,cx in enumerate(xs,1):
            for sign,label in ((1,'G'),(-1,'D')):
                cy=mid+sign*w
                name='Roue_'+label+str(j)
                sel=(np.hypot(x-cx,z-r)<r*1.03)&(abs(y-cy)<r*.65)&(dx<2.2*r)&(dz<2.2*r)&(dy<1.45*r)
                if i==34:
                    sel&=m==8
                if i==49:
                    sel&=m==1
                assert sel.sum()>60,(i,name,sel.sum())
                part[sel]=name
                pivots[name]=(cx,cy,r)
    return part,pivots


def orient_z20(pts,faces,ids):
    # Mirrored source nodes have mixed handedness. Work per edge-connected
    # shell, retaining opposite windings on zero-volume two-sided sheets.
    mesh=trimesh.Trimesh(pts,faces,process=False)
    assert mesh.is_winding_consistent
    faces=faces.copy()
    panels=[]
    for rows in trimesh.graph.connected_components(mesh.face_adjacency,min_len=4):
        tri=pts[faces[rows]]
        a,b,c=(tri-tri.mean((0,1))).transpose(1,0,2)
        volume6=np.einsum('ij,ij->',a,np.cross(b,c))
        if volume6 < -1e-9:
            faces[rows]=faces[rows,::-1]
        if len(rows)<4000:
            continue
        assert volume6 < -500
        # Two six-edge openings along the engine cowls. Use the authored
        # rim vertices, without adding a second skin over neighbouring faces.
        shell=trimesh.Trimesh(pts,faces[rows],process=False)
        edges=shell.edges[trimesh.grouping.group_rows(shell.edges_sorted,require_count=1)]
        rim=np.unique(edges)
        x,y,z=pts[rim].T
        for s in (-1,1):
            lip=rim[(x>-4.1)&(x<-2.7)&(s*y>.9)&(z>1)]
            a,b,c,d,e,f=lip[np.argsort(pts[lip,0])]
            patch=np.array([[a,b,c],[b,d,c],[c,d,f],[d,e,f]])
            panels.extend(patch if (edges==[b,a]).all(1).any() else patch[:,::-1])
    assert len(panels)==8
    faces=np.vstack((faces,panels))
    assert trimesh.Trimesh(pts,faces,process=False).is_winding_consistent
    return faces,np.append(ids,np.full(len(panels),44))


def z8l_skin(pts,faces,groups,materials):
    # The SketchUp export pairs two different material IDs on each triangle.
    # Resolve the semantic material once, independent of source winding.
    vs,fs,inks=[],[],[]
    for group in np.unique(groups):
        sel=groups==group
        rows,inv=np.unique(np.sort(faces[sel]),axis=0,return_inverse=True)
        bits=np.zeros(len(rows),dtype=np.int64)
        np.bitwise_or.at(bits,inv.ravel(),1<<materials[sel])
        def has(i):
            return (bits & (1<<i))!=0
        idx,local=np.unique(rows,return_inverse=True)
        obj=trimesh.Trimesh(pts[idx],local.reshape(-1,3),process=False)
        obj.fix_normals(multibody=True)
        tri=obj.faces
        x,y,z=obj.triangles_center.T
        ink=np.full(len(rows),-1)
        if group in (0,14,15,45,46,47,65,66,69,70,71):
            ink[:]=np.select([has(13),has(4)],[4,7],default=5)
        elif group in (35,36,43,44,48,49,50,68,3,5,58,59,63,64):
            ink[:]=1
        elif group in (4,56,57):
            ink[:]=np.where(has(14),0,2)
        elif group in (16,17,20,21):
            ink[:]=np.where(has(12),2,0)
        elif group in (18,19,53):
            ink[:]=np.where(has(6),0,1)
        elif group==2:
            ink[:]=np.select([has(7),has(10)&(z<1.46),has(11)],[3,0,2],default=-1)
        elif group not in (1,30,51,52,54,55,60,61,62,67):
            ink[:]=1
        elif group==1:
            ink[:]=0
        # Closed solids need only the exterior. On open/non-manifold
        # shells give the back its own normals but identical UVs and ink.
        for winding in ([tri] if obj.is_watertight else [tri,tri[:,::-1]]):
            fs.append(winding+sum(map(len,vs)))
            vs.append(pts[idx])
            inks.append(ink)
    if 2 in groups:
        # Recess the back of the open tail-fold joint under the two lips.
        a=np.array([[-15.21,.24,.76],[-14.78,.24,.65],[-14.05,.12,1.52],[-14.73,.12,1.65]])
        for s in (1,-1):
            fs.append(np.array([[0,1,2],[2,3,0]])[:,::-s]+sum(map(len,vs)))
            vs.append(a*[1,s,1])
            inks.append(np.full(2,1))
    return np.vstack(vs),np.vstack(fs),np.concatenate(inks)


def build(i,spec):
    v,f,g,m=read(i,spec['hash'])
    parts,pivots=segment(i,v,f,g,m)
    scale=spec['length']/100
    offset=np.array(spec.get('center',[0,0,0]),float)
    if i in (1,2):
        offset[:2]=pivots['Helice_LS_1'][:2]
        offset[2]=3.15514/scale
    def world(p):
        return (p-offset)*scale*([-1,-1,1] if i in (2,34) else [1,1,1])
    v=world(v)
    meta=dict(pivots={k:world(p).tolist() for k,p in pivots.items()},original=len(f),parts={})
    out={}
    for name in sorted(set(parts)-{''}):
        sel=parts==name
        idx,faces=np.unique(f[sel],return_inverse=True)
        pts=v[idx]
        faces=faces.reshape(-1,3)
        old=pts[faces].mean(1)
        limit=830 if name.startswith('Roue_') else 13000 if name==CH else 4200
        if i==2:
            pts,faces,inks=z8l_skin(pts,faces,g[sel],m[sel])
            limit=len(faces)
        if len(faces)>limit:
            # Preserve fragile cab panels and closed faces before reducing fine detail.
            keep=np.zeros(len(faces),bool)
            if name==CH and i==1:
                # CN001's glazing and metal skin share edges. Keep the authored
                # boundary instead of sampling its material after simplification.
                keep=(g[sel]==11)|(m[sel]==24)
            if name==CH and i==7:
                keep=(g[sel]==31)|(m[sel]==11)
                limit=20500
            if name==CH and i in (38,50):
                span=np.ptp(pts[faces],axis=1)
                keep=(span.max(1)>.68)
            if name==PITCH and i==50:
                keep=np.ptp(pts[faces],axis=1).max(1)>.95
            ix,free=np.unique(faces[~keep],return_inverse=True)
            reduced,tri=fast_simplification.simplify(pts[ix],free.reshape(-1,3).astype(np.int32),
                    target_count=max(500,limit-int(keep.sum())),agg=5)
            fixed,remap=np.unique(faces[keep],return_inverse=True)
            faces=np.vstack((remap.reshape(-1,3),tri+len(fixed)))
            pts=np.vstack((pts[fixed],reduced))
        t=pts[faces]
        ok=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)>1e-7
        faces=faces[ok]
        assert len(faces) and np.isfinite(pts).all()
        out[name+'_v']=pts
        out[name+'_f']=faces
        out[name+'_m']=inks[ok] if i==2 else m[sel][cKDTree(old).query(pts[faces].mean(1))[1]]
        if i==1 and name==CH:
            # The frames are separate shells coincident with the fuselage.
            # Paint these seams into the airframe UV instead.
            ids=out[name+'_m']
            centers=pts[faces].mean(1)
            keep=(ids!=17)&~((ids==15)&(centers[:,2]>-1.8))
            # Sink only the stabilizer root caps into the tail boom.
            root=np.unique(faces[ids==24])
            root=root[abs(pts[root,1])<.11]
            pts[root,1]*=.54
            faces,ids=orient_z20(pts,faces[keep],ids[keep])
            out[name+'_m']=ids
            out[name+'_f']=faces
        meta['parts'][name]=len(faces)
    print(i,len(f),'->',sum(meta['parts'].values()),meta['parts'],flush=True)
    np.savez(OUT/f'{i}.npz',meta=json.dumps(meta),**out)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    for key,spec in json.loads(SPEC.read_bytes()).items():
        if len(sys.argv)==1 or key in sys.argv[1:]:
            build(int(key),spec)
