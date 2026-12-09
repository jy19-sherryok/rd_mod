"""Verify the built J-20 unit in the candidate NDF."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
path = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat'
raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})

matches = [(i, db.read(i)) for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
           and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI']
print('units:', [(i, u.get('AliasName'), u['ProductionPrice'], u['ProductionYear'], u['NameInMenuToken'])
                 for i, u in matches])
uid, unit = matches[0]
modules = dict(unit['Modules'])
print('has MissileCarriage:', 'MissileCarriage' in modules)
company = db.read(modules['CompanyUnit']['ref'])
if 'Default' in company:
    company = db.read(company['Default']['ref'])
unit_list = db.read(company['CompanyDescriptor']['ref'])
print('company:', unit_list.get('ClassNameForDebug'))
company_modules = dict(unit_list['Modules'])
company_list = db.read(company_modules['UnitListCompany']['ref'])
print('flight size:', company_list.get('NbUniteInCompagnieToSpawn'), company_list.get('NbUniteInCompagnieMax'))
wm = db.read(modules['WeaponManager']['ref'])
if 'Default' in wm:
    wm = db.read(wm['Default']['ref'])
print('turrets:', len(wm['TurretDescriptorList']))
for turret in wm['TurretDescriptorList']:
    row = db.read(turret['ref'])
    print(' ', row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
appearance = db.read(modules['ApparenceModel']['ref'])
template = db.read(db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref'])
for alt in template['DepictionAlternatives']:
    d = db.read(alt['ref'])
    mesh = db.read(d['MeshDescriptor']['ref'])
    print(' mesh', d.get('SelectorId'), mesh['FileName'])
for operator in template['Operators']:
    op = db.read(operator['ref'])
    if op.get('ZAxisNode'):
        print(' operator', op.get('OperatorId'), op.get('ZAxisNode'), op.get('YAxisNode'))
icon = db.read(unit['TextureForInterface']['ref'])['FileName']
print('icon:', icon)

