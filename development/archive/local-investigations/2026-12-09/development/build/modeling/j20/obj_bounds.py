import bpy, json
from mathutils import Vector
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path(r'development/build/modeling/j20/source/extracted/source/J20 完整版.blend')))
dg=bpy.context.evaluated_depsgraph_get()
rows=[]
for o in bpy.data.objects:
    if o.type!='MESH': continue
    ev=o.evaluated_get(dg); me=ev.to_mesh()
    cs=[o.matrix_world @ Vector(c) for c in me.vertices[:0]] if False else [o.matrix_world @ v.co for v in me.vertices]
    if not cs: ev.to_mesh_clear(); continue
    lo=Vector([min(c[i] for c in cs) for i in range(3)]); hi=Vector([max(c[i] for c in cs) for i in range(3)])
    rows.append((o.name, [round(v,1) for v in lo], [round(v,1) for v in hi], sum(len(f.vertices)-2 for f in me.polygons)))
    ev.to_mesh_clear()
rows.sort(key=lambda r: -(r[1][0]))
for r in rows[:40]: print(r)
