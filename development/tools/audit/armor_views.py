"""Render exported vehicles in Blender. Use -b --factory-startup -P armor_views.py."""

import sys
import bpy
from mathutils import Vector
from pathlib import Path

keys = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else ["Z99A", "Z99B"]
d = Path(__file__).resolve().parents[2] / "build/modeling/armor" / ("zip99" if keys[0].startswith("Z99") else "three")
d.mkdir(parents=True, exist_ok=True)
art = d.parents[1] / "toolkit-workspace/imports/wz8"
views = [
    (1, 0, 0),
    (-1, 0, 0),
    (0, -1, 0),
    (0, 1, 0),
    (0, 0, 1),
    (0, 0, -1),
    (1, -1, 0.4),
    (1, 1, 0.22),
    (-1, -1, 0.38),
    (-1, 1, 0.5),
    (1, -0.4, -0.13),
    (1, 0.6, 0.96),
    (0.5, -1, 0.1),
    (-0.3, 1, 0.05),
]
for k in keys:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(art / (k + ".fbx")))
    scene = bpy.context.scene
    cam = bpy.data.cameras.new("Preview")
    o = bpy.data.objects.new("Preview", cam)
    scene.collection.objects.link(o)
    scene.camera = o
    cam.type = "ORTHO"
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.color_type = "TEXTURE"
    sh.show_backface_culling = True
    sh.studio_light = "paint.sl"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    scene.render.resolution_x, scene.render.resolution_y = 972, 480
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    for i, pos in enumerate(views):
        cam.ortho_scale = 0.27 if i not in [0, 1, 10] else 0.203
        target = Vector((0.017 if i not in (0, 1, 10) else 0, 0, 0.044 if i not in (4, 5) else 0))
        o.location = Vector(pos) * 2 + target
        o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(d / f"{k}-{i:02d}.png")
        bpy.ops.render.render(write_still=True)
