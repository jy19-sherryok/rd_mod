"""Blender background check of the new CHI ground fleet before packaging."""
from pathlib import Path

import bpy

WORK = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace'
ATLAS = WORK / 'imports/shared/CHI/woodland.png'
MODELS = dict(MSLOG=3, EQ2102=3, MV3=3, SX2190=3, SX2300=4)
CARRIERS = dict(ZSL92B=3,ZSL92=3,Z89LOG=5,ZSD89=5,ZBD04A=6,ZBD86A=6,
                Z09CMD=4,Z09REC=4,Z10CMD=4,ZBL09=4,ZSL10=4,MSAPC=2,MSCMD=2,MSREC=2,
                Z100=6,Z96=6,Z96A=6,Z96B=6,Z99=6,Z99B=6,ZTL11=4,ZTD05=6,ZBD04=6,
                ZBD05=6,ZBD03=5,Z92FS=3,Z100FS=6,VN20=6,ZBD05A=6,PLZ05=6,PLZ05B=7,
                PLL09=4,PLZ89=6,PLZ07=6)
DUAL = {'ZBL09','Z09REC','Z96','Z96A','Z96B','Z99','Z99B','Z100','Z100FS',
        'ZTL11','ZTD05','Z92FS','PLZ05','PLZ05B','PLL09'}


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
    if key in CARRIERS and key!='Z89LOG':
        for n in range(1,3 if key in DUAL else 2):
            rot, tilt, body = (f'{part}_0{n}' for part in ('Tourelle','Axe_Canon','Canon'))
            assert bones[rot].parent.name==('Chassis' if n==1 else 'Tourelle_01')
            assert bones[tilt].parent.name==rot and bones[body].parent.name==tilt
            expected.update([rot+'_geometry',body+'_geometry'])
    if axles>4:
        expected.update(['chenille_g','chenille_d'])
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
    for key, axles in (MODELS|CARRIERS).items():
        check(key, axles, atlas)
