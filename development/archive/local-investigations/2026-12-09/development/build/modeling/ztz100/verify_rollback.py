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
u=db.read(20067); m=dict(u['Modules'])
print('20067', u.get('AliasName'), u['ProductionPrice'], u['ProductionYear'], 'token', u['NameInMenuToken'])
print(' modules', {k:m[k]['ref'] for k in ('TypeUnit','CriticModule','WeaponManager','MouvementHandler','Fuel','Scanner')})
wm=db.read(m['WeaponManager']['ref'])
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
for t in wm['TurretDescriptorList']:
    row=db.read(t['ref']); print(' turret', row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
print(' salves', wm['Salves'][:6])
mh=db.read(m['MouvementHandler']['ref'])
if 'Default' in mh: mh=db.read(mh['Default']['ref'])
print(' speed', mh['Maxspeed'], round(mh['Maxspeed']/52,1), round(mh['Maxspeed']/52*(1+mh['SpeedBonusOnRoad']),1))
p=db.read(20061); pm=dict(p['Modules'])
print('20061', p.get('AliasName'), p['ProductionPrice'][0], 'token', p['NameInMenuToken'], 'modules', pm['TypeUnit']['ref'])
w61=db.read(pm['WeaponManager']['ref'])
if 'Default' in w61: w61=db.read(w61['Default']['ref'])
for t in w61['TurretDescriptorList']:
    row=db.read(t['ref']); print('  turret', row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
loc=Edat(GAME/'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat')
for tok,lab in ((bytes.fromhex('8f4f216fe94f480a'),'ZTZ-100'),(bytes.fromhex('256b09ffeb616f04'),'DF-17')):
    labels=set()
    for n in loc.entries:
        if n.endswith(r'\localisation\unites.dic'):
            d=dictionary(loc.get(n))
            if tok in d: labels.add(d[tok].decode('utf-16-le'))
    print(lab, labels)
