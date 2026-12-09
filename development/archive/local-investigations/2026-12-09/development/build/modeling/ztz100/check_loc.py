import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, dictionary
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
loc=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
token=bytes.fromhex('cd344d46a2d6be07')
found=[]
for name in loc.entries:
    if name.endswith(r'\localisation\unites.dic'):
        d=dictionary(loc.get(name))
        if token in d: found.append(d[token].decode('utf-16-le'))
print('loc entries with ZTZ-100 token:', len(found), set(found))
