import bpy,json,sys
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(Path('development/build/modeling/ztq15/source/inner/ZTQ-15.obj').resolve()),forward_axis='NEGATIVE_Z',up_axis='Y')
for o in bpy.data.objects:
 if o.type!='MESH':continue
 pts=[o.matrix_world@v.co for v in o.data.vertices];n=sum(1 for p in pts if abs(p.y-1.81)<.35 and p.z<1 and abs(p.x)>1.1)
 print('PART',o.name,len(pts),'WHEEL',n,'mats',[(m.name,[Path(n.image.filepath).name for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]) for m in o.data.materials if m])
