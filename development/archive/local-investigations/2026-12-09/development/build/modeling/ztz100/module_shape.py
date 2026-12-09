import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
raw,parts=unpack_ndf(Edat(ROOT/'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
u=db.read(20067)
mods=u['Modules']
print(type(mods), len(mods))
print(mods[0], type(mods[0]))
print('appearance entry:', [m for m in mods if m[0]=='ApparenceModel'])
print('texture field:', u['TextureForInterface'], 'token', u['NameInMenuToken'])
