"""List Chinese aircraft units and their card/weapon fields."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw, parts = unpack_ndf(Edat(GAME / 'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(
    r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})

for i in range(len(db.o)):
    if db.cls(i) != 'TUniteAuSolDescriptor':
        continue
    row = db.read(i)
    name = row.get('ClassNameForDebug', '')
    if not any(token in name.upper() for token in ('J_7', 'J7', 'J_8', 'J8', 'SU_27', 'SU27', 'J_11', 'H_6', 'Q_5')):
        continue
    print('---', i, name, row.get('AliasName'), 'price', row.get('ProductionPrice'))
    keys = ('MaxPacks', 'MaxDeployableAmount', 'ProductionTime', 'UnitMovingType', 'Category',
            'AcknowUnitType', 'TypeForAcknow', 'IsPrototype', 'UnitTypeTokens')
    print({k: row.get(k) for k in keys if k in row})
    modules = dict(row['Modules'])
    wm_ref = modules.get('WeaponManager', {}).get('ref')
    wm = db.read(wm_ref) if wm_ref else {}
    if 'Default' in wm:
        wm = db.read(wm['Default']['ref'])
    for turret in wm.get('TurretDescriptorList', []):
        t = db.read(turret['ref'])
        print('  turret', turret['ref'], t.get('Tag'), 'pitch', t.get('AngleRotationMinPitch'), t.get('AngleRotationMaxPitch'))
        for weapon in t.get('MountedWeaponDescriptorList', []):
            w = db.read(weapon['ref'])
            print('    weapon', weapon['ref'], w.get('EffectTag'), w.get('Ammunition'))
