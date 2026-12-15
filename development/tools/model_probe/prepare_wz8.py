"""Blender 4.5 background conversion of the local CN135 OBJ into two rigid FBXs."""
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_wings as wings
import prepare_showroom as scene

SOURCE = Path(__file__).resolve().parents[3]/'model resources/CHI/WZ-8/CN135_WZ-8.obj'
scene.OUT = scene.OUT.parent/'wz8'
(scene.OUT/'bridge').mkdir(parents=True, exist_ok=True)
DIFFUSE = SOURCE.with_name('CN135_WZ-8wz-8_tex.png')


def airframe():
    data = SOURCE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == 'a9ceec7119dad85f3026881a5bc918e02ec488d3f220e83c435c50c01a019837'
    # launch duplicates the entire body + hatch. afterburner is an effect.
    group = None
    uv = []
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
            scene.face([int(t[0])-1 for t in corners], tuple(uv[int(t[1])-1] for t in corners))
    assert len(scene.v)==643


if __name__=='__main__':
    wings.key = 'WZ8'
    scene.export('WZ8',airframe,(-10.44,0,-6.6,4.96),texture=DIFFUSE)
    nose,_,_,r,_ = wings.gearsets['WZ8']
    scene.export('LGWZ8',wings.legs,axle=(nose,0,scene.floor+r))
    scene.preview('WZ8','LGWZ8',wings.cam['WZ8'])
