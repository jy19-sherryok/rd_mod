import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
files={
 '0.4.0':'development/build/modeling/m1-injection/packs-0.4.0/NDF_Win.dat',
 'pre99a':'development/build/modeling/ztz99a/deploy/before/mods/ztz85iia_model_probe/131544/NDF_Win.dat',
 'pre_ztq15':'development/build/modeling/ztz100/deploy/before/131544/NDF_Win.dat',
 'now':'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/131544/NDF_Win.dat',
}
for name,p in files.items():
    path=Path(p)
    if not path.is_absolute(): path=ROOT/path
    raw,parts=unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
    db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
    u=db.read(20067); m=dict(u['Modules'])
    ref=m['MouvementHandler']['ref']
    mh=db.read(ref)
    if 'Default' in mh: mh=db.read(mh['Default']['ref'])
    print(name,'MouvementHandler',ref, 'keys', [k for k in mh if 'peed' in k or 'itesse' in k or 'Road' in k or 'Terrain' in k])
    print('   ', {k:v for k,v in list(mh.items()) if 'peed' in k or 'itesse' in k or 'Road' in k})
