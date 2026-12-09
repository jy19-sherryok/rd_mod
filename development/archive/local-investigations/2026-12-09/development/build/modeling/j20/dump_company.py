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
for cid in (57833,):
    print(cid, db.cls(cid), db.read(cid))
# compare a known 2-plane aircraft company
for uid in (20689,20691,20692,20693,20694):
    try:
        u=db.read(uid)
        if u.get('UnitMovingType')!=6: continue
        c=dict(u['Modules'])['CompanyUnit']['ref']
        comp=db.read(c)
        while 'Default' in comp: comp=db.read(comp['Default']['ref'])
        cd=db.read(comp['CompanyDescriptor']['ref'])
        print(uid,u.get('ClassNameForDebug'),'->',comp['CompanyDescriptor']['ref'],db.cls(comp['CompanyDescriptor']['ref']),cd)
    except Exception as e:
        pass
