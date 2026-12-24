"""Export one private armature per soldier, with an external master and embedded bridge."""

import bpy, sys
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
w = Path("development/build/modeling/toolkit-workspace")
bpy.ops.import_scene.fbx(filepath=str((w / "imports/Marine90.fbx").resolve()))
arm = bpy.data.objects["Armature"]
import numpy as np

for o in list(bpy.context.scene.objects):
    if o.type == "MESH":
        if "--base" in sys.argv:
            v = np.array([v.co for v in o.data.vertices])
            if len(v) == 6636:
                groups = np.zeros((len(v), 41))
                for p in o.data.vertices:
                    for g in p.groups:
                        i = arm.data.bones.find(o.vertex_groups[g.group].name)
                        assert i >= 0
                        groups[p.index, i] = g.weight
                np.savez(
                    w.parent / "people/local/base.npz",
                    v=v,
                    weights=groups,
                    f=np.array([p.vertices[:] for p in o.data.polygons]),
                    names=[b.name for b in arm.data.bones],
                )
        bpy.data.objects.remove(o, do_unlink=True)
art = w / "imports/wz8"


def export(k, v, f, uv, weights):
    mesh = bpy.data.meshes.new(k + "_geometry")
    mesh.from_pydata(v.tolist(), [], f.tolist())
    mesh.update()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=1.15)
    layer = mesh.uv_layers.new()
    layer.data.foreach_set("uv", uv.astype("f").ravel())
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    img = bpy.data.images.load(str((art / (k + "_paint.png")).resolve()))
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    m.node_tree.links.new(
        t.outputs["Color"],
        m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"],
    )
    mesh.materials.append(m)
    o = bpy.data.objects.new(k, mesh)
    bpy.context.collection.objects.link(o)
    o.parent = arm
    o.modifiers.new("Armature", "ARMATURE").object = arm
    for j, b in enumerate(arm.data.bones):
        gr = o.vertex_groups.new(name=b.name)
        for i in np.where(weights[:, j] > 0)[0]:
            gr.add([int(i)], float(weights[i, j]), "REPLACE")
    bpy.context.view_layer.objects.active = o
    mod = o.modifiers.new("field", "DECIMATE")
    mod.ratio = min(1.0 if k.startswith('BU') else 0.62, 7800 / len(f))
    bpy.ops.object.modifier_move_up(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.00001)
    bmesh.ops.delete(
        bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"
    )
    # A face is an open surface with eye sockets and a neck opening. Blender's
    # volume heuristic can invert it after decimation, depending on weapon budget.
    # Keep authored winding for the face atlas tile, including the eyeballs.
    layer = bm.loops.layers.uv.active
    # The BU atlas uses this tile for uniforms as well. Retain the imported
    # winding of its open garment panels instead of inverting them by volume.
    face = list(bm.faces) if k.startswith("BU") else [
        p
        for p in bm.faces
        if all(l[layer].uv.x < 0.25 and l[layer].uv.y > 0.5 for l in p.loops)
    ]
    original = {p: p.normal.copy() for p in face}
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    for p, normal in original.items():
        if p.normal.dot(normal) < 0:
            p.normal_flip()
    bm.normal_update()
    if k.startswith('BU'):
        # The new uniforms use full authored UVs. Identify the head by position.
        face = [p for p in bm.faces if p.calc_center_median().y > 3.34 and abs(p.calc_center_median().z) < 0.38]
    center = sum((p.calc_center_median() for p in face), face[0].normal * 0) / len(face)
    volume = sum(
        p.normal.dot(p.calc_center_median() - center) * p.calc_area() for p in face
    )
    assert volume > 0.01, (k, len(face), volume)
    print("FACE", k, len(face), round(volume, 5))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    for bridge in (0, 1):
        path = (art / "bridge" if bridge else art) / (k + ".fbx")
        bpy.ops.export_scene.fbx(
            filepath=str(path.resolve()),
            object_types={"MESH", "ARMATURE"},
            axis_forward="-Z",
            axis_up="Y",
            apply_unit_scale=True,
            add_leaf_bones=False,
            bake_anim=False,
            path_mode="COPY" if bridge else "RELATIVE",
            embed_textures=bool(bridge),
        )
    bpy.data.objects.remove(o, do_unlink=True)


out = Path("development/build/modeling/people/local")
for k in sys.argv[sys.argv.index("--") + 1 :]:
    if k == "--base":
        continue
    z = np.load(out / (k + ".npz"))
    export(k, z["v"], z["f"], z["uv"], z["weights"])
