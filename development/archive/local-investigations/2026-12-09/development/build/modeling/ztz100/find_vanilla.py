import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
cands={
 'source-game':'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat',
 'controller-build':'development/build/controller/NDF_Win.dat',
 'smoke-release':'development/build/smoke-self/release-build/NDF_Win.dat',
 'editor-test':'development/build/editor/tests/binary-build/NDF_Win.dat',
 'legacy-backup':'development/build/smoke-self/legacy-removal-backup/NDF_Win.dat',
}
for name,p in cands.items():
    path=Path(p)
    if not path.is_absolute(): path=ROOT/path
    try:
        raw,parts=unpack_ndf(Edat(path).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
        db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
        u=db.read(20067); v=db.read(20061)
        print(name, '20067', u['ProductionPrice'][0], u['ProductionYear'], u.get('NameInMenuToken'), '| 20061', v['ProductionPrice'][0], v.get('NameInMenuToken'))
    except Exception as e:
        print(name, 'ERR', e)
