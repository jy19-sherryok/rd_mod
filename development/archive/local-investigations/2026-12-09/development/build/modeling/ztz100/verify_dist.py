"""Verify the repacked NDF's ZTZ-100 appearance points at the new model."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB


def read_db(path):
    raw, parts = unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})


path = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat'
db = read_db(path)
unit = db.read(20067)
print('unit', unit['ClassNameForDebug'], unit['AliasName'], unit['ProductionPrice'])
mods = dict(unit['Modules'])
appearance = mods['ApparenceModel']['ref']
template = db.read(db.read(db.read(appearance)['Depiction']['ref'])['DepictionTemplate']['ref'])
paths = []
for alt in template['DepictionAlternatives']:
    d = db.read(alt['ref'])
    mesh = db.read(d['MeshDescriptor']['ref'])
    paths.append(mesh['FileName'])
    print(alt['ref'], d.get('SelectorId'), mesh['FileName'])
print('unique', len(set(paths)))
operators = [db.read(o['ref']) for o in template['Operators']]
for op in operators:
    if op.get('ZAxisNode'):
        print('operator', op.get('OperatorId'), op.get('ZAxisNode'), op.get('YAxisNode'))
print('smoke tags', [(w['ref'], db.read(w['ref']).get('EffectTag')) for w in
                     db.read(db.read(mods['WeaponManager']['ref'])['Default']['ref'] if
                             'Default' in db.read(mods['WeaponManager']['ref']) else mods['WeaponManager']['ref'])
                     ['TurretDescriptorList'][0]['MountedWeaponDescriptorList']])
