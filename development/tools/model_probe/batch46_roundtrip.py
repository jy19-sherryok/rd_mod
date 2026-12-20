"""Compare Toolkit's saved FBX against the assembly before checking the three SPK views."""

import bpy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
import numpy as np
from batch46_source import ART, OUT
from batch46_import import KEYS, mod
from strip_pilots import strip_pilots


def check(key):
    folder = OUT / key
    desc = json.loads((folder / "rig.json").read_bytes())
    kind = desc["kind"]
    scale = {"air": 2.173985, "land": 2.19561, "heli": 2.19561, "sea": 337.2578125 * 1.3 / 210.0}[kind]
    fbx = mod / f"assets/meshes/xju9_{key.lower()}_chi.fbx"
    wsd = (mod / f"source/units/XJU9_{key}_CHI.unit.wsd").read_text(encoding="utf8")
    assert f'@mesh "{fbx.name}"' in wsd and not strip_pilots(wsd)[1]
    assert (ART / (key + "_paint.png")).read_bytes() in fbx.read_bytes()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    assert len(rigs) == 1 or (not rigs and key.startswith("LG"))
    rig = rigs[0] if rigs else None
    names = {b.name.lower() for b in rig.data.bones} if rig else {"chassis"}
    assert not any("pilot" in n for n in names)
    if key in {"ORCA","ORCAVT","AGI815A","LPD071","GATE071"}:
        # Custom leaf sockets can exist in the exported FBX but be discarded
        # when the importer publishes its own armature.
        required={n.lower() for n in desc["nodes"] if n!="Cockpit"}
        assert required <= names,(key,sorted(required-names))
    chunks = []
    bones = []
    uvs = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        assert mesh.uv_layers.active and obj.find_armature() == rig
        coords = np.array([obj.matrix_world @ v.co for v in mesh.vertices], "f") * 100 / scale
        if rig:
            assert all(len(v.groups) == 1 and v.groups[0].weight > 0.999 for v in mesh.vertices)
        mesh.calc_loop_triangles()
        idx = np.empty(3 * len(mesh.loop_triangles), dtype="i")
        mesh.loop_triangles.foreach_get("vertices", idx)
        p = coords[idx.reshape(-1, 3)]
        chunks.append(p)
        uv = np.empty(len(mesh.loops) * 2, "f")
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        uvs.append(uv.reshape(-1, 3, 2))
        bones.extend([obj.name] * len(p))
    tri = np.concatenate(chunks)
    exp = np.load(folder / "export.npz")["v"]
    size = np.ptp(tri, (0, 1))
    assert np.isfinite(tri).all()
    print("READBACK", key, len(tri), len(exp), size, np.ptp(exp, (0, 1)), flush=True)
    np.savez(
        folder / "saved.npz",
        v=tri,
        t=np.concatenate(uvs),
        g=np.asarray(bones),
        names=np.asarray(sorted(names)),
    )
    assert np.allclose(size, np.ptp(exp, (0, 1)), atol=0.005)
    assert abs(len(tri) - len(exp)) <= max(10, len(exp) * 0.001)


if __name__ == "__main__":
    import traceback

    for k in sys.argv[sys.argv.index("--") + 1 :] or KEYS + ["ZFPV100"]:
        try:
            check(k)
        except Exception:
            print("FAILED", k, flush=True)
            traceback.print_exc()
