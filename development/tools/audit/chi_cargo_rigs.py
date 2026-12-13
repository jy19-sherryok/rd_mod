"""Blender background check of the new CHI ground fleet before packaging."""
from pathlib import Path
import sys

import bmesh
import bpy

WORK = Path(__file__).resolve().parents[2] / 'build/modeling/toolkit-workspace'
ATLAS = WORK / 'imports/shared/CHI/woodland.png'
MODELS = dict(MSLOG=3, EQ2102=3, MV3=3, SX2190=3, SX2300=4)
CARRIERS = dict(ZSL92B=3,ZSL92=3,Z89LOG=5,ZSD89=5,ZBD04A=6,ZBD86A=6,
                Z09CMD=4,Z09REC=4,Z10CMD=4,ZBL09=4,ZSL10=4,MSAPC=2,MSCMD=2,MSREC=2,
                Z100=6,Z96=6,Z96A=6,Z96B=6,Z99=6,Z99B=6,ZTL11=4,ZTD05=6,ZBD04=6,
                ZBD05=6,ZBD03=5,Z92FS=3,Z100FS=6,VN20=6,ZBD05A=6,PLZ05=6,PLZ05B=7,
                PLL09=4,PLZ89=6,PLZ07=6,
                AFT10=6,AFT09=2,AFT8=5,MSAT=2,HQ17A=3,PGZ09=6,HQ11=4,PLL05=3,
                PCL181=3,PCL161=2,PCL171=3,PPZ10=6,PCP001=2,PHL16=4,PHL03=4,
                PHL11=3,PHZ89=6,CJ100=5,CLAW=5,CH901=6,
                HQ9B=4,HQ9=4,HQ16A=3,HQ16B=3,HQ16FE=3,S300C=4,S400C=4,HQ17=6,
                HQ6A=3,HQ7B=3,PGZ04=6,HQ12=4,DF17=5,CJ1K=5,EWV=3)
DUAL = {'ZBL09','Z09REC','Z96','Z96A','Z96B','Z99','Z99B','Z100','Z100FS',
        'ZTL11','ZTD05','Z92FS','PLZ05','PLZ05B','PLL09','PLL05','PPZ10','CH901','PGZ04'}


def check_normals(key, obj):
    """Check each shell independently, including those hidden inside another part."""
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bm.normal_update()
        remaining = set(bm.faces)
        while remaining:
            first = remaining.pop()
            if all(e.is_boundary for e in first.edges):
                # The only open islands in vehicle_art are side markings.
                assert first.normal.y * first.calc_center_median().y > 0, (key, obj.name)
                continue
            faces = [first]
            origin = first.verts[0].co
            volume = 0
            for face in faces:
                for edge in face.edges:
                    assert edge.is_contiguous, (key, obj.name, edge.index)
                    for neighbour in edge.link_faces:
                        if neighbour in remaining:
                            remaining.remove(neighbour)
                            faces.append(neighbour)
                coords = [v.co - origin for v in face.verts]
                volume += sum(coords[0].dot(b.cross(c)) for b,c in zip(coords[1:],coords[2:]))
            assert volume > 0, (key, obj.name, first.index, volume)
    finally:
        bm.free()


def check(key, axles, atlas, source_only=False):
    source = WORK / 'imports/chi-ground' / key
    master = (source / 'cargo.fbx').read_bytes()
    assert b'woodland.png' in master and b'\x89PNG' not in master
    assert atlas in (source / 'bridge/cargo.fbx').read_bytes()
    bpy.ops.wm.open_mainfile(filepath=str(source / 'cargo.blend'), load_ui=False)
    image, = [img for img in bpy.data.images if img.source == 'FILE']
    assert not image.packed_file and Path(bpy.path.abspath(image.filepath)).samefile(ATLAS)
    raw = sum(len(f.vertices)-2 for o in bpy.data.objects if o.type == 'MESH'
              for f in o.data.polygons)
    if source_only:
        for obj in bpy.data.objects:
            if obj.type == 'MESH':
                check_normals(key, obj)
        print(f'PASS {key} {raw} triangles, source normals and external texture')
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dst = WORK / 'mods/ztz99a_chi/assets/meshes' / f'xju9_{key.lower()}_chi.fbx'
    bpy.ops.import_scene.fbx(filepath=str(dst))
    rig, = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    bones = rig.data.bones
    wheels = {f'{side}{i}' for side in 'DG' for i in range(1, axles+1)}
    expected = {'Chassis'}
    if key in CARRIERS and key not in ('Z89LOG','EWV'):
        for n in range(1,3 if key in DUAL else 2):
            rot, tilt, body = (f'{part}_0{n}' for part in ('Tourelle','Axe_Canon','Canon'))
            assert bones[rot].parent.name==('Chassis' if n==1 else 'Tourelle_01')
            assert bones[tilt].parent.name==rot and bones[body].parent.name==tilt
            expected.update([rot+'_geometry',body+'_geometry'])
    if key in ('HQ17','PGZ04','PGZ09'):
        assert bones['radar'].parent.name=='Tourelle_01'
        expected.add('radar_geometry')
    if key in ('HQ6A','HQ12'):
        slots=[b for b in bones if b.name.startswith('AA_')]
        assert len(slots)==(2 if key=='HQ6A' else 4)
        assert all(b.parent.name=='Canon_01' for b in slots)
    if axles>4 and key not in ('CJ100','DF17','CJ1K'):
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
    registered = MODELS | CARRIERS
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    source_only = args[:1] == ['--source-only']
    for key in (args[1:] if source_only else args) or registered:
        check(key, registered[key], atlas, source_only)
