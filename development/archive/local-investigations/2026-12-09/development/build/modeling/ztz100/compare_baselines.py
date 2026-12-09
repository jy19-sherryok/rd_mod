import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
cands={
 'data-backup':'development/build/modeling/m1-injection/backup/Data/WarGame/PC/131544/NDF_Win.dat',
 'game-data':'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Data/WarGame/PC/131544/NDF_Win.dat',
 '0.4.0':'development/build/modeling/m1-injection/packs-0.4.0/NDF_Win.dat',
}
for name,p in cands.items():
    path=Path(p)
    if not path.is_absolute(): path=ROOT/path
    raw,parts=unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
    for uid in (20067, 20061):
        u=db.read(uid); m=dict(u['Modules'])
        wm=db.read(m['WeaponManager']['ref'])
        if 'Default' in wm: wm=db.read(wm['Default']['ref'])
        weapons=[]
        for t in wm['TurretDescriptorList']:
            row=db.read(t['ref'])
            weapons.append(len(row['MountedWeaponDescriptorList']))
        print(name, uid, u.get('AliasName'), 'price', u['ProductionPrice'][0], 'year', u['ProductionYear'], 'token', u.get('NameInMenuToken'), 'weapons', weapons)
