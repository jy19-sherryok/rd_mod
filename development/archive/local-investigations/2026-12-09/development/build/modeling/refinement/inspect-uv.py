import bpy
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(Path('development/build/modeling/toolkit-workspace/imports/ztq15/ztq15.fbx').resolve()))
for o in bpy.data.objects:
 if o.type=='MESH' and o.name in ['Chassis_geometry','Tourelle_01_geometry','Roue_D3']:
  used=sorted({f.material_index for f in o.data.polygons}); print(o.name,'used',[(i,o.data.materials[i].name) for i in used], 'slots',len(o.data.materials)); print('uvrange',[min(x.uv[j] for x in o.data.uv_layers.active.data) for j in (0,1)],[max(x.uv[j] for x in o.data.uv_layers.active.data) for j in (0,1)])
