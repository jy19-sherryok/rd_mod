"""Blender import of the assembled 99. Retain OBJ coordinates across every rigid part."""

from collections import defaultdict
import bpy
import bmesh
from mathutils import Vector
from armor_fit import M
from ztz99_art import TILES, PAD, SIZE, ART, archive
import re
import numpy as np


def read_obj(z):
    maps = dict(re.findall(r"newmtl (\S+)[\s\S]*?map_Kd textures/(\S+)\.jpg", z.read("ZTZ99A.mtl").decode()))
    b = z.read("ZTZ99A.obj")
    v = np.fromstring(b" ".join(re.findall(rb"^v (.*)", b, re.M)), sep=" ").reshape(-1, 3)
    t = np.fromstring(b" ".join(re.findall(rb"^vt (.*)", b, re.M)), sep=" ").reshape(-1, 2)
    objects = b.split(b"\no ")[1:]
    assert len(objects) == 199, "Review part mapping for the new OBJ revision"
    for i, part in enumerate(objects):
        name = part.split(b"\n")[0].decode()[8:].rsplit("_", 1)[0]
        for m in part.split(b"usemtl ")[1:]:
            texture = maps[m.split(b"\n")[0].decode()]
            f = (
                np.fromstring(
                    b" ".join(re.findall(rb"^f (.*)", m, re.M)).replace(b"/", b" "), sep=" ", dtype=np.int32
                ).reshape(-1, 3, 2)
                - 1
            )
            yield i, name, texture, v[f[:, :, 0]][:, :, [2, 0, 1]], t[f[:, :, 1]]


def tile(tex, uv):
    x, y, w, h = TILES[tex]
    uv = uv.copy()
    if tex == "cn_ztz_99a_track":
        uv[:, :, 1] = (uv[:, :, 1] + 7) / 14
    elif tex == "smooth_barrel_a":
        uv[:, :, 0] /= 4
        uv[:, :, 1] += 1
    elif tex != "SCV":
        uv -= np.floor(uv.mean(axis=1, keepdims=True))
    assert uv.min() > -0.01 and uv.max() < 1.01, (tex, uv.min(), uv.max())
    return (uv * (w - 2 * PAD, h - 2 * PAD) + (x + PAD, SIZE - y - h + PAD)) / SIZE


def group(i, name):
    if i in (38, 44) or 49 <= i <= 74 or i in (19, 184, 185, 192, 193):
        return "Bow"
    if 20 <= i <= 33:
        return "Skirt_" + name.split("_")[3]
    if 10 <= i <= 18 or i in (39, 45):
        return "Deck_" + ("L" if i in (10, 11, 12, 39) else "R")
    if 41 == i or 47 == i:
        return "RearDrums"
    if i in (77, 78):
        return "Chenille_" + ("Gauche" if i == 78 else "Droite") + "_01"
    wheel = re.fullmatch("wheel_([lr])_0([1-6])", name)
    if wheel:
        return "Roue_" + ("G" if wheel[1] == "l" else "D") + wheel[2]
    if name.startswith(("wheel_", "suspension_")):
        return "Axles_" + name.split("_")[1]
    if 114 <= i <= 117 or i == 198:
        return "Canon_01"
    if i in (118, 119, 120, 121, 122, 123):
        return "Canon_02"
    if i == 194:
        return "Tourelle_02"
    if i == 151:
        return "Tourelle_01"
    if i == 154:
        return "Basket"
    if 124 <= i <= 183 or i in (195, 196, 197):
        return "TurretTrim"
    return "Chassis"


def shape(node, tri, uv, limit):
    # Weld in position space while keeping face-corner UV seams intact.
    v, ix = np.unique(tri.reshape(-1, 3).round(6), axis=0, return_inverse=True)
    faces = ix.reshape(-1, 3)
    ordered = np.sort(faces, axis=1)
    oriented = np.take_along_axis(faces, (faces.argmin(1)[:, None] + np.arange(3)) % 3, axis=1)
    keep = np.unique(oriented, axis=0, return_index=True)[1]
    keep = np.sort(keep[np.all(np.diff(ordered[keep], axis=1) > 0, axis=1)])
    mesh = bpy.data.meshes.new(node.name + "_mesh")
    mesh.from_pydata((v - np.array(node.matrix_world.translation)).tolist(), [], faces[keep].tolist())
    layer = mesh.uv_layers.new()
    layer.data.foreach_set("uv", uv[keep].astype("f").ravel())
    mesh.update()
    ob = bpy.data.objects.new(node.name + "_geometry", mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = node
    if len(keep) > limit:
        mod = ob.modifiers.new("Preserve assembly", "DECIMATE")
        mod.ratio = limit / len(keep)
        mod.use_collapse_triangulate = True
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    mesh = ob.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Preserve source winding on open shells.
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=0.76)
    print(node.name, len(tri), len(mesh.polygons), len(mesh.vertices), flush=True)


def build(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    _, src = archive()
    parts = defaultdict(list)
    hull = []
    for i, name, tex, v, uv in read_obj(src):
        g = group(i, name)
        if i == 191:
            hull.append((v, tile("ztz_99a_body", uv)))
            continue
        if key == "Z99B" and g in ("Canon_02", "Tourelle_02"):
            continue
        if g == "Canon_01":
            # Source barrel slopes down in its rest pose. Level it about the mantlet.
            a = 0.0309
            x, z = v[:, :, 0] - 1.23, v[:, :, 2] - 1.788
            v[:, :, 0] = 1.23 + np.cos(a) * x - np.sin(a) * z
            v[:, :, 2] = 1.788 + np.sin(a) * x + np.cos(a) * z
        name = tex.removesuffix("_ussr_camo_green").removesuffix("_c")
        parts[g].append((v, tile(name, uv)))
    # The source repeats 29,755 hull faces across three OBJ material runs.
    # Deduplicate the whole hull before partitioning for 16-bit buffers.
    v, uv = (np.vstack(a) for a in zip(*hull))
    _, ix = np.unique(v.reshape(-1, 3), axis=0, return_inverse=True)
    f = ix.reshape(-1, 3)
    oriented = np.take_along_axis(f, (f.argmin(1)[:, None] + np.arange(3)) % 3, axis=1)
    keep = np.sort(np.unique(oriented, axis=0, return_index=True)[1])
    assert len(keep) == 34132
    for suffix, ids in zip("ABC", np.array_split(keep, 3)):
        parts["Hull" + suffix].append((v[ids], uv[ids]))
    # A narrow open seam between each curved fender and its outboard edge
    # otherwise exposes a stripe of moving tread. Back it from the inside.
    for side in (-1, 1):
        box = np.array(
            [(x, side * 1.691 + y, z) for x in (3.576, 3.593) for y in (-0.034, 0.034) for z in (0.922, 1.17)]
        )
        faces = [
            [0, 1, 3],
            [0, 3, 2],
            [4, 6, 7],
            [4, 7, 5],
            [0, 4, 5],
            [0, 5, 1],
            [2, 3, 7],
            [2, 7, 6],
            [0, 2, 6],
            [0, 6, 4],
            [1, 5, 7],
            [1, 7, 3],
        ]
        parts["Bow"].append((box[faces], np.full((12, 3, 2), (0.25, 0.008))))
    allv = np.vstack([v for boxes in parts.values() for v, _ in boxes]).reshape(-1, 3)
    scale = np.array([11 / np.ptp(allv[:, 0]), 3.50 / np.ptp(allv[:, 1]), 1]) * M
    origin = np.array([0.0, 0.0, -allv[:, 2].min()]) * scale + (0, 0, 0.01)

    def point(x, y, z):
        return Vector((np.array((x, y, z)) * scale + origin).tolist())

    def pivot(name, where, parent=None):
        obj = bpy.data.objects.new(name, None)
        scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = Vector(where) - (parent.matrix_world.translation if parent else Vector())
        bpy.context.view_layer.update()
        return obj

    base = pivot("Chassis", (0, 0, 0))
    turn = pivot("Tourelle_01", point(-0.075, 0, 1.55), base)
    axis = pivot("Axe_Canon_01", point(1.23, 0, 1.788), turn)
    gun = pivot("Canon_01", axis.matrix_world.translation, axis)
    location = point(-0.208, -0.556, 2.55) if key == "Z99A" else point(-0.378, -0.556, 2.79)
    roof = pivot("Tourelle_02", location, turn)
    if key == "Z99A":
        aim = pivot("Axe_Canon_02", point(-0.075, -0.607, 2.855), roof)
        second = pivot("Canon_02", aim.matrix_world.translation, aim)
        pivot("Fx_Tourelle2_Tir_01", point(1.17, -0.607, 2.855), second)
    else:
        # Fixed collar clears the original hatch and sight throughout yaw.
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=24, radius=0.148 * M, depth=0.235 * M, location=location - Vector((0, 0, 0.29 * M))
        )
        collar = bpy.context.object
        collar.name = "StationBase_geometry"
        collar.parent = turn
        collar.location -= turn.matrix_world.translation
        for loop in collar.data.uv_layers.active.data:
            loop.uv = (0.25, 0.008)
        # Copy the final calibrated SCV hierarchy verbatim, with a new atlas region.
        names = [
            "Tourelle_02_geometry",
            "Axe_Canon_02",
            "Canon_02",
            "Canon_02_geometry",
            "Fx_Tourelle2_Tir_01",
        ]
        with bpy.data.libraries.load(str(ART / "Z100FS.blend")) as (_, dest):
            dest.objects = names.copy()
        byname = {o.name: o for o in dest.objects}
        for n in names:
            ob = byname[n]
            scene.collection.objects.link(ob)
            if n in ("Tourelle_02_geometry", "Axe_Canon_02"):
                ob.parent = roof
            if ob.type == "MESH":
                data = ob.data.uv_layers.active.data
                uv = np.array([loop.uv[:] for loop in data])
                data.foreach_set("uv", tile("SCV", uv).astype("f").ravel())
        # The imported original ancestors are not part of this vehicle.
        for obj in list(bpy.data.objects):
            if not obj.users_collection:
                bpy.data.objects.remove(obj, do_unlink=True)
    for n, p in {
        "Fx_Stress_01": (2.9, 0, 1.39),
        "Fx_Stress_02": (-3, 0, 1.65),
        "Fx_Incendie": (0, 0, 1.6),
        "Fx_Moteur": (-3, 0, 1.62),
    }.items():
        pivot(n, point(*p), base)
    for side, s in [("G", 1), ("D", -1)]:
        for n in ["Fx_Fumee_Chenille_", "FX_Fumee_Roue_"]:
            pivot(n + side + "1", point(-2.43, s * 1.4, 0.08), base)
    for name, entries in parts.items():
        v = np.vstack([v for v, _ in entries]) * scale + origin
        uv = np.vstack([uv for _, uv in entries])
        if name.startswith("Roue_"):
            center = (v.min((0, 1)) + v.max((0, 1))) / 2
            radial = np.linalg.norm((v - center)[:, :, [0, 2]], axis=2)
            uv[radial.min(1) > 0.715] = (0.25, 0.008)
            lift = pivot("Roue_Elev_" + name[5:], center, base)
            pivot(name, center, lift)
        if name == "Canon_01":
            tip = v[v[:, :, 0] > v[:, :, 0].max() - 0.018].mean(0)
            tip[0] = v[:, :, 0].max()
            for j in (1, 2):
                pivot("Fx_Tourelle1_Tir_0" + str(j), tip, gun)
        if name not in scene.objects:
            parent = turn if name in ("Basket", "TurretTrim") else base
            pivot(name, parent.matrix_world.translation, parent)
        limit = 850 if name.startswith("Roue_") else 5400
        if name == "Bow":
            limit = len(v)
        if name.startswith("Skirt"):
            limit = len(v)
        if name.startswith("Chenille"):
            limit = 4200
        shape(scene.objects[name], v, uv, limit)
    bpy.context.view_layer.update()
