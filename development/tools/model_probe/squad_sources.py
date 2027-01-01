"""Extract local reference meshes without executing any embedded scripts."""

from pathlib import Path
import sys
import bpy, numpy as np
from zipfile import ZipFile
from io import BytesIO

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_sources import SOLDIER

d = SOLDIER
tmp = Path("development/build/modeling/people/local").resolve()
tmp.mkdir(exist_ok=True, parents=True)


def dump(k):
    verts = []
    faces = []
    uv = []
    idx = []
    count = 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        me = o.data
        me.calc_loop_triangles()
        if not me.loop_triangles:
            continue
        a = np.empty(len(me.vertices) * 3, "f")
        me.vertices.foreach_get("co", a)
        v = (
            a.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T
            + np.array(o.matrix_world)[:3, 3]
        )
        f = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", f)
        t = np.zeros((len(f), 2), "f")
        if me.uv_layers.active:
            u = np.empty(len(me.loops) * 2, "f")
            me.uv_layers.active.data.foreach_get("uv", u)
            l = f.copy()
            me.loop_triangles.foreach_get("loops", l)
            t = u.reshape(-1, 2)[l]
        if np.linalg.det(np.array(o.matrix_world)[:3, :3]) < 0:
            f = f.reshape(-1, 3)[:, ::-1].ravel()
            t = t.reshape(-1, 3, 2)[:, ::-1, :].reshape(-1, 2)
        verts.append(v)
        faces.append(f.reshape(-1, 3) + count)
        count += len(v)
        uv.append(t.reshape(-1, 3, 2))
        idx.extend([len(verts) - 1] * (len(f) // 3))
    v = np.vstack(verts)
    np.savez(tmp / (k + ".npz"), v=v, f=np.vstack(faces), uv=np.vstack(uv), part=idx)
    print(
        "MESH", k, len(verts), len(v), v.min(0).round(3), v.max(0).round(3), flush=True
    )


for k, pattern, ext in [
    ("CN008", None, None),
    ("69", None, None),
    ("89", "pf-89", "Launcher_Packed.fbx"),
    ("191", "qbz-191", ".obj"),
    ("192", "qbz-192", ".blend"),
    ("191U", "qbu191", ".fbx"),
    ("202", "qbu202", ".fbx"),
    ("171", "qcq-171", ".obj"),
    ("89J", "qjz-89", ".obj"),
    ("87", "qlz-87", ".blend"),
]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if pattern:
        z = ZipFile(next((d / "out source weapons").glob(pattern + "*.zip")))
        for file in z.namelist():
            if file.endswith(".png") and ("base" in file.lower() or k == "89J"):
                (tmp / (k + "_" + Path(file).name)).write_bytes(z.read(file))
        if any(t.endswith(".zip") for t in z.namelist()):
            z = ZipFile(
                BytesIO(z.read(next(t for t in z.namelist() if t.endswith(".zip"))))
            )
        p = tmp / (k + Path("x" + ext).suffix)
        p.write_bytes(z.read(next(t for t in z.namelist() if t.endswith(ext))))
        if p.suffix == ".obj":
            bpy.ops.wm.obj_import(filepath=str(p))
        if p.suffix == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(p))
        if p.suffix == ".blend":
            bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False, use_scripts=False)
    else:
        p = (
            next(d.parent.glob("CN008*"))
            if k == "CN008"
            else next((d / "Open3D").glob("02*/W08*"))
        )
        bpy.ops.import_scene.gltf(filepath=str(p.resolve()))
    dump(k)
