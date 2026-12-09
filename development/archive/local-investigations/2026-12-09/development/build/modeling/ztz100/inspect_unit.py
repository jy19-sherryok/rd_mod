"""Inspect the ZTZ-100 unit and its appearance graph in the deployed model pack."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, dictionary
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
NDF = GAME / 'mods/ztz85iia_model_probe/131544/NDF_Win.dat'
LOC = Edat(GAME / 'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')


def read_db(path):
    raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


def labels():
    rows = {}
    for member in LOC.entries:
        if not member.endswith(r'\localisation\unites.dic'):
            continue
        for token, value in dictionary(LOC.get(member)).items():
            rows.setdefault(token, value.decode('utf-16-le'))
    return rows


db = read_db(NDF)
text = labels()
units = []
for i in range(len(db.o)):
    if db.cls(i) != 'TUniteAuSolDescriptor':
        continue
    row = db.read(i)
    name = row.get('ClassNameForDebug', '')
    alias = row.get('AliasName', '')
    token = bytes.fromhex(row['NameInMenuToken']) if 'NameInMenuToken' in row else b''
    label = text.get(token, '')
    if 'ztz' in (name + alias + label).lower():
        units.append((i, name, alias, label, row))
print('units with ZTZ:', len(units))
for i, name, alias, label, row in units:
    print(i, name, '|', alias, '|', label, '|', row.get('MotherCountry'), row.get('ProductionPrice'))


def describe(uid):
    row = db.read(uid)
    print('\n=== unit', uid, row.get('ClassNameForDebug'), row.get('AliasName'))
    print(json.dumps({k: v for k, v in row.items() if k != 'Modules'}, ensure_ascii=False, indent=1))
    mods = dict(row['Modules'])
    print('modules:', list(mods))
    appearance = mods['ApparenceModel']['ref']
    model = db.read(appearance)
    print('appearance object', appearance, db.cls(appearance))
    print(json.dumps(model, ensure_ascii=False, indent=1)[:4000])
    dep = db.read(model['Depiction']['ref'])
    print('depiction', model['Depiction']['ref'], json.dumps(dep, ensure_ascii=False, indent=1)[:2000])
    tmpl = db.read(dep['DepictionTemplate']['ref'])
    print('template', dep['DepictionTemplate']['ref'], json.dumps(tmpl, ensure_ascii=False, indent=1)[:6000])
    for alt in tmpl['DepictionAlternatives']:
        d = db.read(alt['ref'])
        meshref = d.get('MeshDescriptor')
        print(' alt', alt['ref'], db.cls(alt['ref']), {k: d[k] for k in d if k != 'MeshDescriptor'})
        if meshref:
            m = db.read(meshref['ref'])
            print('   mesh', meshref['ref'], m.get('FileName'), db.cls(meshref['ref']))
    wm = mods.get('WeaponManager')
    if wm:
        print('weapon manager', wm, json.dumps(db.read(wm['ref']), ensure_ascii=False)[:4000])


targets = [u for u in units if 'ZTZ-100' in (u[2] + u[3]) or 'ZTZ100' in u[1].upper()]
for uid, *_ in (targets or units):
    describe(uid)
