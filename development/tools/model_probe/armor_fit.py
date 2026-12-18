"""Blender geometry corrections on unscaled, original rig sources only."""

from math import pi, sin, cos
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Matrix

# Mean of packed retail M1A2 length / 387 in and width / 144 in.
M = (21.603 / (387 * 0.0254) + 8.023 / (144 * 0.0254)) / 2
BASE = Path(__file__).resolve().parents[2] / "build/modeling/armor"


def surface(obj, points, faces, uv):
    mesh = bpy.data.meshes.new(obj.name + "_fit")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    tex = mesh.uv_layers.new()
    tex.data.foreach_set("uv", np.array(uv, dtype="f").ravel())
    obj.data = mesh


def make_mesh(name, parent):
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    obj.parent = parent
    bpy.context.scene.collection.objects.link(obj)
    return obj


class Parts:
    def __init__(self):
        self.verts = []
        self.polys = []
        self.inks = []

    def section(self, y, width, outline, c=0):
        # Solid extruded along Y. Points run counter-clockwise in X,Z.
        v = self.verts
        n = len(outline)
        k = len(v)
        for d in (-0.5, 0.5):
            v.extend((x, y + width * d, z) for x, z in outline)
        self.polys.extend([tuple(range(k, k + n)), tuple(reversed(range(k + n, k + 2 * n)))])
        for i in range(n):
            a = k + i
            b = k + (i + 1) % n
            self.polys.append((a, a + n, b + n, b))
        self.inks.extend([c] * (n + 2))

    def box(self, x, y, z, length, w, h, c=0):
        self.section(
            y, w, [(x + a * length / 2, z + b * h / 2) for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]], c
        )

    def build(self, obj, tracked=False, fender=False):
        uv = []
        for face, c in zip(self.polys, self.inks):
            p = np.asarray([self.verts[i] for i in face])
            a = np.argmax(abs(np.cross(p[1] - p[0], p[-1] - p[0])))
            for i, (x, y, z) in enumerate(p):
                if fender:
                    # Tile 14 on the private ZTQ atlas. Map the sheet across
                    # the front, keeping the trim in its own swatches.
                    u = 0.627 + (y - 2.846 * np.sign(y)) * 0.15 + 0.012 * (x - 4)
                    v = 0.081 + 0.094 * (z - 1.153) if not c else 0.073 - c * 0.01953 + (i % 3) * 0.002
                    uv.append((u, v))
                elif tracked:
                    uv.append((0.327 + (i % 2) * 0.012, 0.407 + c * 0.023 + (i // 2) * 0.012))
                elif c == 0:
                    u, v = ((y, z - 4.5), (x, z - 4.5), (x, y))[a]
                    if a == 0:
                        v += 0.48 * x
                    uv.append((0.5 + u / 26, 0.75 + v / 26))
                else:
                    uv.append(
                        (
                            (c % 4 + 0.5 + 0.19 * cos(i * pi / 2)) / 4,
                            0.5 - (c // 4 + 0.5 + 0.17 * sin(i * pi / 2)) * 192 / 2048,
                        )
                    )
        surface(obj, self.verts, self.polys, uv)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()


def parents(obj):
    while obj.parent:
        obj = obj.parent
        yield obj


def forebody(key):
    # Cut off both the solid printing core and its paper-thin overlay.
    # Leave the suspension, wheel assemblies, weapons and side skirts intact.
    scene = bpy.context.scene
    root = scene.objects["Chassis"]
    heavy = key.startswith("Z99")
    scv = key == "Z100FS"
    x0 = 5.55
    for o in list(scene.objects):
        if o.type != "MESH" or o.name.startswith(("Chenille", "Roue", "Skirt_")):
            continue
        if heavy and o.name == "Chassis_geometry":
            # The front deck includes the moulded fender arches.
            continue
        if any(a.name.startswith(("Tourelle", "Roue", "Chenille")) for a in parents(o)):
            continue
        if max((o.matrix_world @ v.co).x for v in o.data.vertices) < x0:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bmesh.ops.bisect_plane(
            bm,
            geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
            plane_co=(x0, 0, 0),
            plane_no=(1, 0, 0),
            clear_outer=True,
            dist=0.00001,
        )
        bm.transform(o.matrix_world.inverted())
        bm.to_mesh(o.data)
        bm.free()
        if not o.data.polygons:
            bpy.data.objects.remove(o, do_unlink=True)
    if scv:
        # Sink the hidden rear deck plate below the louvres.
        o = scene.objects["Chassis_geometry"]
        inv = o.matrix_world.inverted()
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            if abs(p.y) > 2.72 and p.x < 0.4 and 4.27 < p.z < 4.34:
                p.z -= 0.056
                v.co = inv @ p
    if not heavy:
        for o in scene.objects:
            if o.type != "MESH" or not o.name.startswith("Roue_"):
                continue
            # Rubber tyres and the raised, smaller hub use separate swatches.
            m = o.data
            a = np.array([o.matrix_world @ v.co for v in m.vertices])
            radii = np.linalg.norm((a - (a.max(0) + a.min(0)) / 2)[:, [0, 2]], axis=1)
            for f in m.polygons:
                r = radii[list(f.vertices)].max() / radii.max()
                if r > 0.96 or r < 0.32:
                    for i in f.loop_indices:
                        x, y, z = a[m.loops[i].vertex_index]
                        m.uv_layers.active.data[i].uv = (
                            0.12 + (0.25 if r < 0.32 else 0) + x * 0.008,
                            0.35 + z * 0.011,
                        )
    nose = Parts()
    if heavy:
        # Keep the arched mudguards of kit part 32. Continue them down
        # past the idlers, with a folded outer edge and a short rubber flap.
        nose.section(0, 5.27, [(5.44, 1.05), (6.20, 1.05), (8.36, 2.39), (8.33, 2.63), (5.44, 2.54)])
        for s in (-1, 1):
            # Close the recessed printing seat under the forward armour row.
            for j in range(3):
                nose.section(
                    s * (0.388 + j * 0.78),
                    0.756,
                    [(6.958, 2.48), (8.423, 2.413), (8.423, 2.923), (6.958, 3.374)],
                )
            y = s * 3.337
            nose.section(
                y,
                1.450,
                [(8.086, 1.22), (8.217, 1.22), (8.56, 2.68), (8.49, 2.836), (8.29, 2.876), (8.184, 2.02)],
            )
            nose.section(y, 1.436, [(7.973, 0.79), (8.094, 0.79), (8.185, 1.31), (8.09, 1.39)], 4)
            nose.section(
                s * 4.079,
                0.05,
                [(7.932, 1.26), (8.128, 1.26), (8.464, 2.714), (8.116, 2.937), (7.01, 2.441), (7.01, 2.198)],
                1,
            )
            # Three pressed ribs meet the fastening strip at the lower fold.
            for offset in (-0.393, 0, 0.393):
                nose.section(
                    y + s * offset, 0.056, [(8.228, 1.425), (8.294, 1.425), (8.536, 2.45), (8.473, 2.45)], 1
                )
            nose.box(8.244, y, 1.315, 0.09, 1.421, 0.115, 3)
            for offset in (-0.57, -0.19, 0.19, 0.57):
                nose.box(8.301, y + offset, 1.315, 0.045, 0.059, 0.059, 6)
            for j in range(2):
                light_y = s * (2.983 + 0.575 * j)
                nose.box(8.399, light_y, 2.858, 0.39, 0.472, 0.369, 3)
                nose.box(8.612, light_y, 2.872, 0.066, 0.331, 0.201, 7 if not j else 9)
            nose.box(7.95, s * 2.02, 2.15, 0.26, 0.36, 0.26, 3)
            nose.box(8.10, s * 2.02, 2.15, 0.10, 0.19, 0.13, 5)
    else:
        # 100 family: a single wide lower glacis, continuous from belly to
        # visor strip. The two lamp housings stop above the moving tracks.
        deck = 3.61 if scv else 3.91
        nose.section(
            0,
            5.36,
            [(5.41, 0.93), (6.88, 0.93), (8.81, 2.99), (8.81, 3.47), (5.55, deck), (5.41, deck - 0.04)],
        )
        nose.box(8.822, 0, 3.33, 0.067, 4.91, 0.21, 1)
        for s in (-1, 1):
            nose.section(
                s * 3.416, 1.67, [(5.54, 2.47), (8.02, 2.47), (8.79, 2.88), (8.79, 3.57), (5.55, 4.06)]
            )
            nose.section(
                s * 4.199, 0.30, [(5.54, 1.52), (7.03, 1.52), (8.722, 2.89), (8.722, 3.511), (5.54, 4.001)]
            )
            nose.section(
                s * 4.377, 0.085, [(5.56, 1.69), (6.97, 1.69), (7.26, 1.94), (7.26, 3.76), (5.56, 4.02)]
            )
            nose.section(s * 4.377, 0.085, [(7.31, 1.98), (8.72, 3.05), (8.72, 3.54), (7.31, 3.75)])
            nose.section(s * 4.21, 0.152, [(5.55, 1.1), (6.63, 1.1), (7.04, 1.61), (5.55, 1.61)])
            # Sloped track guards close the open strip below each light.
            # Kept clear of the idler arc, with a separate flexible last flap.
            nose.section(
                s * 3.487, 1.68, [(7.87, 0.91), (7.98, 0.91), (8.809, 2.86), (8.78, 3.02), (8.54, 2.82)]
            )
            for j in range(3):
                z = 1.39 + 0.448 * j
                x = 7.98 + (z - 0.91) * 0.425
                nose.section(
                    s * 3.516,
                    1.56,
                    [
                        (x - 0.026, z - 0.064),
                        (x + 0.023, z - 0.064),
                        (x + 0.069, z + 0.048),
                        (x + 0.011, z + 0.048),
                    ],
                    1,
                )
            nose.section(s * 3.476, 1.61, [(7.854, 0.74), (7.987, 0.74), (8.08, 1.069), (7.87, 1.069)], 3)
            nose.section(
                s * 4.265, 0.11, [(7.86, 0.94), (7.931, 0.94), (8.724, 2.88), (8.66, 3.18), (7.86, 2.24)]
            )
            nose.box(8.819, s * 3.38, 3.19, 0.093, 1.14, 0.585, 4)
            nose.box(8.867, s * 3.38, 3.26, 0.063, 0.91, 0.286, 7)
            nose.box(8.906, s * 3.38, 3.28, 0.045, 0.68, 0.141, 15)
            for i in range(4):
                nose.box(8.87, s * 3.38, 2.966 + i * 0.052, 0.032, 0.99, 0.018, 1)
            for y in (0.52, 1.37, 2.06):
                nose.box(8.864, s * y, 3.31, 0.073, 0.366, 0.114, 7)
            # Two towing eyes follow the face rather than the old floating strip.
            y = s * 1.19
            for dy in (-0.115, 0.115):
                nose.section(
                    y + dy, 0.079, [(7.67, 1.92), (8.04, 1.92), (8.11, 2.05), (8.09, 2.26), (7.95, 2.26)], 1
                )
            nose.box(8.09, y, 2.04, 0.083, 0.31, 0.12, 3)
            nose.box(6.06, s * 3.43, 4.08, 0.46, 0.073, 0.067, 1)
            for dx in (-0.18, 0.18):
                nose.box(6.06 + dx, s * 3.43, 3.99, 0.06, 0.069, 0.208, 1)
    if scene.objects.get("Chassis_geometry"):
        nose.build(rigid("Bow", root))
    else:
        nose.build(make_mesh("Chassis_geometry", root))


def rigid(name, parent):
    node = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(node)
    node.parent = parent
    return make_mesh(name + "_geometry", node)


def running_belt(obj, s):
    # Replace disconnected, decimated track fragments with two runs, drive
    # and idler arcs, and solid pads. Wheel centres come from the source rig.
    link = Parts()
    ring = [(-7.25, 0.125), (1.94, 0.125)]
    for j in range(14):
        a = -1.13 + 2.70 * j / 13
        ring.append((3.747 + 0.635 * cos(a), 1.51 + 0.635 * sin(a)))
    for j in range(14):
        a = 1.571 + 2.70 * j / 13
        ring.append((-8.545 + 0.768 * cos(a), 1.51 + 0.768 * sin(a)))
    for (x, z), (x1, z1) in zip(ring, ring[1:] + ring[:1]):
        dx, dz = x1 - x, z1 - z
        length = (dx * dx + dz * dz) ** 0.5
        count = max(1, round(length / 0.222))
        for j in range(count):
            for a, b, w, frac, c in [(-0.073, 0.053, 1.085, 1, 0), (0.049, 0.119, 0.879, 0.87, 1)]:
                points = [
                    (x + dx * (j + i) / count + dz * r / length, z + dz * (j + i) / count - dx * r / length)
                    for i, r in [(0, b), (frac, b), (frac, a), (0, a)]
                ]
                link.section(s * 2.829, w, points, c)
    link.build(obj, True)


def light_tank():
    scene = bpy.context.scene
    data = np.load(BASE / "Q15-clean.npz")
    # The original independent gun was the coax. Keep it on the main
    # trunnion. Extract the actual roof gun and cradle from the turret.
    objs = scene.objects
    coax = objs["Canon_02_geometry"]
    mat = coax.matrix_world.copy()
    coax.name = "Coax_geometry"
    coax.parent = objs["Canon_01"]
    coax.matrix_world = mat
    make_mesh("Canon_02_geometry", objs["Canon_02"])
    make_mesh("Tourelle_02_geometry", objs["Tourelle_02"])
    sleeve = Parts()
    sleeve.box(-1.817, 0.685, 6.115, 1.526, 0.059, 0.059)
    sleeve.box(-3.068, 0.682, 5.914, 0.178, 0.155, 0.352)
    sleeve.build(rigid("GunSleeve", objs["Canon_02"]), True)
    bpy.context.view_layer.update()
    sleeve_obj = objs["GunSleeve_geometry"]
    sleeve_obj.data.transform(sleeve_obj.matrix_world.inverted())
    x, y, z = data["Tourelle_01_geometry"].mean(1).T
    station = (z > 5.62) & (x > -3.65) & (x < -0.8) & (y > 0.15) & (y < 1.37)
    pitch = station & (data["Tourelle_01_geometry"][:, :, 2].min(1) > 5.80)
    groups = {
        "Tourelle_01_geometry": ~station,
        "Tourelle_02_geometry": station & ~pitch,
        "Canon_02_geometry": pitch,
        "Chassis_geometry": None,
        "Canon_01_geometry": None,
    }
    for name, mask in groups.items():
        o = scene.objects[name]
        source = name if mask is None else "Tourelle_01_geometry"
        if mask is None:
            mask = slice(None)
        verts, tri = np.unique(data[source][mask].reshape(-1, 3).round(6), axis=0, return_inverse=True)
        surface(o, verts.tolist(), tri.reshape(-1, 3).tolist(), data[source + "_uv"][mask])
        o.data.transform(o.matrix_world.inverted())
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=0.68)
    # The leading edge of the original skirt stops above the idler.
    # Keep the new aprons rigid on the hull, even when the turret turns.
    guards = Parts()
    for s in (-1, 1):
        y = s * 2.846
        guards.section(
            y,
            1.324,
            [(4.506, 1.153), (4.611, 1.153), (4.753, 2.037), (4.654, 2.263), (4.555, 2.247), (4.553, 1.634)],
        )
        guards.section(y, 1.295, [(4.377, 0.694), (4.498, 0.694), (4.586, 1.243), (4.473, 1.235)], 3)
        guards.section(
            s * 3.419,
            0.063,
            [(4.154, 1.305), (4.54, 1.155), (4.657, 2.102), (4.383, 2.304), (3.451, 2.448), (3.32, 2.171)],
            1,
        )
        for z in (1.436, 1.714, 1.954):
            x = 4.611 + 0.161 * (z - 1.153)
            guards.section(
                y,
                1.214,
                [
                    (x - 0.018, z - 0.036),
                    (x + 0.029, z - 0.036),
                    (x + 0.042, z + 0.036),
                    (x - 0.012, z + 0.036),
                ],
                1,
            )
        guards.box(4.622, y, 1.207, 0.064, 1.271, 0.103, 2)
        for off in (-0.488, -0.156, 0.156, 0.488):
            guards.box(4.66, y + off, 1.211, 0.029, 0.047, 0.045, 1)
    guard = rigid("Bow", objs["Chassis"])
    guards.build(guard, fender=True)
    bpy.context.view_layer.update()
    guard.data.transform(guard.matrix_world.inverted())
    for s, k in [(1, "Gauche"), (-1, "Droite")]:
        o = scene.objects["Chenille_" + k + "_01"]
        running_belt(o, s)
        o.data.transform(o.matrix_world.inverted())


def fit(key):
    if key.startswith(("Z100", "Z99")):
        forebody(key)
    if key == "Q15":
        light_tank()
    bpy.context.view_layer.update()
    scene = bpy.context.scene
    world = {o: o.matrix_world.copy() for o in scene.objects}
    points = {o: np.array([world[o] @ v.co for v in o.data.vertices]) for o in world if o.type == "MESH"}
    # World-space fit then bake at unit scale. Scale sockets and pivots with
    # their parent geometry, without multiplying child translations twice.
    centers = {o: np.array(w.translation) for o, w in world.items()}

    def assign(name, pos):
        centers[scene.objects[name]] = np.asarray(pos, dtype=float)

    def extent(axis, source):
        a = np.concatenate(source)[:, axis]
        return a.min(), a.max()

    hull = [p for o, p in points.items() if not any(t.name.startswith("Tourelle") for t in parents(o))]
    rear, front = extent(0, hull)
    left, right = extent(1, hull)
    low = extent(2, list(points.values()))[0]
    gun_end = extent(0, list(points.values()))[1]
    # Hull, width, gun-forward length. 100 and SCV share the same tub.
    length, width, total = {
        "Q15": (7.5, 3.30, 9.20),
        "Z99A": (7.30, 3.50, 11),
        "Z99B": (7.30, 3.50, 11),
        "Z100": (7.39, 3.675, 9.485),
        "Z100FS": (7.39, 3.675, None),
        "ZBD04A": (7.20, 3.2, None),
        "ZBL09": (8, 3.01, None),
        "Z09CMD": (8, 3.01, None),
    }[key]
    sx = M * length / (front - rear)
    sy = M * width / (right - left)
    sz = {
        "Q15": M * 2.5 / 5.4,
        "Z99A": M * 2.37 / 6.05,
        "Z99B": M * 2.37 / 6.05,
        "Z100": 0.89,
        "Z100FS": 0.89,
        "ZBD04A": 0.907,
        "Z09CMD": M * 2.1 / 5.31,
        "ZBL09": M * 2.1 / 5.31,
    }[key]
    # Pivot the light tank about the actual turret bearing, not the bbox
    # including the bustle. The original gun origin was half-way up the tube.
    if key == "Q15":
        assign("Tourelle_01", (-1.81, 0, 3.49))
        for n in ("Canon_01", "Axe_Canon_01"):
            assign(n, (0.565, -0.009, 4.11))
        assign("Tourelle_02", (-3.067, 0.685, 5.46))
        for n in ("Canon_02", "Axe_Canon_02"):
            assign(n, (-3.067, 0.685, 6.10))
        assign("Fx_Tourelle2_Tir_01", (-1.04, 0.685, 6.14))
    if key in ("Z100", "Z100FS", "Q15"):
        gun = points[scene.objects["Canon_01_geometry"]]
        gun_end = gun[:, 0].max()
        end = gun[gun[:, 0] > gun_end - 0.09]
        muzzle = (end.max(0) + end.min(0)) * 0.5
        muzzle[0] = gun_end
        for o in world:
            if o.name.startswith("Fx_Tourelle1_Tir_"):
                centers[o] = muzzle
    if key in ("Z100", "Z100FS"):
        for n in ("Canon_01", "Axe_Canon_01"):
            assign(n, (1.25, 0, 5.52 if key == "Z100" else 5.81))
        if key == "Z100FS":
            for n in range(1, 5):
                p = centers[scene.objects["AA_1_" + str(n)]]
                p[1] = np.sign(p[1]) * (3.045 if n < 3 else 3.75)
                p[2] += 0.009
    mid = (front + rear) * 0.5

    def project(o, raw):
        p = np.atleast_2d(raw).copy()
        x = p[:, 0]
        if key == "Q15" and (
            o.name.startswith(("Tourelle_", "Canon_", "Axe_Canon_", "Fx_Tourelle"))
            or any(a.name.startswith("Tourelle_") for a in parents(o))
        ):
            # Preserve local turret proportions. Adjust barrel overhang only.
            x[:] = (x + 1.81) * sz + (-1.81 - mid) * sx
        else:
            x[:] = (x - mid) * sx
        if total and (o.name.startswith("Fx_Tourelle1_") or o.name == "Canon_01_geometry"):
            barrel = 1.72 if key == "Q15" else 5.36
            begin = (barrel + 1.81) * sz + (-1.81 - mid) * sx if key == "Q15" else (barrel - mid) * sx
            x[:] = np.where(
                np.atleast_2d(raw)[:, 0] > barrel,
                begin
                + (np.atleast_2d(raw)[:, 0] - barrel)
                * (M * (total - length / 2) - begin)
                / (gun_end - barrel),
                x,
            )
        p[:, 1] = (p[:, 1] - (left + right) / 2) * sy
        p[:, 2] = (p[:, 2] - low) * sz + 0.01
        if o.name.startswith("Roue_") and o.type == "MESH":
            p[:, 0] += (np.atleast_2d(raw)[:, 0] - centers[o][0]) * (sz - sx)
        return p

    pos = {o: project(o, c)[0] for o, c in centers.items()}
    for o in world:
        if o.name == "Chassis":
            pos[o] = np.zeros(3)
    if key in ("Z100FS", "Z99B"):
        ring = scene.objects["Tourelle_02"]
        for o in world:
            if ring in parents(o):
                pos[o] = pos[ring] + 0.89 * (centers[o] - centers[ring])
    for o in sorted(world, key=lambda t: len(list(parents(t)))):
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Matrix.Translation(pos[o] - (pos[o.parent] if o.parent else 0))
        if o.type != "MESH":
            continue
        p = project(o, points[o])
        if key.startswith(("Z100", "Z99")) and o.name in ("Tourelle_02_geometry", "Canon_02_geometry"):
            if key in ("Z100FS", "Z99B"):
                # Both cards use the same physical station, even though the
                # carrier roof heights differ.
                p = (points[o] - centers[o]) * 0.89 + pos[o]
        o.data.vertices.foreach_set("co", (p - pos[o]).astype("f").ravel())
        o.data.update()
    bpy.context.view_layer.update()
    print("FIT", key, round(sx, 4), round(sy, 4), round(sz, 4), round(M, 5))
