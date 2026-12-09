import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
outer=Edat(GAME/'mods/ztz85iia_model_probe/116084/130278/ZZ_4.dat')
print('outer members', list(outer.entries))
member=outer.get(r'pc\texture\pack\commoninterface.ppk')
inner_path=ROOT/'development/build/modeling/ztq15/inner.ppk'
inner_path.write_bytes(member)
inner=Edat(inner_path)
hits=[n for n in inner.entries if 'unitsicons' in n.lower() and ('m8' in n.lower() or 'buford' in n.lower())]
print('m8 entries', hits)
icons=[n for n in inner.entries if 'unitsicons' in n.lower()]
print('icon entries', len(icons), icons[:5])
