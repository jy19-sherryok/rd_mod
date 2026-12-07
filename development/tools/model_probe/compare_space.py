"""Measure imported FBX world bounds and rig axes without changing sources."""
import bpy
import json
from mathutils import Vector
from pathlib import Path
import sys

output, *sources = sys.argv[sys.argv.index('--') + 1:]
result = []
for source in sources:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=source)
    points = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' for v in o.data.vertices]
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    rigs = []
    for o in bpy.data.objects:
        if o.type == 'ARMATURE':
            bones = []
            for b in o.data.bones:
                if b.name.lower() in ('chassis', 'tourelle_01', 'axe_canon_01', 'canon_01'):
                    matrix = o.matrix_world @ b.matrix_local
                    bones.append(dict(name=b.name, world=[list(r) for r in matrix]))
            rigs.append(dict(name=o.name, world=[list(r) for r in o.matrix_world], bones=bones))
    result.append(dict(source=source, low=low, high=high,
                       dimensions=[b-a for a, b in zip(low, high)], rigs=rigs))
Path(output).write_text(json.dumps(result, indent=2), encoding='utf8')
print(json.dumps([dict(source=r['source'], dimensions=r['dimensions']) for r in result]))
