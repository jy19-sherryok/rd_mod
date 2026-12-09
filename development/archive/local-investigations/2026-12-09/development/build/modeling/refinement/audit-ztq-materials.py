import bpy,json,sys
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
p=Path('development/build/modeling/toolkit-workspace/mods/ztz99a_chi/assets/meshes/xju9_ztq15_chi.fbx').resolve()
p=Path(sys.argv[sys.argv.index('--')+1]).resolve() if '--' in sys.argv else p
bpy.ops.import_scene.fbx(filepath=str(p))
import numpy as np
out=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 counts={i:sum(1 for f in o.data.polygons if f.material_index==i) for i in range(len(o.data.materials))}
 for i,m in enumerate(o.data.materials):
  if not counts[i] or not m or not m.use_nodes:continue
  for n in m.node_tree.nodes:
   if n.type=='TEX_IMAGE' and n.image:
    im=n.image
    arr=np.array(im.pixels[:],dtype=float).reshape(-1,4)
    if len(arr)==0:raise RuntimeError('Texture missing '+im.name)
    out.append({'object':o.name,'material':m.name,'faces':counts[i],'image':im.name,'size':list(im.size),'mean_rgb':arr[:,:3].mean(axis=0).tolist(),'nonzero_alpha':int((arr[:,3]>0).sum())})
Path('development/build/modeling/refinement/ztq-material-audit.json').write_text(json.dumps(out,indent=2))
for r in out:
 if r['faces']>30:print(r['object'],r['faces'],r['image'],r['size'],[round(x,3) for x in r['mean_rgb']],r['nonzero_alpha'])

