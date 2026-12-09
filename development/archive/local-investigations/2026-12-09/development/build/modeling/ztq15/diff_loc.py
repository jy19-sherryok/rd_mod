import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=['development/tools/controller','development/tools/audit']
from formats import Edat, dictionary
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
before=Edat(ROOT/'development/build/modeling/ztz100/deploy/before/130278/131544/ZZ_Win.dat')
now=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
print('members', len(before.entries), len(now.entries))
for name in before.entries:
    if not name.endswith(r'\localisation\unites.dic'): continue
    b=dictionary(before.get(name)); n=dictionary(now.get(name))
    missing=[t for t in b if t not in n]
    changed=[t for t in b if t in n and b[t]!=n[t]]
    print(name, 'tokens', len(b), len(n), 'missing', len(missing), 'changed', len(changed))
    if missing: print('  sample missing', missing[:5])
    if changed: print('  sample changed', changed[:5], b[changed[0]][:40], n[changed[0]][:40])
