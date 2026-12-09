"""Read-only verification of the installed ZTZ-100 model pack."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'


def read_db(path):
    raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


db = read_db(ACTIVE / '131544/NDF_Win.dat')
unit = db.read(20067)
modules = dict(unit['Modules'])
appearance = db.read(modules['ApparenceModel']['ref'])
template = db.read(db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref'])
paths = []
for alt in template['DepictionAlternatives']:
    row = db.read(alt['ref'])
    paths.append(db.read(row['MeshDescriptor']['ref'])['FileName'])
print('unit:', unit['ClassNameForDebug'], unit['AliasName'], unit['ProductionPrice'][0])
print('mesh paths:')
for path in sorted(set(paths)):
    print(' ', path)
assert all('ZZ_Type_85_III_CHI' in p for p in set(paths) if 'wrecked' not in p), paths

for operator in template['Operators']:
    row = db.read(operator['ref'])
    if row.get('ZAxisNode'):
        print('operator', row['OperatorId'], row['ZAxisNode'], row['YAxisNode'])

manager = db.read(121517)
totals = {manager['DefaultActivationPoints'] + db.read(obj['ref'])['ActivationPoints']
          for _, obj in manager['ModifiersForCountry']}
print('national deck totals:', totals)

for pack in ('130278/131544/ZZ_1.dat', '116084/130278/ZZ_1.dat', '48574/ZZ_1.dat'):
    archive = Edat(ACTIVE / pack)
    names = [name for name in archive.entries if 'zz_type_85_iii_chi' in name.lower()]
    print(pack, 'entries:', len(names))
    for name in names[:6]:
        print('  ', name)
    skeletons = [name for name in archive.entries if 'skeleton' in name.lower()]
    for name in skeletons:
        data = archive.get(name).lower()
        if b'zz_type_85_iii_chi' in data:
            print('  skeleton contains model:', name)

textures = Edat(ACTIVE / '130278/131544/ZZ_3b.dat')
print('material entries:', len(textures.entries))
for name in list(textures.entries)[:5]:
    print('  ', name)
print('VERIFY OK')
