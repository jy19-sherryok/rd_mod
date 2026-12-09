import bpy, json
from mathutils import Vector
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(Path(r'development/build/modeling/ztq15/source/inner/ZTQ-15.obj')), forward_axis='NEGATIVE_Z', up_axis='Y')
rows=[]
for o in bpy.data.objects:
    if o.type!='MESH': continue
    cs=[o.matrix_world @ v.co for v in o.data.vertices]
    lo=Vector([min(c[i] for c in cs) for i in range(3)]); hi=Vector([max(c[i] for c in cs) for i in range(3)])
    rows.append((o.name, sum(len(p.vertices)-2 for p in o.data.polygons), [round(v,2) for v in lo], [round(v,2) for v in hi]))
rows.sort(key=lambda r:r[2][2])
for r in rows: print(f"{r[1]:7d} {r[0][:48]:48s} lo={r[2]} hi={r[3]}")
