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
for name, ref in u['Modules']:
    mod=db.read(ref['ref'])
    print('==', name, ref['ref'], db.cls(ref['ref']))
    for k,v in mod.items():
        s=str(v)
        if any(t in k.lower() for t in ('number','nb','pack','group','esc','squad','count','size','unit')):
            print('   ',k,'=',s[:150])
