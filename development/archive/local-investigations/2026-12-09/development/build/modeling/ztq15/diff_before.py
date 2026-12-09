import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
def read_db(p):
    raw,parts=unpack_ndf(Edat(p).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
before=read_db(ROOT/'development/build/modeling/ztz100/deploy/before/131544/NDF_Win.dat')
now=read_db(GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat')
for name,db in (('before',before),('now',now)):
    u=db.read(20067)
    print(name,'price',u['ProductionPrice'],'alias',u.get('AliasName'),'year',u['ProductionYear'])
    m=dict(u['Modules'])
    print('  module refs', {k:v['ref'] for k,v in list(m.items())[:8]})
    wm=db.read(m['WeaponManager']['ref'])
    if 'Default' in wm: wm=db.read(wm['Default']['ref'])
    print('  salves', wm.get('Salves')[:6])
    for t in wm['TurretDescriptorList']:
        row=db.read(t['ref'])
        print('  turret',row.get('Tag'),[w['ref'] for w in row['MountedWeaponDescriptorList']])
