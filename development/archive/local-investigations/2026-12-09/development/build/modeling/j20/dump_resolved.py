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
u=db.read(20690)
def resolve(ref):
    m=db.read(ref)
    seen=0
    while 'Default' in m and seen<5:
        m=db.read(m['Default']['ref']); seen+=1
    return m
for name in ('TypeUnit','CompanyUnit','MouvementHandler','MissileCarriage','ApparenceModel','WeaponManager'):
    ref=dict(u['Modules'])[name]['ref']
    m=resolve(ref)
    print('==',name,ref,db.cls(ref))
    print('  ', {k:v for k,v in m.items() if k not in ('Modules',)} )
