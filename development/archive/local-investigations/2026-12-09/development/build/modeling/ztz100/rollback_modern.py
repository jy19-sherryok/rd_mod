"""Roll the modern-data (0.3.0) stat and weapon changes back to the 0.2.0 baseline.

Keeps the ZTZ-100 / DF-17 display names and the injected ZTZ-100 model, while
restoring the original unit objects, movement, armour, optics, fuel, salvo and
ammunition objects.
"""

import hashlib
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, pack_ndf, replace_sections
from reader import DB
from scenario import edit_objects

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
STAGE = ROOT / 'development/build/modeling/ztz100/deploy'
member = r'pc\ndf\patchable\gfx\everything.ndfbin'

RESTORE = [42405, 42407, 54366, 54367, 54394, 72152, 72210, 72211, 88703, 88704]
ZTZ100 = '8f4f216fe94f480a'
DF17 = '256b09ffeb616f04'


def load(path):
    raw, parts = unpack_ndf(Edat(path).get(member))
    return DB({n: bytes(raw[o:o + s]) for n, (o, s) in parts.items()}), raw, parts


source, src_raw, src_parts = load(ROOT / 'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat')
archive = Edat(ACTIVE / '131544/NDF_Win.dat')
current, cur_raw, cur_parts = load(ACTIVE / '131544/NDF_Win.dat')
print('objects source/current', len(source.o), len(current.o))

unit_before = current.read(20067)
current_modules = dict(unit_before['Modules'])
appearance = current_modules['ApparenceModel']['ref']
icon = unit_before['TextureForInterface']['ref']
print('keep appearance', appearance, 'icon', icon, current.read(icon)['FileName'])

src_unit = source.read(20067)
src_modules = src_unit['Modules']
src_appearance = dict(src_modules)['ApparenceModel']
print('source token', src_unit['NameInMenuToken'], 'appearance', src_appearance, 'icon ref', src_unit['TextureForInterface'])
src_20061 = source.read(20061)

objects = list(current.o)
for oid in RESTORE + [20061, 20067]:
    assert source.cls(oid) == current.cls(oid), (oid, source.cls(oid), current.cls(oid))
    objects[oid] = source.o[oid]
sep = b'\xab' * 4
member_a = pack_ndf(replace_sections(cur_raw, cur_parts, {'OBJE': sep.join(objects) + sep}))

patched_modules = [[name, {'ref': appearance} if name == 'ApparenceModel' else ref]
                   for name, ref in src_modules]
recipe = dict(objects=[
    dict(unit_id=20067, object=20067, fields=dict(
        NameInMenuToken=dict(before=src_unit['NameInMenuToken'], after=ZTZ100),
        Modules=dict(before=src_modules, after=patched_modules),
        TextureForInterface=dict(before=src_unit['TextureForInterface'], after={'ref': icon}),
    )),
    dict(unit_id=20061, object=20061, fields=dict(
        NameInMenuToken=dict(before=src_20061['NameInMenuToken'], after=DF17),
    )),
])
log = []
member_out = edit_objects(member_a, recipe, log)
archive.write(STAGE / '131544' / 'NDF_Win.dat', {member: member_out})

check = Edat(STAGE / '131544' / 'NDF_Win.dat')
raw_v, parts_v = unpack_ndf(check.get(member))
db_v = DB({n: bytes(raw_v[o:o + s]) for n, (o, s) in parts_v.items()})
u = db_v.read(20067)
m = dict(u['Modules'])
wm = db_v.read(m['WeaponManager']['ref'])
if 'Default' in wm:
    wm = db_v.read(wm['Default']['ref'])
turrets = [(db_v.read(t['ref']).get('Tag'), [w['ref'] for w in db_v.read(t['ref'])['MountedWeaponDescriptorList']])
           for t in wm['TurretDescriptorList']]
mh = db_v.read(m['MouvementHandler']['ref'])
if 'Default' in mh:
    mh = db_v.read(mh['Default']['ref'])
print('20067', u.get('AliasName'), u['ProductionPrice'], u['ProductionYear'], u['NameInMenuToken'])
print('  turrets', turrets, 'salves', wm['Salves'][:6])
print('  speed', mh['Maxspeed'], mh['SpeedBonusOnRoad'], 'panel', round(mh['Maxspeed'] / 52, 1),
      round(mh['Maxspeed'] / 52 * (1 + mh['SpeedBonusOnRoad']), 1))
app = db_v.read(m['ApparenceModel']['ref'])
tpl = db_v.read(db_v.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
print('  mesh', db_v.read(db_v.read(tpl['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName'])
print('  icon', db_v.read(u['TextureForInterface']['ref'])['FileName'])
p = db_v.read(20061)
print('20061', p.get('AliasName'), p['ProductionPrice'][0], p['NameInMenuToken'])
assert u['ProductionPrice'][0] == 140 and u['ProductionYear'] == 1995 and u['NameInMenuToken'] == ZTZ100
assert p['ProductionPrice'][0] == 80 and p['NameInMenuToken'] == DF17

if '--install' not in sys.argv:
    print('dry run')
    raise SystemExit(0)
target = ACTIVE / '131544/NDF_Win.dat'
(STAGE / 'before-modern-rollback.dat').write_bytes(target.read_bytes())
temp = target.with_name(target.name + '.rollback-stage')
temp.write_bytes((STAGE / '131544/NDF_Win.dat').read_bytes())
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

