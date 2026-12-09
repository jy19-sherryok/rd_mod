import bpy
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=str(Path('development/build/modeling/j20/source/extracted/source/J20 完整版.blend').resolve()))
for o in bpy.data.objects:
 if o.type=='MESH':
  pts=[o.matrix_world@Vector(v) for v in o.bound_box]
  print(o.name, 'low',tuple(round(min(v[i] for v in pts),2) for i in range(3)),'high',tuple(round(max(v[i] for v in pts),2) for i in range(3)))
