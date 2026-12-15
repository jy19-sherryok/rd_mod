"""Blender 4.5 background conversion of the local CN135 OBJ into two rigid FBXs."""
import hashlib
import struct
from pathlib import Path
import sys
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_wings as wings
import prepare_showroom as scene

SOURCE = Path(__file__).resolve().parents[3]/'model resources/CHI/WZ-8/CN135_WZ-8.obj'
scene.OUT = scene.OUT.parent/'wz8'
(scene.OUT/'bridge').mkdir(parents=True, exist_ok=True)
DIFFUSE = SOURCE.with_name('CN135_WZ-8wz-8_tex.png')
GEAR_TOP = .285
scene.floor = GEAR_TOP - 3.508432/3


def mapped(points):
    # A collapsed triangle in UV space has no usable tangent frame. Keep the
    # original texel neighbourhood, even after half-float UV quantisation.
    a,b,c = [Vector(p) for p in points]
    def valid(v):
        p,q,r=[Vector(struct.unpack('<ee',struct.pack('<ee',u,v(y)))) for u,y in points]
        return abs((q-p).cross(r-p))>1e-9
    if (min(p.x for p in (a,b,c))>=0 and abs((b-a).cross(c-a))>1e-6
            and valid(lambda y:y) and valid(lambda y:1-y)):
        return points
    x,y = (a+b+c)/3
    x = min(.995,max(.005,x%1))
    return ((x-.003,y-.003),(x+.003,y-.003),(x,y+.003))


def airframe():
    data = SOURCE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == 'a9ceec7119dad85f3026881a5bc918e02ec488d3f220e83c435c50c01a019837'
    # launch duplicates the entire body + hatch. afterburner is an effect.
    group = None
    uv = []
    tip = None
    triangles = []
    for line in data.decode().splitlines():
        if line.startswith('o '):
            group = line.split()[1]
        if group not in ('wz-8', 'hatch'):
            continue
        if line.startswith('v '):
            x,y,z = map(float,line.split()[1:])
            scene.v.append((z*102+.28, x*102, y*102+.48))
        elif line.startswith('vt '):
            uv.append(tuple(map(float,line.split()[1:3])))
        elif line.startswith('f '):
            corners = [t.split('/') for t in line.split()[1:]]
            ids = [int(t[0])-1 for t in corners]
            # Remove internal centre partitions where mirrored halves meet.
            if all(scene.v[i][1]==0 for i in ids):
                continue
            # Collapse the sub-pixel rings at the tip before SPK quantisation.
            for j,i in enumerate(ids):
                if scene.v[i][0]>10.43:
                    if tip is None:
                        tip=i
                    ids[j]=tip
            if len(set(ids))==3:
                coords=tuple(uv[int(t[1])-1] for t in corners)
                if group=='hatch':
                    # Every source hatch triangle samples a line. Project the
                    # closed cap onto a continuous dark panel in its own skin.
                    coords=tuple((.38+.035*(scene.v[i][0]+10.45),.49+.042*scene.v[i][1]) for i in ids)
                triangles.append((ids,coords))
    assert len(scene.v)==643
    scene.v[tip]=max(scene.v)
    # Seal the four openings at the rear and the forward rim of the tail cap.
    for loop in [range(220,244,2),range(284,300,2),range(487,511,2),range(547,563,2),
                 (562,563,564,565,570,566,567,568,569,613,612,611,614,610,609,608)]:
        for j in range(1,len(loop)-1):
            triangles.append(([loop[0],loop[j],loop[j+1]],((.39,.25),)*3))
    used=sorted({i for ids,_ in triangles for i in ids})
    remap={i:j for j,i in enumerate(used)}
    scene.v[:]=[scene.v[i] for i in used]
    for ids,coords in triangles:
        scene.face([remap[i] for i in ids],mapped(coords))


def short_gear():
    # Retain round wheels, axle widths and stance. Only the lower forks and
    # short retraction links fit between the tyres and the belly now.
    nose,main,track,r,m=wings.gearsets['WZ8']
    front=scene.floor+r
    rear=scene.floor+m
    for side in (-1,1):
        scene.tire(nose,side*.193,front,r,.273)
        scene.link((nose+.09,side*.06,-.10),(nose,side*.04,front),.054)
        scene.tire(main,side*track,rear,m,.449)
        foot=(main,side*(track-.30),rear)
        scene.tube(foot,(main,side*track,rear),.091,6)
        scene.link((main,foot[1],GEAR_TOP),foot,.085)
        scene.link((main+.63,side*.95,.23),(main,foot[1],rear+.18),.045)
    scene.link((nose-.38,0,-.10),(nose+.06,0,front+.18),.044)


if __name__=='__main__':
    scene.export('WZ8',airframe,(-10.44,0,-6.6,4.96),texture=DIFFUSE)
    nose,_,_,r,_ = wings.gearsets['WZ8']
    scene.export('LGWZ8',short_gear,axle=(nose,0,scene.floor+r))
    scene.preview('WZ8','LGWZ8',wings.cam['WZ8'])
