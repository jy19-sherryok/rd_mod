import bpy,json
from pathlib import Path
from mathutils import Vector
root=Path('D:/codex/rd_mod');bpy.ops.wm.open_mainfile(filepath=str(root/'development/build/modeling/toolkit-workspace/imports/ztq15/ztq15.blend'))
for o in bpy.data.objects:
 if o.name.startswith('Roue_') and o.type=='MESH':
  vs=[o.matrix_world@v.co for v in o.data.vertices];lo=Vector([min(v[i] for v in vs) for i in range(3)]);hi=Vector([max(v[i] for v in vs) for i in range(3)])
  print(o.name,'origin',list(o.matrix_world.translation),'mid',list((lo+hi)/2),'parent',o.parent.name,'local',list(o.location))
for im in bpy.data.images:
 if '502f' in im.name or '60f9' in im.name: print('IMAGE',im.name,im.filepath,im.has_data,list(im.size),bool(im.packed_file))
