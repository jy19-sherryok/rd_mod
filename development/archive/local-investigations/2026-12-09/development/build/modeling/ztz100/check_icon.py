import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
a=Edat(GAME/'mods/ztz85iia_model_probe/116084/130278/ZZ_4.dat')
print('entries', len(a.entries))
for n in list(a.entries)[:15]: print(n, a.entries[n][2])
