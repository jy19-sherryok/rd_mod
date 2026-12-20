"""Capture the six CN001/CN002 Blender outputs for batch46_review, roundtrip and packed.

Run as a Blender background script with RD_CHI_BATCH=chi47 after prepare_z20.
Z8G and Z20F produce equivalent records via batch46_export.
"""

import sys
from pathlib import Path
import json
import numpy as np
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from batch46_source import OUT, ART
from rotary_scale import GROUND


def record(k):
    bpy.ops.wm.open_mainfile(filepath=str(ART / (k + ".blend")), load_ui=False, use_scripts=False)
    root = OUT / k
    root.mkdir(exist_ok=True)
    nodes, vs, ts, gs = {}, [], [], []
    f = 100 / GROUND  # shared roundtrip format, not a second geometry transform
    for obj in bpy.context.scene.objects:
        parent = obj.parent.name if obj.parent else None
        if obj.type == "EMPTY":
            nodes[obj.name] = (parent, (np.array(obj.matrix_world.translation) * f).tolist())
            continue
        assert obj.type == "MESH" and parent and obj.matrix_world.to_3x3().determinant() > 0
        mesh = obj.data
        mesh.calc_loop_triangles()
        assert mesh.uv_layers.active
        co = np.array([obj.matrix_world @ p.co for p in mesh.vertices], "f") * f
        uv = np.array([p.uv[:] for p in mesh.uv_layers.active.data], "f")
        vs.append(co[np.array([p.vertices[:] for p in mesh.loop_triangles])])
        ts.append(uv[np.array([p.loops[:] for p in mesh.loop_triangles])])
        gs.extend([parent] * len(vs[-1]))
    assert set(gs) <= nodes.keys()
    np.savez(root / "export.npz", v=np.vstack(vs), t=np.vstack(ts), parts=np.array(gs))
    (root / "rig.json").write_text(json.dumps(dict(key=k, nodes=nodes, kind="heli", faces=len(gs)), indent=2))
    print("SCANNED", k, len(gs))


for key in ("Z8LSUP", "Z8LTR", "Z20SUP", "Z20TR", "Z20AA", "Z20AT"):
    record(key)
