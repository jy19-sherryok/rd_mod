import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw,parts=unpack_ndf(Edat(GAME/'Data/WarGame/PC/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
u=db.read(20067); m=dict(u['Modules'])
mh=db.read(m['MouvementHandler']['ref'])
if 'Default' in mh: mh=db.read(mh['Default']['ref'])
print('vanilla unit', u.get('ClassNameForDebug'), u.get('AliasName'), 'price', u['ProductionPrice'])
print('vanilla Maxspeed', mh.get('Maxspeed'), 'bonus', mh.get('SpeedBonusOnRoad'))
print('panel basic', round(mh['Maxspeed']/52,1), 'road', round(mh['Maxspeed']/52*(1+mh['SpeedBonusOnRoad']),1))
