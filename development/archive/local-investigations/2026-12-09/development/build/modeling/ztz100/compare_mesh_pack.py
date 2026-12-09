import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat
before=Edat(ROOT/'development/build/modeling/ztz100/deploy/before/130278/131544/ZZ_1.dat')
after=Edat(Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe/130278/131544/ZZ_1.dat'))
for name in ('pc\\mesh\\pack\\gfxdescriptor\\mesh_all.spk','pc\\mesh\\pack\\gfxdescriptor\\skeleton_all.spk','pc\\mesh\\pack\\gfxdescriptor\\skeleton_us.spk'):
    b=before.get(name); a=after.get(name)
    print(name.split('\\')[-1], 'before', len(b), 'after', len(a), 'delta', len(a)-len(b))
    print('  contains ztz100:', b'zz_type_85_iii_chi' in a.lower(), 'before:', b'zz_type_85_iii_chi' in b.lower())
