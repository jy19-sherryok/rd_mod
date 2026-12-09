import os, sys
from pathlib import Path
ROOT = Path('.').resolve()
os.environ['WGRD_GAME_DIR'] = str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
def read_db(p):
    raw,parts=unpack_ndf(Edat(p).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
c=read_db(ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat')
for oid in (126311,126753,126754,126755,126756,126757,126758):
    print(oid, c.cls(oid), c.read(oid))
unit=c.read(20067)
w=dict(unit['Modules'])['WeaponManager']['ref']
wm=c.read(w)
if 'Default' in wm: wm=c.read(wm['Default']['ref'])
print('turrets:', wm['TurretDescriptorList'])
for t in wm['TurretDescriptorList']:
    tur=c.read(t['ref'])
    print(' turret', t['ref'], tur.get('Tag'), [x['ref'] for x in tur['MountedWeaponDescriptorList']])
