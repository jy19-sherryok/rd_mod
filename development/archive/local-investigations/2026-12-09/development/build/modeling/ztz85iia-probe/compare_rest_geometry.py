import json
from pathlib import Path
import sys

import bpy


def read_model(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    return {
        obj.name: [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
        if obj.type == 'MESH' else [obj.matrix_world.translation.copy()]
        for obj in bpy.data.objects if obj.type in {'MESH', 'EMPTY'}
    }


output, baseline, candidate = sys.argv[sys.argv.index('--') + 1:]
original = read_model(baseline)
fixed = read_model(candidate)
assert original.keys() == fixed.keys()
deltas = {}
for name, points in original.items():
    assert len(points) == len(fixed[name]), name
    deltas[name] = max((a - b).length for a, b in zip(points, fixed[name]))
assert max(deltas.values()) < 1e-6
Path(output).write_text(json.dumps(deltas, indent=2), encoding='utf8')
print('Rest geometry and pivot positions:', len(deltas), 'objects, maximum delta:', max(deltas.values()))
