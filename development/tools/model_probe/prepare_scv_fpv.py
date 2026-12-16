"""Convert the supplied single-mesh CN093 GLB using the SCV parade livery."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepare_showroom as art

art.OUT=art.OUT.parent/'wz8'
key='ZFPV100'
atlas=art.OUT/(key+'_paint.png')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(next((Path(__file__).resolve().parents[3]/'model resources/CHI').glob('CN093*glb'))))
obj,=[o for o in bpy.context.scene.objects if o.type=='MESH']
atlas.write_bytes((art.OUT.parents[2]/'type100/Z100FS.png').read_bytes())
center=obj.matrix_world @ (sum(map(Vector,obj.bound_box),Vector())/8)
points=[(obj.matrix_world @ p.co-center)*.265 for p in obj.data.vertices]
polys=[]
for f in obj.data.polygons:
    normal=obj.matrix_world.to_3x3() @ f.normal
    axis=max(range(3),key=lambda i:abs(normal[i]))
    uv=[]
    for i in f.vertices:
        x,y,z=points[i]
        u,v=((y,z),(x,z),(x,y))[axis]
        uv.append((.5+u*.21,.75+v*.21))
    polys.append((tuple(f.vertices),tuple(uv)))


def model():
    art.v.extend(points)
    for indices,uv in polys:
        art.face(indices,uv)


art.export(key,model,(-.96,0,-.63,.73),stations=(),texture=atlas)
