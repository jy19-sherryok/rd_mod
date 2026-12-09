"""Verify and stage the combined 852A / ZTZ-99A installation on this PC."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

os.environ['WGRD_GAME_DIR'] = str(Path('development/build/source-game').resolve())
sys.path[:0] = ['development/tools/controller', 'development/tools/audit']
from formats import Edat, dictionary, extend_dictionary, unpack_ndf
from reader import DB
from scenario import edit_objects


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_closed():
    status = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'],
                            capture_output=True, text=True, check=True)
    if 'wargame3.exe' in status.stdout.casefold():
        raise RuntimeError('WarGame3.exe is running')


def read_db(data):
    raw, parts = unpack_ndf(data)
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


def appearance(database, unit):
    model = database.read(dict(unit['Modules'])['ApparenceModel']['ref'])
    depiction = database.read(model['Depiction']['ref'])
    return database.read(depiction['DepictionTemplate']['ref'])


def mesh_paths(database, unit):
    return {database.read(database.read(depiction['ref'])['MeshDescriptor']['ref'])['FileName']
            for depiction in appearance(database, unit)['DepictionAlternatives']}


stage = Path('development/build/modeling/ztz99a')
snapshot = stage / 'deploy'
candidate = Path('development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist')
game = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
active = 'mods/ztz85iia_model_probe/'
manifest_before = json.loads((snapshot / 'before.json').read_text())
profile = Path('controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml')
profile_before = (snapshot / profile.name).read_bytes()

check_closed()
assert profile.read_bytes() == profile_before
for rel, expected in manifest_before.items():
    assert digest(game / rel) == expected, rel

ndf_path = '131544/NDF_Win.dat'
archive = Edat(candidate / ndf_path)
member = r'pc\ndf\patchable\gfx\everything.ndfbin'
raw = archive.get(member)
combined = read_db(raw)
previous = read_db(Edat(snapshot / 'before' / (active + ndf_path)).get(member))
point_settings = json.loads(Path('development/mod/combat_changes.json').read_text(encoding='utf8'))['national_deck_points']
keys = [(42405, 'Salves'), (54394, 'MountedWeaponDescriptorList')]
changes = []
for oid, field in keys:
    before = combined.read(oid)[field]
    after = previous.read(oid)[field]
    assert len(before) == len(after) + (field == 'MountedWeaponDescriptorList')
    if field == 'MountedWeaponDescriptorList':
        assert before[:-1] == after and before[-1] == {'ref': 126031}
    else:
        assert before[3] == 8 and after[3] == -1 and before[:3] == after[:3] and before[4:] == after[4:]
    changes.append(dict(unit_id=20067, object=oid, fields={field: dict(before=before, after=after)}))

audit = []
patched = edit_objects(raw, dict(objects=changes, national_deck_points=point_settings), audit)
verified = read_db(patched)
assert all(verified.read(i)[field] == previous.read(i)[field] for i, field in keys)
assert verified.read(19983) == previous.read(19983)
assert mesh_paths(verified, verified.read(20066)) == mesh_paths(previous, previous.read(20066))
matched = [(i, verified.read(i)) for i in range(126032, len(verified.o)) if verified.cls(i) == 'TUniteAuSolDescriptor'
           and verified.read(i).get('ClassNameForDebug') == 'Unit_XJU9_ZTZ_99A_CHI']
assert len(matched) == 1
unit_id, unit = matched[0]
original = verified.read(19983)
assert unit['MotherCountry'] == 'CHI' and unit['AliasName'] == 'ZTZ-99A'
assert unit['DescriptorId'] != original['DescriptorId']
assert unit['UpgradeRequire'] == {'ref': 20066}
for field in ('ProductionPrice', 'MaxDeployableAmount', 'ProductionYear', 'MaxPacks', 'VitesseCombat',
              'Factory', 'UnitMovingType', 'IsPrototype'):
    assert unit[field] == original[field], field
model_paths = mesh_paths(verified, unit)
assert len(model_paths) == 3 and all('ZTZ_99A' in name.upper() for name in model_paths)
icon = verified.read(unit['TextureForInterface']['ref'])['FileName']
assert icon.endswith('/T90S_ZTZ99A_CHI.png'), icon
assert {'ref': unit_id} in verified.read(18632)['PlayableUnits']
assert {'ref': unit_id} in dict(verified.read(122358)['PactUnitIds']).values()
deck_manager = verified.read(121517)
assert all(deck_manager['DefaultActivationPoints'] + verified.read(obj['ref'])['ActivationPoints'] == 100
           for _, obj in deck_manager['ModifiersForCountry'])
combined_ndf = stage / 'ztz99a-combined-NDF_Win.dat'
archive.write(combined_ndf, {member: patched})
assert Edat(combined_ndf).get(member) == patched

loc_path = '130278/131544/ZZ_Win.dat'
original_localisation = Edat(snapshot / 'before/Data/WarGame/PC' / loc_path)
candidate_localisation = Edat(candidate / loc_path)
token = bytes.fromhex(unit['NameInMenuToken'])
new_texts = {}
for member_name in original_localisation.entries:
    if not member_name.endswith(r'\localisation\unites.dic'):
        continue
    base_bytes = original_localisation.get(member_name)
    label = dictionary(candidate_localisation.get(member_name))[token]
    assert label.decode('utf-16-le') == 'ZTZ-99A' and token not in dictionary(base_bytes)
    new_texts[member_name] = extend_dictionary(base_bytes, {token: label}, {})
assert len(new_texts) == 12
localisation = stage / 'ztz99a-combined-ZZ_Win.dat'
original_localisation.write(localisation, new_texts)
localisation_back = Edat(localisation)
for member_name in localisation_back.entries:
    expected = new_texts[member_name] if member_name in new_texts else original_localisation.get(member_name)
    assert localisation_back.get(member_name) == expected

staged = {
    ndf_path: combined_ndf,
    loc_path: localisation,
    '116084/130278/ZZ_4.dat': stage / 'ztz99a-ZZ_4.dat',
}
metadata = json.loads((snapshot / 'before' / active / 'mod.json').read_text())
candidate_packs = json.loads((candidate / 'mod.json').read_text())['packs']
for pack in candidate_packs:
    if pack not in staged:
        assert pack in metadata['packs'], pack
        staged[pack] = candidate / pack
for pack in staged:
    if pack not in metadata['packs']:
        metadata['packs'].append(pack)
metadata_file = stage / 'ztz99a-combined-mod.json'
metadata_file.write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf8')
staged['mod.json'] = metadata_file

for rel, expected_skeletons in {
    '116084/130278/ZZ_1.dat': ('skeleton_common.spk', 'skeleton_ger.spk'),
    '130278/131544/ZZ_1.dat': ('skeleton_all.spk', 'skeleton_us.spk'),
}.items():
    pack = Edat(staged[rel])
    for skeleton in expected_skeletons:
        data = pack.get('pc\\mesh\\pack\\gfxdescriptor\\' + skeleton).lower()
        assert b'zz_type_85_iia_chi' in data and b'ztz_99a_chi' in data, skeleton

installed = {active + rel: digest(source) for rel, source in staged.items()}
summary = dict(unit_id=unit_id, internal_name=unit['ClassNameForDebug'], mesh_paths=sorted(model_paths),
               icon=icon, chinese_price=unit['ProductionPrice'][0], national_decks=100, files=installed)
(snapshot / 'candidate.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
print(json.dumps(summary, indent=2))
if '--install' not in sys.argv:
    raise SystemExit(0)

registration = ET.fromstring(profile_before)
for rel, sha in installed.items():
    match = registration.find(f"check[@path='{rel}']")
    if match is None:
        if (game / rel).exists():
            raise FileExistsError(game / rel)
        ET.SubElement(registration, 'check', path=rel, sha256=sha)
    else:
        assert match.get('sha256') == manifest_before[rel], rel
        match.set('sha256', sha)
ET.indent(registration)
registration_file = stage / 'ztz99a-model-loader.xml'
ET.ElementTree(registration).write(registration_file, encoding='utf-8', xml_declaration=True)

files = {game / (active + rel): source for rel, source in staged.items()}
files[profile] = registration_file
backups = {game / rel: snapshot / 'before' / rel for rel in installed if rel in manifest_before}
backups[profile] = snapshot / profile.name
temporary = {}
replaced = []
try:
    for target, source in files.items():
        temp = target.with_name(target.name + '.ztz99a-stage')
        assert not temp.exists()
        temporary[target] = temp
        shutil.copy2(source, temp)
        assert digest(source) == digest(temp)
    check_closed()
    assert all(digest(game / rel) == expected for rel, expected in manifest_before.items())
    for target, temp in temporary.items():
        os.replace(temp, target)
        replaced.append(target)
    assert all(digest(game / rel) == expected for rel, expected in installed.items())
    assert profile.read_bytes() == registration_file.read_bytes()
    (snapshot / 'installed.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
except BaseException:
    for target in reversed(replaced):
        if target in backups:
            shutil.copy2(backups[target], temporary[target])
            os.replace(temporary[target], target)
        else:
            target.unlink()
    raise
finally:
    for temp in temporary.values():
        temp.unlink(missing_ok=True)
print('Installed and verified combined model assets, national deck points, and preserved Smoke Self.')
