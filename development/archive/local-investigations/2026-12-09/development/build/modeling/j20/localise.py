"""Add the J-20 localisation token to the installed localisation pack."""

import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, dictionary, extend_dictionary

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
PACK = '130278/131544/ZZ_Win.dat'
TOKEN = bytes.fromhex('fa20c0de00000001')
LABEL = 'J-20'.encode('utf-16-le')

archive = Edat(ACTIVE / PACK)
changes = {}
for name in archive.entries:
    if not name.endswith(r'\localisation\unites.dic'):
        continue
    original = archive.get(name)
    if TOKEN in dictionary(original):
        continue
    changes[name] = extend_dictionary(original, {TOKEN: LABEL}, {})
print('dictionary members updated:', len(changes))
if '--install' not in sys.argv:
    raise SystemExit(0)

staged = ROOT / 'development/build/modeling/j20/deploy/ZZ_Win.dat'
staged.parent.mkdir(parents=True, exist_ok=True)
archive.write(staged, changes)
check = Edat(staged)
for name in archive.entries:
    expected = changes.get(name, archive.get(name))
    assert check.get(name) == expected, name
for name in changes:
    assert dictionary(check.get(name))[TOKEN].decode('utf-16-le') == 'J-20'

target = ACTIVE / PACK
backup = ROOT / 'development/build/modeling/j20/deploy/before-ZZ_Win.dat'
backup.write_bytes(target.read_bytes())
temp = target.with_name(target.name + '.j20-stage')
temp.write_bytes(staged.read_bytes())
os.replace(temp, target)
digest = hashlib.sha256(target.read_bytes()).hexdigest()
print('installed', PACK, digest[:16])

import xml.etree.ElementTree as ET
profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
tree = ET.parse(profile)
for check in tree.getroot().findall('check'):
    if check.get('path') == 'mods/ztz85iia_model_probe/' + PACK:
        check.set('sha256', digest)
ET.indent(tree)
tree.write(profile, encoding='utf-8', xml_declaration=True)
print('registration updated')
