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
cur=load(Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe/131544/NDF_Win.dat'))
u=cur.read(20067)
print('cur appearance', u['Modules'][10] if False else dict(u['Modules'])['ApparenceModel']['ref'])
print('cur icon ref', u['TextureForInterface']['ref'], cur.read(u['TextureForInterface']['ref'])['FileName'])
for oid in (29440,42402,34648,20888,20925,29445,29442,29443,21108,42407,72152,86802):
    try: print(oid, src.cls(oid), '| cur cls', cur.cls(oid))
    except Exception as e: print(oid, 'ERR', e)
s=src.read(34648); print('src movement', s.get('Maxspeed'), s.get('SpeedBonusOnRoad'))
c=cur.read(34648); print('cur 34648', c.get('Maxspeed'), c.get('SpeedBonusOnRoad'))
