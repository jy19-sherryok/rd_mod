"""Blender inspection, six orthographic and eight oblique angles with separate undercarriage."""

import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_probe"))
from flight_defs import PLANES, STORES, M
from flight_sources import art, out

legacy = {"GJ11AT": 14, "GJ11LB": 14, "WZ8": 13, "Y20": 47}
views = [
    (1, 0, 0),
    (-1, 0, 0),
    (0, -1, 0),
    (0, 1, 0),
    (0, 0, 1),
    (0, 0, -1),
    (1, -1, 0.52),
    (1, 1, 0.22),
    (-1, -1, 0.38),
    (-1, 1, 0.5),
    (1, -0.4, -0.31),
    (1, 0.6, 0.96),
    (0.5, -1, 0.1),
    (-0.3, 1, 0.05),
]
for k in sys.argv[sys.argv.index("--") + 1 :] or [*PLANES, *STORES, *legacy]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for name in [k] + (["LG" + k] if k in PLANES or k in legacy else []):
        prev = set(scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(art / (name + ".fbx")))
        tri = []
        for ob in set(scene.objects) - prev:
            if ob.type != "MESH":
                continue
            v = np.array([ob.matrix_world @ p.co for p in ob.data.vertices])
            ob.data.calc_loop_triangles()
            f = np.array([p.vertices[:] for p in ob.data.loop_triangles])
            tri.append(v[f] * 100 / M)
        v = np.vstack(tri)
        np.save(out / (name + "-tri.npy"), v)
        print(name, len(v), v.min((0, 1)).round(3), v.max((0, 1)).round(3), flush=True)
    cam = bpy.data.cameras.new("Study")
    obj = bpy.data.objects.new("Study", cam)
    scene.collection.objects.link(obj)
    scene.camera = obj
    cam.type = "ORTHO"
    cam.clip_start = 0.001
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.color_type = "TEXTURE"
    sh.show_backface_culling = True
    sh.studio_light = "paint.sl"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    scene.render.resolution_x, scene.render.resolution_y = 760, 556
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    for j, pos in enumerate(views):
        size = (
            max(PLANES[k][1:])
            if k in PLANES
            else legacy[k]
            if k in legacy
            else STORES[k][0]
        )
        cam.ortho_scale = size * M / 100 * (1.54 if j in (4, 5, 11) else 1.21)
        obj.location = Vector(pos) * 3
        obj.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / f"{k}-{j:02d}.png")
        bpy.ops.render.render(write_still=True)
