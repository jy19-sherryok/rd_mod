import bpy,sys,json
from pathlib import Path
root=Path('D:/codex/rd_mod');out={}
for name in ('xju9_j20_chi','xju9_ztq15_chi'):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(root/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/assets/meshes'/f'{name}.fbx'))
 rigs=[o for o in bpy.data.objects if o.type=='ARMATURE'];assert rigs
 weights={}
 for o in bpy.data.objects:
  if o.type=='MESH':
   for v in o.data.vertices:
    for g in v.groups:
     if g.weight>.99:
      k=o.vertex_groups[g.group].name;weights[k]=weights.get(k,0)+1
 bones={b.name:{'parent':b.parent.name if b.parent else None,'head':list(b.head_local),'matrix':[list(r) for r in b.matrix_local]} for b in rigs[0].data.bones}
 out[name]={'bones':bones,'weights':weights}
 print(name,weights)
 if 'ztq' in name:assert all(weights.get(f'Roue_{s}{i}',0)>0 for s in 'DG' for i in range(1,9))
 else:assert all(weights.get(n,0)>0 for n in ('Roulis_G','Roulis_D','Tangage_G','Tangage_D','Lacet'))
(root/'development/build/modeling/refinement/final-rig-audit.json').write_text(json.dumps(out,indent=2))
