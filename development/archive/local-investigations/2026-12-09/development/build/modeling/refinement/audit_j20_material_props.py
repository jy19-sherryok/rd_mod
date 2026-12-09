import bpy,json
from pathlib import Path
w=Path(r'D:/codex/rd_mod/development/build/modeling/toolkit-workspace')
for rel in ['mods/ztz99a_chi/assets/meshes/xju9_j20_chi.fbx','imports/j20/j20-refined-rig.fbx']:
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(w/rel))
 print('FILE',rel)
 for m in bpy.data.materials:print('MAT',m.name,{k:str(v)[:1300] for k,v in m.items()})
 for o in bpy.data.objects:
  if o.type=='MESH' and o.keys():print('OBJECT',o.name,{k:str(v)[:800] for k,v in o.items()})
