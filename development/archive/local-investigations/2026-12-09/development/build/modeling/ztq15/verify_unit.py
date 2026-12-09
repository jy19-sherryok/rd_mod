"""Verify the built ZTQ-15 unit in the candidate NDF."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

path = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat'
raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})

matches = [(i, db.read(i)) for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
           and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_ZTQ15_CHI']
print('units:', [(i, u.get('AliasName'), u['MotherCountry'], u['ProductionPrice'], u['ProductionYear'],
                  u['NameInMenuToken']) for i, u in matches])
uid, unit = matches[0]
modules = dict(unit['Modules'])
wm = db.read(modules['WeaponManager']['ref'])
if 'Default' in wm:
    wm = db.read(wm['Default']['ref'])
print('turrets:', len(wm['TurretDescriptorList']))
for turret in wm['TurretDescriptorList']:
    row = db.read(turret['ref'])
    print(' ', row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
appearance = db.read(modules['ApparenceModel']['ref'])
template = db.read(db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref'])
for alt in template['DepictionAlternatives'][:3]:
    d = db.read(alt['ref'])
    print(' mesh', d.get('SelectorId'), db.read(d['MeshDescriptor']['ref'])['FileName'])
for operator in template['Operators']:
    op = db.read(operator['ref'])
    if op.get('ZAxisNode'):
        print(' operator', op.get('OperatorId'), op.get('ZAxisNode'), op.get('YAxisNode'))
print('icon:', db.read(unit['TextureForInterface']['ref'])['FileName'])
