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
u=db.read(20067)
print('unit 20067', u.get('ClassNameForDebug'), 'alias', u.get('AliasName'), 'price', u.get('ProductionPrice'), 'year', u.get('ProductionYear'), 'token', u.get('NameInMenuToken'))
m=dict(u['Modules'])
wm=db.read(m['WeaponManager']['ref'])
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
print('Salves', wm.get('Salves')[:6], 'main', wm.get('HasMainSalvo'), wm.get('SalvoIsMainSalvo'))
for t in wm['TurretDescriptorList']:
    row=db.read(t['ref'])
    print('turret',t['ref'],row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
print('modules:', list(m)[:30])
loc=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
token=bytes.fromhex(u['NameInMenuToken'])
labels=set()
for n in loc.entries:
    if n.endswith(r'\localisation\unites.dic'):
        d=dictionary(loc.get(n))
        if token in d: labels.add(d[token].decode('utf-16-le'))
print('labels', labels)
