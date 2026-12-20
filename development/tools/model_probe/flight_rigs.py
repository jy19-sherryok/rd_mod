"""Blender fixed-wing conversion. Run after flight_sources, flight_scan and flight_art."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import bpy, bmesh
import numpy as np
from mathutils import Vector
from flight_defs import M, PLANES, fixed_socket
from flight_sources import art, out
import prepare_showroom as sc
from ztz99 import shape

sc.OUT = art


def node(name, parent=None, pos=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location = Vector(pos) * M
    bpy.context.view_layer.update()
    return o


def repair_print(v, t):
    """Cancel opposite STL facets and retriangulate the folded J-20A crown."""
    from mathutils.geometry import delaunay_2d_cdt

    xyz, first, inv = np.unique(v.reshape(-1, 3), axis=0, return_index=True, return_inverse=True)
    f = inv.reshape(-1, 3)
    # The STL includes coincident front/back pairs and triples. Removing just
    # one triangle per pair leaves isolated, sometimes inward-facing shards.
    _, index, count = np.unique(np.sort(f, axis=1), axis=0, return_inverse=True, return_counts=True)
    index = index.ravel()
    winding = (f > np.roll(f, -1, axis=1)).sum(1) * 2 - 3
    balance = np.bincount(index, winding)
    keep = np.flatnonzero((count[index] % 2 == 1) & (winding == balance[index]))
    ids = np.sort(keep[np.unique(index[keep], return_index=True)[1]])
    x, y, z = v[ids].mean(1).T
    patch = (x > 4) & (x < 7.45) & (abs(y) < .59) & (z > .46)
    nodes, local = np.unique(f[ids[patch]], return_inverse=True)
    tri = local.reshape(-1, 3)
    edges = np.vstack([tri[:, [i, (i + 1) % 3]] for i in range(3)])
    edges, times = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    rim = edges[times % 2 == 1]
    assert np.all(np.unique(rim, return_counts=True)[1] == 2)
    points = [Vector(p) for p in xyz[nodes, :2]]
    _, _, faces, sources, _, _ = delaunay_2d_cdt(points, rim.tolist(), [], 1, 1e-7)
    assert faces and all(len(a) == 1 for a in sources)
    mapped = np.array(sources).ravel()[np.array(faces)]
    check = np.vstack([mapped[:, [i, (i + 1) % 3]] for i in range(3)])
    check, times = np.unique(np.sort(check, axis=1), axis=0, return_counts=True)
    assert np.array_equal(check[times == 1], rim) and times.max() == 2
    new = nodes[mapped]
    a, b, c = xyz[new].transpose(1, 0, 2)
    assert (np.cross(b - a, c - a)[:, 2] > 0).all()
    other = ids[~patch]
    return np.vstack((v[other], xyz[new])), np.vstack((t[other], t.reshape(-1, 2)[first[new]]))


def split(parent, v, t, n=4600, continuous=None):
    # Simplify a connected surface before slicing the vertex buffers so
    # adjacent panels cannot drift apart at LOD boundaries.
    _, ix = np.unique(v.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    f = ix.reshape(-1, 3)
    a = np.sort(f, axis=1)
    ids = np.unique(a, axis=0, return_index=True)[1]
    ids = np.sort(ids[np.all(np.diff(a[ids], axis=1) > 0, axis=1)])
    print(parent.name, "welded", len(v) - len(ids), flush=True)
    normals = None
    if len(ids) > 52000:
        o = node("Simplify")
        shape(o, v[ids], t[ids], 52000)
        obj = bpy.data.objects["Simplify_geometry"]
        m = obj.data
        tri = np.array([p.vertices[:] for p in m.polygons])
        v = np.array([p.co[:] for p in m.vertices])[tri]
        t = np.array([l.uv[:] for l in m.uv_layers.active.data]).reshape(-1, 3, 2)
        if continuous:
            normals = np.array([c.vector[:] for c in m.corner_normals]).reshape(-1, 3, 3)
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.objects.remove(o, do_unlink=True)
        ids = np.arange(len(v))
    # Keep neighbouring faces together for accurate normal interpolation.
    ids = ids[v[ids, :, 0].mean(1).argsort()]
    for j, b in enumerate(np.array_split(ids, int(np.ceil(len(ids) / n)))):
        part = parent if not j else node(parent.name + "Part" + str(j), parent)
        shape(part, v[b], t[b], n)
        if normals is not None:
            mesh = bpy.data.objects[part.name + "_geometry"].data
            points = np.asarray([p.co[:] for p in mesh.vertices])
            actual = points[np.array([p.vertices[:] for p in mesh.polygons])]
            assert np.allclose(actual, v[b], atol=2e-6)
            mesh.normals_split_custom_set(normals[b].reshape(-1, 3).tolist())
            mesh.update()
    if continuous:
        np.savez(out / (continuous + "-skin.npz"), v=v[ids]/M, t=t[ids])


def pieces(k, base):
    from prepare_showroom import slab, tube, shell
    from math import sin, cos, pi

    def box(x, y, z, sx, sy, sz, c):
        slab(
            [
                (x + sx * a, y + sy * b, z)
                for a, b in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
            ],
            (0, 0, sz),
            c,
        )

    def oval(x, y, z, rx, ry, rz, c):
        shell(
            [
                [
                    (
                        x + rx * cos(a * pi / 12),
                        y + ry * sin(a * pi / 12) * cos(i * pi / 12),
                        z + rz * sin(a * pi / 12) * sin(i * pi / 12),
                    )
                    for i in range(24)
                ]
                for a in range(1, 12)
            ],
            c,
        )

    def stations(n, points):
        for i, (x, y, z, h) in enumerate(points):
            for j, s in enumerate((1, -1)):
                node(f"AA_{n}_{2 * i + j + 1}", base, (x, y * s, z))
                if h:
                    box(
                        x - 0.15,
                        y * s,
                        z + 0.10,
                        1.68 if k != "FWL1" else 0.95,
                        0.097,
                        h,
                        8,
                    )

    def fixed(kind, x, y, z, dy=0):
        for j, s in enumerate((1, -1) if y else (1,)):
            node(fixed_socket(k, kind, j), base, (x, s * y, z))
            if dy:
                box(x, y * s, z + 0.17, 1.42, 0.124, dy, 6)

    s = PLANES[k][0]
    if s in ("F11", "F15", "F16"):
        ew = k.endswith("D")
        if ew:
            fixed("XEL", -5.71, 7.32, -0.08)
            fixed("XEW", -2.73, 3.08, -0.7, 0.65)
            stations(1, [(-4.5, 6.08, -0.46, 0.45)])
            for side in (1, -1):
                oval(-6.4, side * 2.16, 2.38, 0.51, 0.149, 0.13, 7)
        else:
            stations(1, [(-5.66, 7.28, -0.27, 0.26)])
        stations(
            2,
            [
                (-3.76, 4.53, -0.61, 0.64),
                (-2.85, 3.41 if not ew else 3.92, -0.68, 0.69),
            ],
        )
        if s == "F15" and k == "F15B":
            tube((10.48, 0, 0), (11.1, 0, 0), 0.026, 7)
    elif s == "F10":
        stations(1, [(-4.26, 4.6, -0.79, 0.38)])
        stations(2, [(-3.65, 3.34, -0.96, 0.62), (-2.53, 2.13, -1.05, 0.64)])
        fixed("XFT", -1.4, 0, -1.39, 0.92)
    elif s == "FWL":
        stations(1, [(-0.5, 1.51, -0.65, 0.41), (-0.54, 2.55, -0.66, 0.41)])
    elif s == "FH6":
        # Six native shoes are already in $body. Measure their lower edges
        # in the exported frame. Only the middle shoe needs twin ejectors.
        stations(
            1,
            [
                (3.026, 2.716, -2.272, 0),
                (0.440, 6.483, -2.418, 0),
                (-1.826, 9.934, -2.251, 0),
                (0.440, 7.203, -2.418, 0),
            ],
        )
        for sign in (-1, 1):
            for x in (-0.16, 1.04):
                box(x, sign * 6.843, -2.199, .18, .85, .125, 8)
                for y in (6.483, 7.203):
                    box(x, sign * y, -2.261, .21, .096, .072, 6)
        if k == "FH6J":
            fixed("XEL", -6.24, 16.49, -1.39)
            oval(-1.5, 0, 0.16, 1.35, 0.78, 0.43, 7)
            oval(14.3, 0, -2.06, 0.45, 0.38, 0.36, 1)
    elif s != "FKJ":
        stations(1, [(1.31, 1.23, -0.65, 0)])
        stations(
            2,
            [
                (-1.7, 3.22, -0.59, 0) if k == "F35N" else (0.45, 0.37, -0.7, 0),
                (0.45, 0.67, -0.68, 0),
                (0.41, 0.96, -0.66, 0),
            ],
        )
        if k == "F50":
            # Restore the four missing trailing elevons and nozzle lips of the print kit.
            for sign in (-1, 1):
                for a, b, front, back, end, tip in [
                    (2.49, 5.29, -7.39, -5.95, -9.72, -8.33),
                    (5.32, 8.44, -5.95, -7.46, -8.33, -10.20),
                ]:
                    slab(
                        [
                            (x, sign * y, 0.059)
                            for x, y in [(front, a), (back, b), (tip, b), (end, a)]
                        ],
                        (0, 0, 0.146),
                        6,
                    )
                box(-9.08, sign * 1.38, -0.4, 1.66, 1.23, 0.58, 2)
                box(-9.92, sign * 1.38, -0.34, 0.07, 1.13, 0.37, 1)
        if k == "F35N":
            for sign in (-1, 1):
                tube((-7.88, 0, -0.88), (-5.8, 0.22 * sign, -0.35), 0.042, 2)
                tube(
                    (-3.41, sign * 4.21, -0.032), (-0.69, sign * 4.21, -0.032), 0.047, 7
                )

    if sc.v:
        data = bpy.data.meshes.new("Fittings")
        data.from_pydata(sc.v, [], sc.faces)
        uv = data.uv_layers.new()
        for face, c in zip(data.polygons, sc.inks):
            for j, i in enumerate(face.loop_indices):
                a = 2 * pi * j / len(face.vertices)
                uv.data[i].uv = (
                    (c + 0.5) / 12 + 0.007 * cos(a),
                    0.033 + 0.009 * sin(a),
                )
        b = bmesh.new()
        b.from_mesh(data)
        bmesh.ops.recalc_face_normals(b, faces=list(b.faces))
        bmesh.ops.triangulate(b, faces=list(b.faces))
        b.to_mesh(data)
        b.free()
        for p in data.vertices:
            p.co *= M
        o = bpy.data.objects.new("Fittings_geometry", data)
        bpy.context.scene.collection.objects.link(o)
        o.parent = node("Fittings", base)
        sc.v.clear()
        sc.inks.clear()
        sc.faces.clear()


def build(k):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    d = np.load(out / (k + "-air.npz"))
    if k == "APRON":
        base = node("Chassis")
        split(base, (d["v"] - [0, 0, 2.6]) * M, d["t"], 2500)
        return publish(k, scene, base)
    v, t, prop = d["v"] * M, d["t"], d["prop"]
    if k == "F20A":
        v, t = repair_print(d["v"], t)
        v *= M
        prop = np.zeros(len(v), dtype=bool)
    s, length, span = PLANES[k]
    base = node("Chassis")
    x = -length * 0.38
    o = 1.09 if s != "F10" else 0
    if s == "FH6":
        o = 2.72
        x = -4.5
    if s == "FKJ":
        o = 6
        x = -0.4
    a = node("Canon_01", node("Axe_Canon_01", node("Tourelle_01", base)))
    node("Fx_Tourelle1_Tir_01", a, (length * 0.226, -0.72, 0.16))
    node("Fx_Tourelle2_Tir_01", base)
    for name, p in [
        ("Cockpit", (0.32 * length, 0, 1)),
        ("Fx_Reacteur", (x, -o, 0)),
        ("Fx_Reacteur_02", (x, o, 0)),
        ("Fx_Leurre", (x, 0, -0.26)),
        ("Fx_Vortex_D", (-0.23 * length, -0.49 * span, 0)),
        ("Fx_Vortex_G", (-0.23 * length, 0.49 * span, 0)),
        ("Fx_Stress_01", (1, 1, 0.54)),
        ("Fx_Stress_02", (-2, -1, 0.54)),
    ]:
        node(name, base, p)
    split(base, v[~prop], t[~prop], continuous=k if k in ("F35A", "F35N") else None)
    if prop.any():
        from math import pi
        from mathutils import Matrix

        # Three blades do not have a centrally symmetric bounding box.
        # Fit the axis to the spinner rings, leaving the rest pose intact.
        samples = v[prop].reshape(-1, 3)
        aft, fore = samples[:, 0].min(), samples[:, 0].max()
        rings = samples[samples[:, 0] < aft + .5 * (fore - aft)]
        center = rings.astype(float).mean(0)
        center[0] = (aft + fore) * .5
        assert np.linalg.norm(center[1:] - samples.astype(float).mean(0)[1:]) < .0002 * M
        print("Prop axis (m)", center / M)
        parent = node("Shaft1", base, center / M)
        parent.rotation_euler[1] = pi / 2
        pivot = node("Prop1", parent)
        shape(
            pivot,
            (v[prop] - center) @ np.array(Matrix.Rotation(pi / 2, 3, "Y")) + center,
            t[prop],
            4100,
        )
    pieces(k, base)
    publish(k, scene, a)


def publish(k, scene, a):
    atlas = art / (k + "_paint.png")
    image = bpy.data.images.load(str(atlas))
    mat = bpy.data.materials.new("RD_Private_" + k)
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    mat.node_tree.links.new(
        tex.outputs["Color"],
        mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"],
    )
    for ob in scene.objects:
        if ob.type == "MESH":
            ob.data.materials.append(mat)
            assert len(ob.data.polygons)
    if len([o for o in scene.objects if o.type == "MESH"]) == 1:
        bpy.ops.mesh.primitive_cube_add(size=0.008)
        obj = bpy.context.object
        obj.parent = a
        obj.data.materials.append(mat)
        obj.name = "Canon_01_geometry"
    obj = scene.objects["Chassis_geometry"]
    sc.publish(k, obj.data, obj, image, atlas)


for k in sys.argv[sys.argv.index("--") + 1 :] or PLANES:
    build(k)
