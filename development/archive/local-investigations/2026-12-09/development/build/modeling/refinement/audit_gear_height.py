import bpy,json
from pathlib import Path
from mathutils import Vector
root=Path(r'D:/codex/rd_mod')
files=[root/'development/build/modeling/toolkit-workspace/imports/j20/original_j7c.fbx',root/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/assets/meshes/xju9_j20_chi.fbx']
res=[]
for path in files:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(path))
 rows=[]
 for ob in bpy.data.objects:
  if ob.type=='MESH':
   pts=[ob.matrix_world@v.co for v in ob.data.vertices]
   rows.append(dict(name=ob.name,parent=ob.parent.name if ob.parent else None,low=[min(p[i] for p in pts) for i in range(3)],high=[max(p[i] for p in pts) for i in range(3)],groups=[v.name for v in ob.vertex_groups],materials=[m.name for m in ob.data.materials if m]))
 print(str(path),json.dumps(rows))
 res.append(dict(source=str(path),meshes=rows))
(root/'development/build/modeling/refinement/j20-gear-height-audit.json').write_text(json.dumps(res,indent=2))
