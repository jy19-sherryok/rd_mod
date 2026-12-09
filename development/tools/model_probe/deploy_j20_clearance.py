"""Deploy only mesh/skeleton archives; preserve all verified unit data."""
from refinement_io import *

candidate = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
tree = json.loads((STAGE / 'mesh-file-tree.json').read_text())
mesh_name = r'pc\mesh\pack\gfxdescriptor\mesh_all.spk'
files, report = {}, {}
for rel, allowed in {
        '130278/131544/ZZ_1.dat': {mesh_name,
            r'pc\mesh\pack\gfxdescriptor\skeleton_all.spk',
            r'pc\mesh\pack\gfxdescriptor\skeleton_us.spk'},
        '116084/130278/ZZ_1.dat': {
            r'pc\mesh\pack\gfxdescriptor\skeleton_common.spk',
            r'pc\mesh\pack\gfxdescriptor\skeleton_ger.spk'}}.items():
    old, new = Edat(ACTIVE / rel), Edat(candidate / rel)
    assert set(old.entries) == set(new.entries)
    changed = {n for n in old.entries if old.get(n) != new.get(n)}
    assert changed == allowed, (rel, changed)
    report[rel] = dict(changed_members=sorted(changed), sha256=digest(candidate / rel))
    files[rel] = candidate / rel
    if mesh_name in allowed:
        a, b = old.get(mesh_name), new.get(mesh_name)
        bounds = []
        for path, (offset, index) in tree.items():
            if 'xju9_j20' not in path:
                continue
            # The saved file-tree audit records absolute SPK offsets.
            pa = pb = offset
            assert a[pa+40:pa+60] == b[pb+40:pb+60]
            assert struct.unpack_from('<H', a, pa+36)[0] == index
            assert struct.unpack_from('<H', b, pb+36)[0] == index
            ba, bb = struct.unpack_from('<6f', a, pa+8), struct.unpack_from('<6f', b, pb+8)
            assert all(abs(bb[i] - ba[i]) < 0.1 for i in (0, 1, 3, 4))
            assert all(abs(bb[i] - ba[i] - 250) < 0.1 for i in (2, 5)), (path, ba, bb)
            bounds.append(dict(path=path, before=ba, after=bb))
        assert len(bounds) == 3

        def materials(data):
            off, size = struct.unpack_from('<II', data, 76)
            raw = data[off:off+size]
            toc = struct.unpack_from('<Q', raw, 16)[0]
            return DB({n.rstrip(b'\0').decode(): raw[o:o+s]
                       for n, o, s in struct.iter_unpack('<8sQQ', raw[toc+8:])})

        ma, mb = materials(a), materials(b)
        assert len(ma.o) == len(mb.o)
        def normalize_source_name(value):
            if isinstance(value, str):
                return value.replace('j20-ground.fbm', 'j20.fbm')
            if isinstance(value, list):
                return [normalize_source_name(v) for v in value]
            if isinstance(value, dict):
                return {k: normalize_source_name(v) for k, v in value.items()}
            return value
        for oid in range(len(ma.o)):
            aa, ab = dict(ma.read(oid)), dict(mb.read(oid))
            if aa != ab:
                assert ma.cls(oid) == mb.cls(oid) == 'TMeshMaterial'
                assert 'j20' in aa['MaterialName'] and 'j20-ground' in ab['MaterialName']
                aa.pop('MaterialName'); ab.pop('MaterialName')
                assert aa == normalize_source_name(ab), (oid, aa, ab)
        report['geometry'] = dict(lod_bounds=bounds, material_semantics_preserved=True)

# All textures/proxy routes must match the currently verified version exactly.
for rel in ('130278/131544/ZZ_3b.dat', '48574/ZZ_1.dat'):
    assert digest(candidate / rel) == digest(ACTIVE / rel), rel
ndf_before = digest(ACTIVE / '131544/NDF_Win.dat')
if '--install' in sys.argv:
    install('14-j20-ground-clearance', files)
    # Toolkit enables its raw build as a second mod during Repack. Only the
    # existing combined entry contains the verified gameplay postprocessing.
    (GAME / 'mods/load_order.txt').write_text('ztz85iia_model_probe\n', encoding='utf8')
assert digest(ACTIVE / '131544/NDF_Win.dat') == ndf_before
report['verified_unit_data_unchanged'] = True
report['ndf_sha256'] = ndf_before
(STAGE / 'j20-clearance-deployment.json').write_text(json.dumps(report, indent=2))
print('Verified all three LODs raised by 250 game resource units; materials/textures and unit data preserved')
