import bpy, bmesh
from mathutils import Vector
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(Path(r'development/build/modeling/ztq15/source/inner/ZTQ-15.obj')), forward_axis='NEGATIVE_Z', up_axis='Y')
for name in ('vehicle#suspension_left_5','vehicle#suspension_right_6','vehicle#ztq-15_cannon_zpl-151_9'):
    o=bpy.data.objects.get(name)
    if not o: print('missing',name); continue
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    seen=set(); parts=[]
    for v in bm.verts:
        if v.index in seen: continue
        stack=[v]; seen.add(v.index); cnt=0
        lo=Vector((1e9,)*3); hi=Vector((-1e9,)*3)
        while stack:
            c=stack.pop(); cnt+=1
            co=o.matrix_world @ c.co
            for i in range(3):
                lo[i]=min(lo[i],co[i]); hi[i]=max(hi[i],co[i])
            for e in c.link_edges:
                w=e.other_vert(c)
                if w.index not in seen: seen.add(w.index); stack.append(w)
        parts.append((cnt,[round(hi[i]-lo[i],2) for i in range(3)],[round(lo[i],2) for i in range(3)],[round((lo[i]+hi[i])/2,2) for i in range(3)]))
    parts.sort(key=lambda p:-p[0])
    print('==',name,'parts',len(parts))
    for p in parts[:20]: print('  ',p)
    bm.free()
