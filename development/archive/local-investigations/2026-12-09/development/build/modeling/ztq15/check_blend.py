import bpy
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path(r'development/build/modeling/ztq15/build/ztq15.blend')))
for o in bpy.data.objects:
    if 'Chenille' in o.name or 'Roue_D1' in o.name:
        print(o.name, o.type, 'parent', o.parent.name if o.parent else None, 'children', [c.name for c in o.children])
