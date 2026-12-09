"""Add the J-20 and ZTQ-15 localisation tokens to the installed pack."""

import hashlib
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, dictionary, extend_dictionary

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
PACK = '130278/131544/ZZ_Win.dat'
TOKENS = {bytes.fromhex('fa20c0de00000001'): 'J-20', bytes.fromhex('9a7c150000000001'): 'ZTQ-15'}

archive = Edat(ACTIVE / PACK)
changes = {}
for name in archive.entries:
    if not name.endswith(r'\localisation\unites.dic'):
        continue
    original = archive.get(name)
    present = dictionary(original)
    additions = {token: label.encode('utf-16-le') for token, label in TOKENS.items() if token not in present}
    if additions:
        changes[name] = extend_dictionary(original, additions, {})
print('members updated:', len(changes))

staged = ROOT / 'development/build/modeling/ztq15/deploy/ZZ_Win.dat'
archive.write(staged, changes)
check = Edat(staged)
for name in changes:
    d = dictionary(check.get(name))
    for token, label in TOKENS.items():
        assert d[token].decode('utf-16-le') == label

if '--install' not in sys.argv:
    raise SystemExit(0)
target = ACTIVE / PACK
(ROOT / 'development/build/modeling/ztq15/deploy/before-ZZ_Win.dat').write_bytes(target.read_bytes())
temp = target.with_name(target.name + '.loc-stage')
temp.write_bytes(staged.read_bytes())
os.replace(temp, target)
digest = hashlib.sha256(target.read_bytes()).hexdigest()
print('installed', PACK, digest[:16])

profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
tree = ET.parse(profile)
for check in tree.getroot().findall('check'):
    if check.get('path') == 'mods/ztz85iia_model_probe/' + PACK:
        check.set('sha256', digest)
ET.indent(tree)
tree.write(profile, encoding='utf-8', xml_declaration=True)
print('registration updated')
