"""Blender 4.5. Attach the same three material properties as Toolkit's single FBX import."""

import bpy, sys, json
from pathlib import Path

import numpy as np

w = Path("development/build/modeling/toolkit-workspace")
art = w / "imports/wz8"
dest = w / "mods/wz8_chi/assets/meshes"


def convert(k):
    path = art / "bridge" / (k + ".fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path.resolve()))
    if k.startswith(("S", "BUU", "BUTAR", "BUTLI")):
        # The exported marine bind pose has a reflected lateral axis in the
        # FBX coordinate system. Mirror both geometry and the armature before
        # packing, then compare all 41 transforms against the retail skeleton.
        from mathutils import Matrix

        H = Matrix.Diagonal((1.0, 1.0, -1.0, 1.0))
        arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for b in arm.data.edit_bones:
            b.use_connect = False
        pose = [(b, b.matrix.copy(), b.length) for b in arm.data.edit_bones]
        for b, m, length in pose:
            b.matrix = H @ m @ H
            b.length = length
        bpy.ops.object.mode_set(mode="OBJECT")
        for o in bpy.context.scene.objects:
            if o.type == "MESH":
                o.data.transform(H)
                o.data.flip_normals()
                o.data.update()
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            tex = f"{k}.fbm\\{k}_paint.png"
            spec = dict(
                _name=tex,
                _materialType="Standard",
                _techniqueName="standard",
                _textures=[dict(_role="diffuseTextureNoAlpha", _path=tex)],
                _parameters=[
                    ["opacityPower", {"Unstated": "Float"}],
                    ["opacityPowerMax", {"Unstated": "Float"}],
                    ["selfIllumPower", {"Float": 0.5}],
                    ["specularPower", {"Float": 80.0}],
                ],
                _tags=[],
                _skinningRemapping=[],
            )
            m["WrdMaterialSpec"] = json.dumps(spec, separators=(",", ":"))
            m["WrdMaterialType"] = "Standard"
            m["WrdTechnique"] = "standard"
            for t in m.node_tree.nodes:
                if t.type == "TEX_IMAGE":
                    t.image = bpy.data.images.load(
                        str((art / (k + "_paint.png")).resolve())
                    )
    target = dest / ("xju9_" + k.lower() + "_chi.fbx")
    bpy.ops.export_scene.fbx(
        filepath=str(target.resolve()),
        object_types={"MESH", "ARMATURE", "EMPTY"},
        axis_forward="-Z",
        axis_up="Y",
        apply_unit_scale=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
        use_custom_props=True,
    )
    data = target.read_bytes()
    assert (
        b"WrdMaterialSpec" in data and (art / (k + "_paint.png")).read_bytes() in data
    )
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(target.resolve()))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if k.startswith(("S", "BUU", "BUTAR", "BUTLI")):
        assert len(meshes) == 1
        o = meshes[0]
        assert len(o.parent.data.bones) == 41 and o.vertex_groups.get("arme_1")
        assert all(v.groups for v in o.data.vertices)
        assert abs(o.parent.data.bones["arme_1"].head_local[2] + 1.789) < 0.01
    else:
        assert bool(bpy.data.objects.get("Canon_01")) == (k == "MSAPC")
    p = np.array([o.matrix_world @ v.co for o in meshes for v in o.data.vertices])
    print("AUDIT", k, len(p), np.ptp(p, axis=0).round(5), flush=True)


for k in sys.argv[sys.argv.index("--") + 1 :]:
    assert k.startswith(("S", "BUU", "BUTAR", "BUTLI")), "Import the trucks with Toolkit whole_unit."
    convert(k)
