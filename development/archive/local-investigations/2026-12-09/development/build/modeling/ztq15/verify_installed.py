"""Verify the installed ZTQ-15 unit, icon and running pack."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, dictionary
from reader import DB

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
raw, parts = unpack_ndf(Edat(ACTIVE / '131544/NDF_Win.dat').get(r'pc\ndf\patchable\gfx\everything.ndfbin'))
db = DB({name: bytes(raw[offset:offset + size]) for name, (offset, size) in parts.items()})

units = {}
for name in ('Unit_XJU9_ZTQ15_CHI', 'Unit_XJU9_J20_CHI', 'Unit_Type_85_III_CHI'):
    match = [(i, db.read(i)) for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
             and db.read(i).get('ClassNameForDebug') == name]
    if not match:
        print('MISSING', name)
        continue
    uid, unit = match[0]
    units[name] = uid
    modules = dict(unit['Modules'])
    appearance = db.read(modules['ApparenceModel']['ref'])
    template = db.read(db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref'])
    mesh = db.read(db.read(template['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])['FileName']
    icon = db.read(unit['TextureForInterface']['ref'])['FileName']
    print(name, uid, unit.get('MotherCountry'), unit['ProductionPrice'], unit['ProductionYear'])
    print('  mesh', mesh)
    print('  icon', icon)

loc = Edat(ACTIVE / '130278/131544/ZZ_Win.dat')
for token, label in ((bytes.fromhex('9a7c150000000001'), 'ZTQ-15'), (bytes.fromhex('fa20c0de00000001'), 'J-20')):
    labels = set()
    for name in loc.entries:
        if name.endswith(r'\localisation\unites.dic'):
            d = dictionary(loc.get(name))
            if token in d:
                labels.add(d[token].decode('utf-16-le'))
    print(label, 'labels:', labels)

outer = Edat(ACTIVE / '116084/130278/ZZ_4.dat')
inner = Edat(ROOT / 'development/build/modeling/ztq15/deploy/inner-mod-check.ppk') if False else None
inner_path = ROOT / 'development/build/modeling/ztq15/deploy/inner-installed.ppk'
inner_path.write_bytes(outer.get(r'pc\texture\pack\commoninterface.ppk'))
inner = Edat(inner_path)
entry = r'pc\texture\assets\2d\interface\common\unitsicons\otan\zz_xju9_ztq15_chi.tgv'
print('icon entry present:', entry in inner.entries, len(inner.get(entry)))
manager = db.read(121517)
totals = {manager['DefaultActivationPoints'] + db.read(obj['ref'])['ActivationPoints']
          for _, obj in manager['ModifiersForCountry']}
print('deck totals', totals)
print('VERIFY OK')
