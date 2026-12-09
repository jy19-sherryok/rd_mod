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
wm=db.read(m['WeaponManager']['ref'])
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
print('price',u['ProductionPrice'],'year',u['ProductionYear'])
print('salves',wm['Salves'][:6])
for t in wm['TurretDescriptorList']:
    row=db.read(t['ref']); print('turret',row.get('Tag'),[w['ref'] for w in row['MountedWeaponDescriptorList']])
app=db.read(m['ApparenceModel']['ref']); tpl=db.read(db.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
print('mesh', db.read(db.read(tpl['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName'])
