"""Remove the ZTZ-100 smoke mortar mount that blocks main-gun auto-engagement."""

import hashlib
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, pack_ndf
from reader import DB
from scenario import edit_objects

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
STAGE = ROOT / 'development/build/modeling/ztz100/deploy'
member = r'pc\ndf\patchable\gfx\everything.ndfbin'

archive = Edat(ACTIVE / '131544/NDF_Win.dat')
data, parts = unpack_ndf(archive.get(member))
db = DB({n: bytes(data[o:o + s]) for n, (o, s) in parts.items()})
unit = db.read(20067)
modules = dict(unit['Modules'])
selector = db.read(modules['WeaponManager']['ref'])
wm_ref = selector['Default']['ref'] if 'Default' in selector else modules['WeaponManager']['ref']
wm = db.read(wm_ref)
turrets = [t['ref'] for t in wm['TurretDescriptorList']]
print('weapon manager', wm_ref, 'turrets', turrets)
turret = db.read(turrets[0])
mounted = [w['ref'] for w in turret['MountedWeaponDescriptorList']]
print('mounted before', mounted)
smoke = mounted[-1]
print('removing', smoke, db.read(smoke))
salves = list(wm['Salves'])
print('salves before', salves[:6])

recipe = dict(objects=[
    dict(unit_id=20067, object=turrets[0], fields=dict(MountedWeaponDescriptorList=dict(
        before=turret['MountedWeaponDescriptorList'],
        after=[{'ref': ref} for ref in mounted[:-1]]))),
    dict(unit_id=20067, object=wm_ref, fields=dict(
        Salves=dict(before=wm['Salves'], after=salves[:3] + [-1] + salves[4:]))),
])

audit = []
patched = edit_objects(archive.get(member), recipe, audit)
staged_dir = STAGE / '131544'
staged_dir.mkdir(parents=True, exist_ok=True)
archive.write(staged_dir / 'NDF_Win.dat', {member: patched})
check = Edat(staged_dir / 'NDF_Win.dat')
raw3, parts3 = unpack_ndf(check.get(member))
db3 = DB({n: bytes(raw3[o:o + s]) for n, (o, s) in parts3.items()})
unit3 = db3.read(20067)
mods3 = dict(unit3['Modules'])
sel3 = db3.read(mods3['WeaponManager']['ref'])
wm3 = db3.read(sel3['Default']['ref'] if 'Default' in sel3 else mods3['WeaponManager']['ref'])
turret3 = db3.read(turrets[0])
print('mounted after', [w['ref'] for w in turret3['MountedWeaponDescriptorList']])
print('salves after', wm3['Salves'][:6])
assert [w['ref'] for w in turret3['MountedWeaponDescriptorList']] == mounted[:-1]
assert wm3['Salves'][3] == -1

if '--install' not in sys.argv:
    raise SystemExit(0)
target = ACTIVE / '131544/NDF_Win.dat'
(STAGE / 'before-smoke-removal.dat').write_bytes(target.read_bytes())
temp = target.with_name(target.name + '.smoke-stage')
temp.write_bytes((staged_dir / 'NDF_Win.dat').read_bytes())
os.replace(temp, target)
digest = hashlib.sha256(target.read_bytes()).hexdigest()
print('installed NDF', digest[:16])

profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
tree = ET.parse(profile)
for check in tree.getroot().findall('check'):
    if check.get('path') == 'mods/ztz85iia_model_probe/131544/NDF_Win.dat':
        check.set('sha256', digest)
ET.indent(tree)
tree.write(profile, encoding='utf-8', xml_declaration=True)
print('registration updated')

