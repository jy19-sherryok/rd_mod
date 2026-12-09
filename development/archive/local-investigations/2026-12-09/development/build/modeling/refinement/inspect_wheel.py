import bpy,json
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(Path('development/build/modeling/ztq15/source/inner/ZTQ-15.obj').resolve()),forward_axis='NEGATIVE_Z',up_axis='Y')
o=bpy.data.objects['vehicle#ztq-15--ztq-15_4'];inds=set()
for p in o.data.polygons:
 m=o.data.materials[p.material_index]
 if any(n.type=='TEX_IMAGE' and n.image and '23e59469' in n.image.filepath for n in m.node_tree.nodes): inds.update(p.vertices)
pts=[o.matrix_world@o.data.vertices[i].co for i in inds]
print('WHEELMAT',len(pts),'bounds',[(min(p[i] for p in pts),max(p[i] for p in pts)) for i in range(3)])
