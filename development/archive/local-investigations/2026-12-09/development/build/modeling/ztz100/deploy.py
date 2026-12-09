"""Verify candidate NDF equivalence and install it as the active model pack."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
CANDIDATE = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
STAGE = ROOT / 'development/build/modeling/ztz100/deploy'
STAGE.mkdir(parents=True, exist_ok=True)

PACKS = ['131544/NDF_Win.dat', '130278/131544/ZZ_1.dat', '116084/130278/ZZ_1.dat',
         '48574/ZZ_1.dat', '130278/131544/ZZ_3b.dat', '130278/131544/ZZ_Win.dat']


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_db(path):
    raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


candidate = read_db(CANDIDATE / '131544/NDF_Win.dat')
deck_manager = candidate.read(121517)
points = json.loads((ROOT / 'development/mod/combat_changes.json').read_text(encoding='utf8'))['national_deck_points']
print('deck manager fields:', list(deck_manager))
ok = True
for _, obj in deck_manager['ModifiersForCountry']:
    row = candidate.read(obj['ref'])
    total = deck_manager['DefaultActivationPoints'] + row['ActivationPoints']
    if total != 100:
        ok = False
        print('deck points', obj['ref'], total)
print('national decks at 100:', ok)

# Apply the data mod's national deck point change to the candidate NDF.
from scenario import edit_objects

member = r'pc\ndf\patchable\gfx\everything.ndfbin'
candidate_archive = Edat(CANDIDATE / '131544/NDF_Win.dat')
patched = edit_objects(candidate_archive.get(member), {'national_deck_points': points}, [])
staged_ndf = STAGE / 'NDF_Win.dat'
candidate_archive.write(staged_ndf, {member: patched})
patched_db = read_db(staged_ndf)
manager = patched_db.read(121517)
totals = [manager['DefaultActivationPoints'] + patched_db.read(obj['ref'])['ActivationPoints']
          for _, obj in manager['ModifiersForCountry']]
print('patched deck totals unique:', sorted(set(totals)))
if set(totals) != {100}:
    raise SystemExit('national deck point patch failed')

unit = candidate.read(20067)
print('unit', unit['ClassNameForDebug'], unit['ProductionPrice'], unit['TextureForInterface'])
print('appearance refs', dict(unit['Modules'])['ApparenceModel'])

# Snapshot the files being replaced.
manifest = {}
for rel in PACKS + ['mod.json']:
    path = ACTIVE / rel
    if path.exists():
        manifest[rel] = digest(path)
        target = STAGE / 'before' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
(STAGE / 'before.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')

if '--install' not in sys.argv:
    print('dry run; pass --install to copy')
    print(json.dumps(manifest, indent=1)[:800])
    raise SystemExit(0)

running = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True)
if 'wargame3.exe' in running.stdout.casefold():
    raise SystemExit('WarGame3.exe is running')

installed = {}
for rel in PACKS:
    source = (STAGE / 'NDF_Win.dat') if rel == '131544/NDF_Win.dat' else (CANDIDATE / rel)
    target = ACTIVE / rel
    temp = target.with_name(target.name + '.ztz100-stage')
    shutil.copy2(source, temp)
    assert digest(source) == digest(temp)
    os.replace(temp, target)
    installed[rel] = digest(target)
    print('installed', rel, installed[rel][:12])

mod_file = ACTIVE / 'mod.json'
metadata = json.loads(mod_file.read_text())
packs = list(dict.fromkeys(metadata['packs'] + ['130278/131544/ZZ_Win.dat', '130278/131544/ZZ_3b.dat']))
metadata['packs'] = packs
mod_file.write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf8')
print('mod packs:', packs)

# Update the controller's loader registration hashes.
profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
tree = ET.parse(profile)
for rel, sha in installed.items():
    match = tree.getroot().find(f"check[@path='mods/ztz85iia_model_probe/{rel}']")
    if match is not None:
        match.set('sha256', sha)
    else:
        ET.SubElement(tree.getroot(), 'check', path=f'mods/ztz85iia_model_probe/{rel}', sha256=sha)
ET.indent(tree)
registration = STAGE / 'model-loader.xml'
tree.write(registration, encoding='utf-8', xml_declaration=True)
shutil.copy2(registration, profile)
print('registration updated', profile)

(STAGE / 'installed.json').write_text(json.dumps(dict(files=installed, mod_packs=packs), indent=2),
                                       encoding='utf8')
print('done')

