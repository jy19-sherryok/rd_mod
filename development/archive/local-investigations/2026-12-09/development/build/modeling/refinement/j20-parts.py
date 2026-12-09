import bpy,json
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path('development/build/modeling/j20/source/extracted/source/J20 完整版.blend').resolve()))
for o in bpy.data.objects:
 if o.type=='MESH':print('PART',o.name,tuple(round(v,3) for v in o.location),tuple(round(v,3) for v in o.dimensions),len(o.data.vertices))
