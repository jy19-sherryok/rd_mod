import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw,parts=unpack_ndf(Edat(ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
def company_of(uid):
    u=db.read(uid); m=dict(u['Modules'])['CompanyUnit']['ref']; c=db.read(m)
    if 'Default' in c: c=db.read(c['Default']['ref'])
    comp=db.read(c['CompanyDescriptor']['ref'])
    ul=db.read(dict(comp['Modules'])['UnitListCompany']['ref'])
    return c['CompanyDescriptor']['ref'], comp.get('ClassNameForDebug'), ul.get('NbUniteInCompagnieToSpawn'), ul.get('NbUniteInCompagnieMax')
print('J20', company_of(126388))
print('J7C', company_of(20690) if db.read(20690).get('ClassNameForDebug')=='Unit_J7C_CHI' else 'missing')
for i in range(len(db.o)):
    if db.cls(i)=='TUniteAuSolDescriptor' and db.read(i).get('ClassNameForDebug')=='Unit_J7C_CHI': print('J7C id', i, company_of(i))
