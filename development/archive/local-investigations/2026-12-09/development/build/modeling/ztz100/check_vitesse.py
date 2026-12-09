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
u=db.read(20067)
print('unit keys with vitesse:', [k for k in u if 'itesse' in k or 'peed' in k])
for k in u:
    if 'itesse' in k or 'peed' in k: print(k, u[k])
m=dict(u['Modules'])
mh=db.read(m['MouvementHandler']['ref'])
if 'Default' in mh: mh=db.read(mh['Default']['ref'])
print('Maxspeed', mh['Maxspeed'], 'bonus', mh['SpeedBonusOnRoad'])
