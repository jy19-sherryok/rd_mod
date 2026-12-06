"""Blender background FBX hierarchy/dimensions inspection; args after --."""
import json
from pathlib import Path
import sys
import bpy

source, destination = sys.argv[sys.argv.index('--')+1:]
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=source)
report = []
for obj in bpy.data.objects:
    row = dict(name=obj.name,type=obj.type,parent=obj.parent.name if obj.parent else None,
               dimensions=list(obj.dimensions),location=list(obj.matrix_world.translation),
               matrix_world=[list(r) for r in obj.matrix_world])
    if obj.type=='ARMATURE':
        row['bones']=[dict(name=b.name,parent=b.parent.name if b.parent else None,head=list(b.head_local),tail=list(b.tail_local),matrix_local=[list(r) for r in b.matrix_local]) for b in obj.data.bones]
    report.append(row)
Path(destination).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('FBX_INSPECTED',len(report),'objects')
