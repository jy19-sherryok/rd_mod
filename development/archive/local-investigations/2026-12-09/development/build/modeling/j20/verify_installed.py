import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf, dictionary
from reader import DB
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
raw,parts=unpack_ndf(Edat(GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
found=[(i,db.read(i)) for i in range(len(db.o)) if db.cls(i)=='TUniteAuSolDescriptor' and db.read(i).get('ClassNameForDebug')=='Unit_XJU9_J20_CHI']
print('units',[i for i,_ in found])
u=found[0][1]
m=dict(u['Modules'])
comp=db.read(m['CompanyUnit']['ref']);
if 'Default' in comp: comp=db.read(comp['Default']['ref'])
ul=db.read(db.read(comp['CompanyDescriptor']['ref'])['Modules'][0][1]['ref']) if False else None
company=db.read(comp['CompanyDescriptor']['ref'])
cul=dict(company['Modules'])['UnitListCompany']['ref']
print('flight', db.read(cul).get('NbUniteInCompagnieToSpawn'), db.read(cul).get('NbUniteInCompagnieMax'))
wm=db.read(m['WeaponManager']['ref']);
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
print('turrets',len(wm['TurretDescriptorList']))
app=db.read(m['ApparenceModel']['ref']); tpl=db.read(db.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
print('mesh', db.read(db.read(tpl['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName'])
loc=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
token=bytes.fromhex(u['NameInMenuToken'])
labels=set()
for n in loc.entries:
    if n.endswith(r'\localisation\unites.dic'):
        d=dictionary(loc.get(n))
        if token in d: labels.add(d[token].decode('utf-16-le'))
print('labels',labels)
for pack in ('130278/131544/ZZ_1.dat','116084/130278/ZZ_1.dat','48574/ZZ_1.dat'):
    a=Edat(GAME/'mods/ztz85iia_model_probe'/pack)
    hit=[n for n in a.entries if 'skeleton' in n.lower() and b'xju9_j20_chi' in a.get(n).lower()]
    print(pack,'skeletons with j20:',hit)
