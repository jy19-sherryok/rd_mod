import bpy
from pathlib import Path
for name in ['imports/j20/original_j7c.fbx','mods/ztz99a_chi/assets/meshes/xju9_j20_chi.fbx']:
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(Path(r'D:/codex/rd_mod/development/build/modeling/toolkit-workspace')/name))
 pts=[o.matrix_world@v.co for o in bpy.data.objects if o.type=='MESH' and not any(g.name=='train' for g in o.vertex_groups) for v in o.data.vertices]
 print(name)
 for x in (-.02,0,.08):
  z=sorted(p.z for p in pts if abs(p.x-x)<.015 and abs(p.y)<.012)
  print('section',x,'n',len(z),'min',min(z),'p10',z[len(z)//10],'median',z[len(z)//2],'max',max(z))
