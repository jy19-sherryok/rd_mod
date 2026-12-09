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
for i in range(len(db.o)):
    if db.cls(i) not in ('TUniteAuSolDescriptor',): continue
    row=db.read(i); name=row.get('ClassNameForDebug','')
    if any(t in name.upper() for t in ('M8','AGS','STINGRAY','SHERIDAN')):
        print(i, name, row.get('AliasName'), row.get('MotherCountry'), row.get('ProductionPrice'))
