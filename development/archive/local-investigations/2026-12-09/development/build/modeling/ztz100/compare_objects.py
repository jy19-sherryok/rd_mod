import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
def load(p):
    raw,parts=unpack_ndf(Edat(p).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    return DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
src=load(ROOT/'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat')
cur=load(Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe\131544\NDF_Win.dat'))
print('objects src', len(src.o), 'cur', len(cur.o))
for db,label in ((src,'src'),(cur,'cur')):
    u=db.read(20067)
    print(label, 'unit cls', db.cls(20067), 'token', u.get('NameInMenuToken'))
    for k,v in u['Modules']:
        if k in ('TypeUnit','ApparenceModel','TextureForInterface','WeaponManager','MouvementHandler','CriticModule','Scanner','Fuel'):
            print('  ',k, v['ref'])
for oid in (29440,42402,54391,88699,42407,88703,88704,72152,54367,42405):
    try:
        s=src.read(oid); c=cur.read(oid)
        print(oid, src.cls(oid), 'token', s.get('NameInMenuToken'), '| cur token', c.get('NameInMenuToken'), 'Price', s.get('ProductionPrice'), c.get('ProductionPrice'))
    except Exception as e:
        print(oid,'ERR',e)
