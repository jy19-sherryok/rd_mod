import bpy,bmesh,json
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(Path('development/build/modeling/ztq15/source/inner/ZTQ-15.obj').resolve()),forward_axis='NEGATIVE_Z',up_axis='Y')
o=next(o for o in bpy.data.objects if 'ztq-15--ztq-15_4' in o.name)
slots={i for i,m in enumerate(o.data.materials) if any(n.type=='TEX_IMAGE' and n.image and '23e59469' in n.image.filepath for n in m.node_tree.nodes)}
bm=bmesh.new();bm.from_mesh(o.data);bm.faces.ensure_lookup_table();bm.verts.ensure_lookup_table();eligible={f for f in bm.faces if f.material_index in slots};unseen=set(eligible);rows=[]
while unseen:
 stack=[unseen.pop()];faces=set(stack)
 while stack:
  f=stack.pop()
  for v in f.verts:
   for q in v.link_faces:
    if q in unseen:unseen.remove(q);faces.add(q);stack.append(q)
 vs={v for f in faces for v in f.verts};pts=[o.matrix_world@v.co for v in vs];lo=[min(v[i] for v in pts) for i in range(3)];hi=[max(v[i] for v in pts) for i in range(3)]
 rows.append({'faces':len(faces),'verts':len(vs),'min':lo,'max':hi,'center':[(a+b)/2 for a,b in zip(lo,hi)],'face_ids':[f.index for f in faces]})
rows.sort(key=lambda r:-r['faces']);Path('development/build/modeling/refinement/wheel-components.json').write_text(json.dumps(rows,indent=2))
for i,r in enumerate(rows):
 if r['center'][0]>0 and r['faces']>=4:print(i,r['faces'],[round(v,3)for v in r['min']],[round(v,3)for v in r['max']])
print('COUNT',len(rows))
