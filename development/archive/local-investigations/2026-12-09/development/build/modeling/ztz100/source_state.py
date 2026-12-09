import os, sys
from pathlib import Path
ROOT=Path('.').resolve()
os.environ['WGRD_GAME_DIR']=str(ROOT/'development/build/source-game')
sys.path[:0]=[str(ROOT/'development/tools/controller'),str(ROOT/'development/tools/audit')]
from formats import Edat, unpack_ndf
from reader import DB
p=ROOT/'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat'
raw,parts=unpack_ndf(Edat(p).get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db=DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
u=db.read(20067); m=dict(u['Modules'])
wm=db.read(m['WeaponManager']['ref'])
if 'Default' in wm: wm=db.read(wm['Default']['ref'])
print('source-game 20067', u.get('AliasName'), u['ProductionPrice'], u['ProductionYear'], u.get('NameInMenuToken'))
for t in wm['TurretDescriptorList']:
    row=db.read(t['ref'])
    print(' turret', row.get('Tag'), [w['ref'] for w in row['MountedWeaponDescriptorList']])
mh=db.read(m['MouvementHandler']['ref'])
print(' Maxspeed', mh.get('Maxspeed'), 'bonus', mh.get('SpeedBonusOnRoad'))
app=db.read(m['ApparenceModel']['ref']); tpl=db.read(db.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
print(' mesh', db.read(db.read(tpl['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName'])
print(' icon', db.read(u['TextureForInterface']['ref'])['FileName'])
print(' modules TypeUnit', m['TypeUnit']['ref'])
u2=db.read(20061); print('source-game 20061', u2.get('AliasName'), u2['ProductionPrice'], u2.get('NameInMenuToken'))

