"""Blender 4.5, background with --disable-autoexec. Export source corner UVs and instances."""

import sys, json, traceback
from pathlib import Path
import numpy as np
import bpy

sys.path.insert(0, str(Path(__file__).parent))
from batch46_source import OUT, source, FILES


def imported(k):
    root = OUT / k
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f = source(k)
    if f.suffix == ".zip":
        (f,) = [i for i in root.iterdir() if i.suffix in {".blend", ".glb", ".stl", ".max", ".obj", ".fbx"}]
    if f.suffix == ".obj":
        bpy.ops.wm.obj_import(filepath=str(f), use_split_objects=True)
    if f.suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(f), use_anim=False)
    if f.suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(f), merge_vertices=False)
    if f.suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(f), load_ui=False, use_scripts=False)
    if f.suffix == ".stl":
        bpy.ops.wm.stl_import(filepath=str(f))
    if f.suffix == ".max":
        sys.path.insert(0, str(OUT / "readers/io_scene_max"))
        import io_scene_max

        io_scene_max.register()
        bpy.ops.import_scene.max(
            filepath=str(f), directory=str(f.parent), files=[{"name": f.name}], use_image_search=False
        )
    if f.suffix == ".skp":
        sys.path.insert(0, str(OUT / "readers/Sketchup_Importer"))
        import addon_utils

        addon_utils.enable("sketchup_importer", default_set=True, persistent=False)
        bpy.ops.import_scene.skp(filepath=str(f), scenes_as_camera=False, import_camera=False)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ids = {}
    rows = []
    vs = []
    ts = []
    ms = []
    gs = []
    names = []

    def material(m):
        if m in ids:
            return ids[m]
        ix = ids[m] = len(ids)
        node = (
            next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if m and m.node_tree
            else None
        )
        c = node.inputs["Base Color"] if node else None
        col = tuple(c.default_value) if node else (tuple(m.diffuse_color) if m else (0.4, 0.4, 0.4, 1))
        img = c.links[0].from_node if node and c.links else None
        pic = img.image if img and img.type == "TEX_IMAGE" else None
        file = ""
        if pic and pic.size[0]:
            file = "map_%s" % ix
            if pic.packed_file:
                file += ".bin"
                (root / file).write_bytes(pic.packed_file.data)
            elif Path(bpy.path.abspath(pic.filepath)).is_file():
                file = bpy.path.abspath(pic.filepath)
            else:
                file += ".png"
                pic.save_render(filepath=str(root / file))
        rows.append([m.name if m else "", col, file])
        return ix

    def unpack(items, attr, width, dtype="i"):
        a = np.empty(len(items) * width, dtype)
        items.foreach_get(attr, a)
        return a.reshape(-1, width)

    for ins in dg.object_instances:
        ob = ins.object
        if ob.type != "MESH":
            continue
        mesh = ob.data
        tris = mesh.loop_triangles
        if not len(tris):
            continue
        mat = np.array(ins.matrix_world, "f")
        pts = unpack(mesh.vertices, "co", 3, "f") @ mat[:3, :3].T + mat[:3, 3]
        v = pts[unpack(tris, "vertices", 3)]
        active = mesh.uv_layers.active
        uv = (
            unpack(active.data, "uv", 2, "f")[unpack(tris, "loops", 3)]
            if active
            else np.zeros((len(v), 3, 2), "f")
        )
        slots = [material(a.material) for a in ob.material_slots] or [material(None)]
        mid = np.array(slots)[unpack(tris, "material_index", 1).ravel().clip(0, len(slots) - 1)]
        if np.linalg.det(mat[:3, :3]) < 0:
            v = v[:, ::-1]
            uv = uv[:, ::-1]
        vs.append(v)
        ts.append(uv)
        ms.append(mid)
        gs.append(np.full(len(v), len(names), "i"))
        names.append(ob.name)
    (root / "mats.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
    v = np.vstack(vs)
    np.savez(root / "raw.npz", v=v, t=np.vstack(ts), m=np.hstack(ms), g=np.hstack(gs), names=names)
    print("SCANNED", k, len(v), len(names), len(rows), np.ptp(v, axis=(0, 1)), flush=True)


for k in [] if __name__ != "__main__" else sys.argv[sys.argv.index("--") + 1 :] or [
    k for k in FILES if not FILES[k].endswith("3mf") and k != "D052C"
]:
    print("BEGIN", k, flush=True)
    try:
        imported(k)
    except Exception:
        traceback.print_exc()
