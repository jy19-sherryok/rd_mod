"""Import the 96B, ZTL-11 and 05 as rigid vehicles in the existing armory pipeline."""

import re
from collections import defaultdict
import bpy
from mathutils import Vector
import numpy as np
from armor_fit import M
from ztz99 import shape
from assault_art import out, read_obj, atlas_uv, region


def node(name, xyz, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = Vector(xyz) - (
        parent.matrix_world.translation if parent else Vector()
    )
    bpy.context.view_layer.update()
    return obj


def assign(k, i, n):
    w = re.fullmatch("wheel_([lr])_0([1-6])", n)
    if w:
        return "Roue_" + ("G" if w[1] == "l" else "D") + w[2]
    if n.startswith("track_"):
        return "Chenille_" + ("Gauche" if n == "track_l" else "Droite") + "_01"
    if n.startswith(("suspension_", "wheel_", "wires_", "bone_roll_driver")):
        return "Axles_" + ("G" if "_l_" in n else "D")
    if n == "bone_turret":
        return "Tourelle_01"
    if n == "mg_aa_mount_h":
        return "Tourelle_02"
    if k == "Z96B":
        if i in (80, 81, 82, 133, 134):
            return "Canon_01"
        if i in (111, 112, 113):
            return "Canon_02"
        if 76 <= i <= 113 or i in (135, 136):
            return "TurretTrim"
        if "armor_body" in n:
            return "Skirt"
        if n.startswith("ex_era"):
            return "Bow"
    else:
        if i in (17, 18, 19, 75):
            return "Canon_01"
        if i == 16:
            return "Canon_02"
        if 13 <= i <= 24 or i in (73, 74):
            return "TurretTrim"
        if n.startswith("breakwater"):
            return "Bow"
    return "Chassis" if n == "x_root" else "Fittings"


def inset_ztl(n, v):
    # Recess only the original hull below the side panels. Preserve the outer
    # plate edges, painted numbers and bolt heads during simplification.
    _, ix = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    f = ix.reshape(-1, 3)
    mask = np.zeros(ix.size, dtype=bool)
    hull = n == "x_root"
    mask[f[0 if hull else 117]] = True
    while True:
        touched = mask[f].any(1)
        if mask[f[touched]].all():
            break
        mask[f[touched]] = True
    assert touched.sum() == (2152 if hull else 2438)
    if hull:
        x = v[touched, :, 0]
        v[touched, :, 0] = x - np.sign(x) * np.clip((abs(x) - 2.37) * 0.035, 0, 0.022)
    y = v[touched, :, 1]
    v[touched, :, 1] = y - np.sign(y) * np.clip(
        (abs(y) - (0.75 if hull else 0.78)) * 0.05, 0, 0.024
    )
    return touched


def collect(k):
    parts = defaultdict(list)
    if k == "ZTD05":
        data = np.load(out / "marine.npz")
        v, t, g = data["v"], data["t"], data["g"]
        for name in np.unique(g):
            parts[str(name)].append((v[g == name], t[g == name]))
    else:
        for i, n, tex, v, t in read_obj(k):
            g = assign(k, i, n)
            if k == "ZTL11" and n in ("x_root", "bone_turret") and len(v) == 21845:
                under = inset_ztl(n, v)
                parts["InnerHull" if n == "x_root" else "InnerTurret"].append(
                    (v[under], atlas_uv(region(tex), t[under]))
                )
                v, t = v[~under], t[~under]
            if k == "Z96B" and g == "Canon_01":
                a = 0.038
                x, z = v[:, :, 0] - 1.22, v[:, :, 2] - 1.793
                v[:, :, 0] = 1.22 + np.cos(a) * x - np.sin(a) * z
                v[:, :, 2] = 1.793 + np.sin(a) * x + np.cos(a) * z
            parts[g].append((v, atlas_uv(region(tex), t)))
        assert i == {"Z96B": 137, "ZTL11": 84}[k]
    return parts


def build(k):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    parts = collect(k)
    allv = np.vstack([v for boxes in parts.values() for v, _ in boxes]).reshape(-1, 3)
    # Use the wheeled chassis length without barrel overhang. 05 has its wave deflector extended.
    sx, sy, sz = {
        "Z96B": (1, 3.45 / np.ptp(allv[:, 1]), 1),
        "ZTL11": (8 / 8.366, 3.01 / np.ptp(allv[:, 1]), 8 / 8.366),
        "ZTD05": (9.50 / np.ptp(allv[:, 0]), 3.37 / np.ptp(allv[:, 1]), 1),
    }[k]
    scale = np.array([sx, sy, sz]) * M
    offset = np.array([-0.75 if k == "ZTD05" else 0, 0, -allv[:, 2].min()]) * scale + (
        0,
        0,
        0.01,
    )

    def pos(x, y, z):
        return Vector((np.array([x, y, z]) * scale + offset).tolist())

    turn, main, roof, second, top = {
        "Z96B": (
            (0, 0, 1.49),
            (1.22, 0, 1.793),
            (-0.16, -0.57, 2.33),
            (0.27, -0.57, 2.757),
            1.53,
        ),
        "ZTL11": (
            (0, 0, 2.22),
            (1.12, 0, 2.58),
            (-0.15, -0.56, 3.11),
            (-0.08, -0.59, 3.465),
            2.0,
        ),
        "ZTD05": (
            (0, 0, 2.1),
            (0.8, 0, 2.433),
            (-0.44, 0, 2.91),
            (-0.44, 0, 3.5),
            1.96,
        ),
    }[k]
    base = node("Chassis", (0, 0, 0))
    turret = node("Tourelle_01", pos(*turn), base)
    station = node("Tourelle_02", pos(*roof), turret)
    guns = []
    for i, (center, parent) in enumerate(((main, turret), (second, station)), 1):
        axis = node("Axe_Canon_0" + str(i), pos(*center), parent)
        guns.append(node("Canon_0" + str(i), pos(*center), axis))
    for name, x in [
        ("Fx_Stress_01", 2.7),
        ("Fx_Stress_02", -2.6),
        ("Fx_Incendie", 0),
        ("Fx_Moteur", -2.44),
    ]:
        node(name, pos(x, 0, top), base)
    for s, side in [(1, "G"), (-1, "D")]:
        for p in ["Fx_Fumee_Chenille_", "FX_Fumee_Roue_"]:
            node(p + side + "1", pos(-2.1, s * 1.35, 0.09), base)
    for name, items in parts.items():
        v, t = (np.vstack(a) for a in zip(*items))
        if k == "Z96B" and name == "Canon_01":
            # Match the gun-forward reference without spreading the axle locations.
            extension = 10.65 - (v[:, :, 0].max() - allv[:, 0].min())
            v[:, :, 0] += extension * np.clip((v[:, :, 0] - 2.05) / 3.25, 0, 1)
        if name.startswith("Roue_"):
            mid = (v.min((0, 1)) + v.max((0, 1))) / 2
            center = pos(*mid)
            v[:, :, 0] = mid[0] + (v[:, :, 0] - mid[0]) * sz / sx
            elev = node("Roue_Elev_" + name[5:], center, base)
            node(name, center, elev)
        v = v * scale + offset
        if name in ("Canon_01", "Canon_02"):
            num = int(name[-1])
            tip = v[v[:, :, 0] > v[:, :, 0].max() - 0.012].mean(0)
            tip[0] = v[:, :, 0].max()
            for j in range(1, 3 if num == 1 else 2):
                node(f"Fx_Tourelle{num}_Tir_0{j}", tip, guns[num - 1])
        if name not in scene.objects:
            parent = (
                turret
                if name in ("TurretTrim", "InnerTurret")
                else station
                if name == "Feed"
                else base
            )
            node(name, parent.matrix_world.translation, parent)
        _, ix = np.unique(v.reshape(-1, 3).round(6), axis=0, return_inverse=True)
        f = ix.reshape(-1, 3)
        oriented = np.take_along_axis(
            f, (f.argmin(1)[:, None] + np.arange(3)) % 3, axis=1
        )
        keep = np.sort(np.unique(oriented, axis=0, return_index=True)[1])
        if k == "ZTD05" and name == "Canon_02":
            # The original roof gun has collinear triangles that survive welding
            # and acquire spurious normals after FBX coordinate quantization.
            a, b, c = v[keep].transpose(1, 0, 2)
            keep = keep[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-7]
        print(k, name, "removed", len(v) - len(keep))
        segments = {"Chassis": 3, "Tourelle_01": 2, "TurretTrim": 2}.get(name, 1)
        if k == "ZTD05" and name.startswith("Chenille"):
            segments = 6
        for j, ids in enumerate(np.array_split(keep, segments)):
            parent = scene.objects[name]
            if j:
                parent = node(
                    name + "Detail" + str(j), parent.matrix_world.translation, parent
                )
            limit = 3100 if segments == 6 else 5300
            if name.startswith("Roue_"):
                limit = 1800 if k == "ZTL11" else 1070
            if name.startswith(("Drive", "Axles")):
                limit = 3400
            if name == "Feed":
                limit = 1200
            shape(parent, v[ids], t[ids], limit)
    # Tyre simplification changes the lower tangent. Seat all four axles
    # against the same showroom datum as the tracked vehicles.
    bpy.context.view_layer.update()
    if k == "ZTL11":
        for obj in scene.objects:
            if obj.type == "MESH" and obj.name.startswith("Roue_"):
                obj.parent.parent.location.z += 0.01 - min(
                    (obj.matrix_world @ p.co).z for p in obj.data.vertices
                )
    bpy.context.view_layer.update()
