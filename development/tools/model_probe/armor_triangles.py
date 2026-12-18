from pathlib import Path
import bpy
import sys
import numpy as np

root = Path(__file__).resolve().parents[2] / "build/modeling"
art = root / "toolkit-workspace/imports/wz8"
for k in sys.argv[sys.argv.index("--") + 1 :]:
    bpy.ops.wm.open_mainfile(
        filepath=str((root / "armor" if k == "ZTQ" else art) / (k + ".blend")), load_ui=False
    )
    v = []
    u = []
    o = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            if obj.name.startswith(("Axe", "Tourelle", "AA_1_", "Fx_Tourelle")):
                print(k, obj.name, np.round(obj.matrix_world.translation, 3))
            continue
        m = obj.data
        m.calc_loop_triangles()
        a = np.array([obj.matrix_world @ p.co for p in m.vertices])
        b = np.array([p.uv[:] for p in m.uv_layers.active.data])
        c = np.array([f.vertices[:] for f in m.loop_triangles])
        t = np.array([f.loops[:] for f in m.loop_triangles])
        if len(c) == 0:
            continue
        v.append(a[c])
        u.append(b[t])
        o.extend([obj.name] * len(c))
        if not obj.name.startswith("Roue"):
            print(k, obj.name, len(c), a.min(0).round(2), a.max(0).round(2))
    np.savez(root / "armor" / (k + "-tri.npz"), v=np.vstack(v), uv=np.vstack(u), o=o)
