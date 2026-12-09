import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw,parts=unpack_ndf(Edat(GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
u=db.read(20067); m=dict(u['Modules'])
wm=db.read(m['WeaponManager']['ref'])
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
for t in wm['TurretDescriptorList']:
    row=db.read(t['ref']); print('TURRET',t['ref'],row.get('Tag'),'pitch',row.get('AngleRotationMinPitch'),row.get('AngleRotationMaxPitch'))
    for w in row['MountedWeaponDescriptorList']:
        wp=db.read(w['ref'])
        ammo=db.read(wp['Ammunition']['ref']) if 'Ammunition' in wp else None
        print('  weapon',w['ref'],'tag',wp.get('EffectTag'),'ammo',ammo.get('_ShortDatabaseName') if ammo else None, ammo.get('ClassNameForDebug') if ammo else None)
print('--- other units referencing smoke 126031?')
