"""Recalibrate the previously published airframes and gear from the pre-flight .blend files."""

from pathlib import Path
import sys, shutil
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).parent))
from flight_sources import art, out
from flight_defs import M
import prepare_showroom as sc

sc.OUT = art
source = out / "legacy"
source.mkdir(exist_ok=True)
for key, length, span in [
    ("Y20", 47, 45),
    ("GJ11AT", 11.65, 14),
    ("GJ11LB", 11.65, 14),
    ("WZ8", 13, 4.5),
]:
    for name in (key, "LG" + key):
        path = source / (name + ".blend")
        if not path.exists():
            shutil.copy2(art / path.name, path)
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        obj = scene.objects["Chassis_geometry"]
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
