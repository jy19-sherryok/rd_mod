import bpy, json
from pathlib import Path
p=Path(r'development/build/modeling/j20/source/extracted/source/J20 完整版.blend')
bpy.ops.wm.open_mainfile(filepath=str(p))
dg=bpy.context.evaluated_depsgraph_get()
total=0
for o in bpy.data.objects:
    if o.type!='MESH': continue
    ev=o.evaluated_get(dg); me=ev.to_mesh()
    t=sum(len(f.vertices)-2 for f in me.polygons)
    total+=t
    mods=[(m.type, getattr(m,'levels',None), getattr(m,'render_levels',None)) for m in o.modifiers]
    if mods or t>1000: print(o.name, 'eval_tris', t, 'mods', mods)
    ev.to_mesh_clear()
print('EVAL_TOTAL', total)
print('SCENE unit', bpy.context.scene.unit_settings.system, bpy.context.scene.unit_settings.scale_length)
