"""Recalibrate the previously published airframes and gear from the pre-flight .blend files."""

from pathlib import Path
import sys, shutil
import bpy, bmesh
from math import sin, cos, tau
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).parent))
from flight_sources import art, out
from flight_defs import M
import prepare_showroom as sc

sc.OUT = art
source = out / "legacy"
source.mkdir(exist_ok=True)


def rebuild_intakes(obj):
    """Replace the four stacks of capped shells with continuous intake surfaces."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    # In the unscaled legacy file prepare_y20 appended 384 vertices per
    # engine, including the two lids, 16 overlapping slabs and spinner.
    centers = [
        (x, sign * y, z)
        for x, y, z in [(12.32, 6.36, 0.78), (9.79, 11.45, 0.55)]
        for sign in (-1, 1)
    ]
    old = list(bm.verts)[-384 * 4 :]
    for j, (x, y, z) in enumerate(centers):
        assert (
            old[j * 384].co / 1.2 - Vector((x - 0.075, y + 0.89, z))
        ).length < 0.0001
    assert len({f for v in old for f in v.link_faces}) == 4 * 692
    bmesh.ops.delete(bm, geom=old, context="VERTS")

    def face(a, b, c, ink, smooth=True):
        f = bm.faces.new((a, b, c))
        f.smooth = smooth
        for i, loop in enumerate(f.loops):
            loop[uv].uv = (
                (ink + 0.5) / 8 + 0.004 * cos(i * tau / 3),
                0.012 + 0.006 * sin(i * tau / 3),
            )

    for x, y, z in centers:
        # One connected skin per fan, with a swept, faceted blade annulus.
        # Its aft edge clears the forwardmost nacelle vertex at x + .013.
        prev = None
        for dx, r, twist, paint in [
            (-0.075, 0.89, 0, None),
            (0.075, 0.88, 0, 2),
            (0.09, 0.786, 0, 2),
            (0.055, 0.758, 0, 1),
            (0.049, 0.703, 0, 4),
            (0.053, 0.415, -0.10, (7, 4, 1)),
            (0.068, 0.168, -0.20, (7, 4, 1)),
            (0.09, 0.145, -0.20, 1),
            (0.19, 0.066, -0.20, 5),
        ]:
            ring = []
            for i in range(48):
                a = i * tau / 48 + twist
                ridge = 0.014 if isinstance(paint, tuple) and i % 3 == 1 else 0
                ring.append(
                    bm.verts.new(
                        Vector((x + dx + ridge, y + r * cos(a), z + r * sin(a))) * 1.2
                    )
                )
            if prev:
                for i in range(48):
                    j = (i + 1) % 48
                    blade = isinstance(paint, tuple)
                    ink = paint[i % 3] if blade else paint
                    face(prev[i], prev[j], ring[j], ink, not blade)
                    face(prev[i], ring[j], ring[i], ink, not blade)
            prev = ring
        hub = bm.verts.new(Vector((x + 0.207, y, z)) * 1.2)
        for i in range(48):
            face(prev[i], prev[(i + 1) % 48], hub, 5)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


for key, length, span in [
    ("Y20", 47, 45),
    ("GJ11AT", 11.65, 14),
    ("GJ11LB", 11.65, 14),
    ("WZ8", 13, 4.5),
]:
    if "--" in sys.argv and key not in sys.argv[sys.argv.index("--") + 1 :]:
        continue
    for name in (key, "LG" + key):
        if "--body-only" in sys.argv and name != key:
            continue
        path = source / (name + ".blend")
        if not path.exists():
            shutil.copy2(art / path.name, path)
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        obj = scene.objects["Chassis_geometry"]
        if name == "Y20":
            rebuild_intakes(obj)
        if name == key:
            points = [
                o.matrix_world @ v.co
                for o in scene.objects
                if o.type == "MESH"
                for v in o.data.vertices
            ]
            dx, dy = (
                max(p[j] for p in points) - min(p[j] for p in points) for j in (0, 1)
            )
            x, y = M * length / dx, M * span / dy
            factors = Vector((x, y, (x * y) ** 0.5))
            print(name, factors, flush=True)
        for ob in scene.objects:
            ob.location = Vector(v * s for v, s in zip(ob.location, factors))
            if ob.type == "MESH":
                ob.data.transform(Matrix.Diagonal((*factors, 1)))
                ob.data.update()
        if name != key:
            sc.floor = scene.objects["Train_Avant"].location.z
        tex = art / (name + "_paint.png")
        img = bpy.data.images.load(str(tex), check_existing=False)
        mat = obj.data.materials[0]
        next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE").image = img
        sc.publish(name, obj.data, obj, img, tex)
