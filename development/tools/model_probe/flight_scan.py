from pathlib import Path
import bpy, numpy as np
import sys

sys.path.insert(0, str(Path(__file__).parent))
from flight_sources import out as p

for n, f in [
    ("F10", "J10 1 piece.blend"),
    ("F20", "j20.fbx"),
    ("FH6", "h6k.glb"),
    ("FKJ", "KJ-2000 AWACS.glb"),
]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if f.endswith("blend"):
        bpy.ops.wm.open_mainfile(filepath=str(p / f), load_ui=False, use_scripts=False)
    elif f.endswith("fbx"):
        bpy.ops.import_scene.fbx(filepath=str(p / f))
    else:
        bpy.ops.import_scene.gltf(filepath=str(p / f))
    dg = bpy.context.evaluated_depsgraph_get()
    with open(p / (n + ".txt"), "w") as log:
        mat = {}
        for m in bpy.data.materials:
            pics = []
            for node in m.node_tree.nodes if m.node_tree else []:
                if node.type == "TEX_IMAGE" and node.image:
                    pic = node.image
                    pics.append(str(pic.name))
                    if pic.size[0] > 0:
                        pic.save_render(
                            filepath=str(
                                p
                                / (
                                    n
                                    + "_"
                                    + str(len(mat))
                                    + "_"
                                    + str(len(pics))
                                    + ".png"
                                )
                            )
                        )
            mat[m.name] = len(mat)
            print(len(mat) - 1, m.name, pics, file=log)
        vs = []
        ts = []
        ms = []
        groups = []
        for i, obj in enumerate(bpy.context.scene.objects):
            if obj.type != "MESH":
                continue
            o = obj.evaluated_get(dg)
            m = o.to_mesh()
            m.calc_loop_triangles()
            if not len(m.loop_triangles):
                continue
            xyz = np.array([o.matrix_world @ x.co for x in m.vertices])
            v = xyz[np.array([a.vertices[:] for a in m.loop_triangles])]
            if m.uv_layers.active:
                u = np.array([a.uv[:] for a in m.uv_layers.active.data])
                t = u[np.array([a.loops[:] for a in m.loop_triangles])]
            else:
                t = np.zeros((len(v), 3, 2))
            slots = [mat.get(a.name, -1) if a else -1 for a in m.materials] or [-1]
            ma = np.array([slots[a.material_index] for a in m.loop_triangles])
            print(
                i,
                obj.name,
                len(v),
                v.min((0, 1)).round(2),
                v.max((0, 1)).round(2),
                np.unique(ma),
                obj.hide_render,
                file=log,
            )
            vs.append(v)
            ts.append(t)
            ms.append(ma)
            groups.append(np.full(len(v), i))
            o.to_mesh_clear()
        np.savez(
            p / (n + "-raw.npz"),
            v=np.vstack(vs),
            t=np.vstack(ts),
            m=np.hstack(ms),
            g=np.hstack(groups),
        )
