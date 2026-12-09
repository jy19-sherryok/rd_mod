import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE=GAME/'mods/ztz85iia_model_probe'
for pack in ('130278/131544/ZZ_1.dat','116084/130278/ZZ_1.dat','48574/ZZ_1.dat'):
    a=Edat(ACTIVE/pack)
    names=[n for n in a.entries if '85_iii' in n.lower() or 'ztz' in n.lower()]
    print(pack, len(a.entries), 'matches', len(names))
    for n in names[:10]: print('   ', n)
