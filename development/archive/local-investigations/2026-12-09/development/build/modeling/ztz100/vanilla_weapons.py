import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB

raw, parts = unpack_ndf(Edat(ROOT / 'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat')
                        .get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})
unit = db.read(20067)
appearance = dict(unit['Modules'])['ApparenceModel']['ref']
template = db.read(db.read(db.read(appearance)['Depiction']['ref'])['DepictionTemplate']['ref'])
wm = db.read(dict(unit['Modules'])['WeaponManager']['ref'])
if 'TurretDescriptorList' not in wm:
    wm = db.read(wm['Default']['ref'])
for turret_ref in wm['TurretDescriptorList']:
    turret = db.read(turret_ref['ref'])
    print('TURRET', turret_ref['ref'], turret.get('Tag'))
    for weapon_ref in turret['MountedWeaponDescriptorList']:
        weapon = db.read(weapon_ref['ref'])
        print('  weapon', weapon_ref['ref'], weapon.get('EffectTag'), weapon.get('Ammunition'), weapon.get('SoundDescriptor'))



