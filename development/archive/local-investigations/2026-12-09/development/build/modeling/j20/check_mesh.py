import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
for pack in ('130278/131544/ZZ_1.dat','116084/130278/ZZ_1.dat'):
    a=Edat(GAME/'mods/ztz85iia_model_probe'/pack)
    for name in ('pc\\mesh\\pack\\gfxdescriptor\\mesh_all.spk',):
        if name in a.entries:
            data=a.get(name)
            print(pack, name, len(data), 'has j20:', b'xju9_j20_chi' in data.lower())
