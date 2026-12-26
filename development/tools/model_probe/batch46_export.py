"""Blender: rigid pivots, continuous simplification across buffer boundaries and isolated external maps."""

import bpy, sys, math
from mathutils import Vector
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
import numpy as np
from batch46_source import ART, OUT
import prepare_showroom as sc
from ztz99 import shape

sc.OUT = ART


def build(key):
    root = OUT / key
    d = json.loads((root / "rig.json").read_text())
    a = np.load(root / "prepared.npz")
    kind = d["kind"]
    from rotary_scale import units, floor_offset

    scale = units(key, kind) / 100
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    nodes = {}
    v = a["v"] * scale
    offset_z = floor_offset(key, kind, a["v"])
    v[:, :, 2] += offset_z
    t = a["t"]
    groups = a["parts"]
    if key in {"ZSL10", "Z10CMD", "Z09REC", "EWV", "PLL09"}:
        # Use the CN003 body's calibrated width. Include all static extensions,
        # axle centres and sockets but leave the traverse and gun meshes rigid.
        assert d["source"][0][0] == "W09"
        factor = 3.01 * scale / np.ptp(v[groups == "Chassis", :, 1])
        assert 0.91 < factor < 0.92
        fixed = (groups == "Chassis") | np.char.startswith(groups, "Roue")
        v[fixed, :, 1] *= factor
        for name, (parent, xyz) in d["nodes"].items():
            if name.startswith("Roue") or (name.startswith("Fx_") and parent == "Chassis"):
                xyz[1] *= float(factor)
        assert abs(np.ptp(v[:, :, 1]) / scale - 3.01) < .001
    if key in ("LPD071","ORCA","LST072"):
        # Toolkit discards unweighted custom sockets. Rigidly attach a patch
        # of the existing deck to its fixed locator, without adding surfaces.
        groups=groups.astype("<U32")
        for socket in ("HeliSpot","SternGate","BowGate"):
            if socket not in d["nodes"]:
                continue
            p=np.asarray(d["nodes"][socket][1])
            large=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)>.005
            idx=np.flatnonzero((groups=="Chassis") & large)
            score=np.max(np.linalg.norm(a["v"][idx]-p,axis=2),axis=1)
            groups[idx[np.argsort(score)[:12]]]=socket
    if key.startswith("LG"):
        sc.floor = float(v[:, :, 2].min())

    def anchor(name, parent, p):
        o = bpy.data.objects.new(name, None)
        scene.collection.objects.link(o)
        if parent:
            o.parent = nodes[parent]
            o.location = o.parent.matrix_world.inverted() @ Vector(p)
        else:
            o.location = p
        nodes[name] = o
        bpy.context.view_layer.update()
        return o

    for label, (parent, val) in d["nodes"].items():
        name = label.replace("Fx_Tourelle_0", "Fx_Tourelle")
        pt = Vector(val) * scale
        if parent:
            pt.z += offset_z
        if name.startswith("Prop") and kind == "air":
            parent = "Shaft" + name[4:]
            shaft = anchor(parent, "Chassis", pt)
            if key != "VTU" or name == "Prop5":
                shaft.rotation_euler[1] = math.pi / 2
            bpy.context.view_layer.update()
        o = anchor(name, parent, pt)
        if name == "Bloc_Moteur_2":
            o.rotation_euler[0] = -math.pi / 2 - (math.radians(16.13) if key == "MHX" else 0)
            bpy.context.view_layer.update()
    if kind == "air" and not key.startswith("LG"):
        for tag, pos in [
            ("Fx_Stress_01", (1, 1, 0)),
            ("Fx_Stress_02", (-2, -1, 0)),
            ("Fx_Leurre", (-4, 0, 0)),
            ("Fx_Reacteur", (-1, 1, 0)),
            ("Fx_Reacteur_02", (-1, -1, 0)),
            ("Fx_Tourelle1_Tir_01", (0, 0, -1)),
        ]:
            anchor(tag, "Chassis", pos)
    if kind == "land" and key not in ("ZFPV100", "CH901"):
        for tag, pos in [
            ("Fx_Incendie", (0, 0, 3)),
            ("Fx_Moteur", (-5, 0, 2.5)),
            ("Fx_Fumee_Chenille_G", (-6, 2, 0)),
            ("Fx_Fumee_Chenille_D", (-6, -2, 0)),
        ]:
            anchor(tag, "Chassis", pos)
    tex = ART / (key + "_paint.png")
    img = bpy.data.images.load(str(tex))
    mat = bpy.data.materials.new("RD_Private_" + key)
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.links.new(
        node.outputs["Color"], mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]
    )
    vs = []
    uvs = []
    bones = []
    limit = 48000 if kind == "sea" else 38500 if kind in ("air", "land") else 43000
    if key in ("CH901", "ZFPV100"):
        limit = 9500
    if key.startswith("LG"):
        limit = 5800
    if key.startswith("LG"):
        # A single static mesh has no rigid skin and loses two SPK rows.
        # Keep the complete forward truck as its own fixed weighted island.
        lo, hi = v[:, :, 0].min(), v[:, :, 0].max()
        front = v[:, :, 0].mean(1) > (lo + hi) * 0.5
        assert front.any() and not front.all()
        anchor("FrontGear", "Chassis", v[front].mean((0, 1)))
        groups[front] = "FrontGear"
    for name in np.unique(groups):
        mask = groups == name
        tri = v[mask]
        uv = t[mask]
        o = nodes[name]
        n = min(len(tri), max(900, int(limit * (len(tri) / len(v)) ** 0.85)))
        if name.startswith("Prop"):
            n = min(n, 3800)
        if key == 'BUCG' and name == 'Hull':
            n = len(tri)
        if len(tri) > n:
            tmp = anchor("Reduce", None, (0, 0, 0))
            shape(tmp, tri, uv, n)
            ob = bpy.data.objects["Reduce_geometry"]
            m = ob.data
            tri = np.array([p.co[:] for p in m.vertices])[np.array([q.vertices[:] for q in m.polygons])]
            uv = np.array([l.uv[:] for l in m.uv_layers.active.data]).reshape(-1, 3, 2)
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.objects.remove(tmp, do_unlink=True)
        a, b, c = tri.transpose(1, 0, 2)
        edge = np.maximum.reduce([np.linalg.norm(x - y, axis=1) for x, y in [(a, b), (a, c), (b, c)]])
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        ids = np.flatnonzero(
            area
            > np.maximum(1.0e-5 if kind == "sea" else 1.0e-8, edge * (0.00028 if kind == "sea" else 0.00001))
        )
        if not len(ids):
            continue
        # The reducer can collapse neighbouring triangles onto each other.
        # Retain explicitly two-sided sheets but only one copy per winding.
        if OUT.name in ("chi47","landing26") or kind == "heli":
            verts = np.ascontiguousarray((tri[ids] / scale).astype("f").round(5))
            verts[verts == 0] = 0
            idx = np.unique(verts.view("V12"), return_inverse=True)[1].reshape(-1, 3)
            start = idx.argmin(1)
            cycled = np.take_along_axis(idx, (start[:, None] + np.arange(3)) % 3, axis=1)
            ids = ids[np.sort(np.unique(cycled, axis=0, return_index=True)[1])]
        if key in ("AG600", "KJ600"):
            from batch48_air import aircraft_uv
            uv = aircraft_uv(key, tri / scale, np.full(len(tri), name))
        ids = ids[tri[ids, :, 0].mean(1).argsort()]
        for j, q in enumerate(np.array_split(ids, int(np.ceil(len(ids) / 4400)))):
            child = o if j == 0 else anchor(name + "Part" + str(j), name, o.matrix_world.translation)
            offset = np.asarray(child.matrix_world.translation)
            local = (tri[q] - offset) @ np.array(child.matrix_world.to_3x3()) + offset
            shape(child, local, uv[q], 4600)
            ob = bpy.data.objects[child.name + "_geometry"]
            m = ob.data
            # Avoid averaged normals across opposed faces and zero-area UV slivers.
            for _ in range(3):
                corners = np.array([u.vector[:] for u in m.corner_normals]).reshape(-1, 3, 3)
                normal = np.array([p.normal[:] for p in m.polygons])
                suspect = np.flatnonzero(np.min(np.sum(normal[:, None] * corners, axis=2), axis=1) < 0.11)
                if not len(suspect):
                    break
                for i in suspect:
                    m.polygons[int(i)].use_smooth = False
                m.update()
            ob.data.materials.append(mat)
            assert len(ob.data.polygons)
            vs.append(tri[q] / scale)
            uvs.append(uv[q])
            bones.append(np.full(len(q), name))
    np.savez(
        root / "export.npz",
        v=np.concatenate(vs).astype("f"),
        t=np.concatenate(uvs).astype("f"),
        parts=np.concatenate(bones),
    )
    if key.startswith("LG"):
        floor = v[:, :, 2].min()
        x = v.reshape(-1, 3)
        # Both bogies of an amphibian may be forward of the origin.
        lo = x[x[:, 2] < floor + 0.35]
        for label, pt in [("Train_Avant", lo[:, 0].max()), ("Train_Arriere", lo[:, 0].min())]:
            anchor(label, "Chassis", (pt, 0, floor))
        sc.gear_contacts = lambda m: None
    ob = bpy.data.objects["Chassis_geometry"]
    sc.publish(key, ob.data, ob, img, tex)
    print("EXPORTED", key, len(np.concatenate(vs)), flush=True)


if __name__ == "__main__":
    import traceback

    for k in sys.argv[sys.argv.index("--") + 1 :]:
        try:
            build(k)
        except Exception:
            print("FAILED", k, flush=True)
            traceback.print_exc()
