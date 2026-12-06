"""Run in Blender --background to inspect the official WARNO tank example."""
import json
from pathlib import Path
import bpy

out = Path(__file__).resolve().parents[2] / 'build/modeling/ztz85iia-probe'
out.mkdir(parents=True, exist_ok=True)
objects = []
for obj in bpy.data.objects:
    item = dict(name=obj.name, type=obj.type, parent=obj.parent.name if obj.parent else None,
                parent_type=obj.parent_type, parent_bone=obj.parent_bone,
                location=list(obj.location), dimensions=list(obj.dimensions),
                matrix_world=[list(r) for r in obj.matrix_world])
    if obj.type == 'MESH':
        item.update(vertices=len(obj.data.vertices), polygons=len(obj.data.polygons),
                    materials=[x.name if x else None for x in obj.data.materials],
                    vertex_groups=[x.name for x in obj.vertex_groups],
                    uv_layers=[x.name for x in obj.data.uv_layers],
                    armature_modifiers=[m.object.name for m in obj.modifiers if m.type=='ARMATURE' and m.object])
    if obj.type == 'ARMATURE':
        item['bones'] = [dict(name=b.name,parent=b.parent.name if b.parent else None,
                              head=list(b.head_local),tail=list(b.tail_local)) for b in obj.data.bones]
    objects.append(item)
report = dict(source=bpy.data.filepath, blender=bpy.app.version_string,
              unit_scale=bpy.context.scene.unit_settings.scale_length, objects=objects,
              actions=[a.name for a in bpy.data.actions],
              images=[dict(name=i.name,path=i.filepath) for i in bpy.data.images])
(out/'warno-m1-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('TANK_INSPECTED',len(objects),'objects',sum(len(o.get('bones',[])) for o in objects),'bones',
      sum(o.get('polygons',0) for o in objects),'polygons')
