"""Blender background check of the five supply trucks before packaging."""
from pathlib import Path

import bpy

WORK = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace'
ATLAS = WORK / 'imports/shared/CHI/woodland.png'
MODELS = dict(MSLOG=3, EQ2102=3, MV3=3, SX2190=3, SX2300=4)


def check(key, axles, atlas):
    source = WORK / 'imports/chi-ground' / key
    master = (source / 'cargo.fbx').read_bytes()
    assert b'woodland.png' in master and b'\x89PNG' not in master
    assert atlas in (source / 'bridge/cargo.fbx').read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(source / 'cargo.blend'), load_ui=False)
    image, = [img for img in bpy.data.images if img.source == 'FILE']
    assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(ATLAS)
    raw = sum(len(f.vertices)-2 for o in bpy.data.objects if o.type == 'MESH'
              for f in o.data.polygons)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dst = WORK / 'mods/ztz99a_chi/assets/meshes' / f'xju9_{key.lower()}_chi.fbx'
    bpy.ops.import_scene.fbx(filepath=str(dst))
    rig, = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    bones = rig.data.bones
    wheels = {f'{side}{i}' for side in 'DG' for i in range(1, axles+1)}
    expected = {'Chassis'}
    for suffix in wheels:
        parent = 'Roue_Elev_' + suffix
        pivot = 'Roue_' + suffix
        geo = pivot + '_geometry'
        assert bones[parent].parent.name == 'Chassis'
        assert bones[pivot].parent.name == parent and bones[geo].parent.name == pivot
        expected.add(geo)
    total = 0
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        assert obj.find_armature() == rig
        group, = obj.vertex_groups
        expected.remove(group.name)
        assert len(obj.data.vertices) and obj.data.uv_layers.active
        for vertex in obj.data.vertices:
            weight, = vertex.groups
            assert weight.group == group.index and weight.weight > .999
        total += sum(len(f.vertices)-2 for f in obj.data.polygons)
    assert not expected and total == raw, (key, expected, total, raw)
    print(f'PASS {key} {total} triangles {len(wheels)} wheel groups')


if __name__ == '__main__':
    atlas = ATLAS.read_bytes()
    for key, axles in MODELS.items():
        check(key, axles, atlas)
