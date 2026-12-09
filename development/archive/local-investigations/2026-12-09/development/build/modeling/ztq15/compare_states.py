import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
files={
 '0.4.0':'development/build/modeling/m1-injection/packs-0.4.0/NDF_Win.dat',
 'pre99a':'development/build/modeling/ztz99a/deploy/before/mods/ztz85iia_model_probe/131544/NDF_Win.dat',
 'pre_ztq15':'development/build/modeling/ztz100/deploy/before/131544/NDF_Win.dat',
 'now':'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/131544/NDF_Win.dat',
}
for name,p in files.items():
    path=Path(p)
    if not path.is_absolute(): path=ROOT/path
    raw,parts=unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
    u=db.read(20067); m=dict(u['Modules'])
    wm=db.read(m['WeaponManager']['ref'])
    if 'Default' in wm: wm=db.read(wm['Default']['ref'])
    weapons=[]
    for t in wm['TurretDescriptorList']:
        row=db.read(t['ref'])
        for w in row['MountedWeaponDescriptorList']:
            wp=db.read(w['ref'])
            ammo=db.read(wp['Ammunition']['ref']) if 'Ammunition' in wp else {}
            weapons.append((row.get('Tag'), wp.get('EffectTag'), ammo.get('Arme'), ammo.get('Puissance')))
    print(name, 'price',u['ProductionPrice'][0],'alias',u.get('AliasName'),'token',u.get('NameInMenuToken'),'year',u['ProductionYear'])
    print('   weapons', weapons)
