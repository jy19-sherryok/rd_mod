"""Encode four photographic cards and install independent J-20 icon routing."""
import json
import re
import struct

from refinement_io import *
from scenario import portrait

outer = Edat(ACTIVE / '116084/130278/ZZ_4.dat')
inner_member = r'pc\texture\pack\commoninterface.ppk'
work = STAGE / 'photos'
inner_path = work / 'commoninterface.ppk'
inner_path.write_bytes(outer.get(inner_member))
inner = Edat(inner_path)
archive = Edat(ACTIVE / '131544/NDF_Win.dat')
source = archive.get(MEMBER)
db = database(source)
names = {'ztz100': 'Unit_Type_85_III_CHI', 'ztz99a': 'Unit_XJU9_ZTZ_99A_CHI',
         'ztq15': 'Unit_XJU9_ZTQ15_CHI', 'j20': 'Unit_XJU9_J20_CHI'}
units = {name: next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
                   and db.read(i).get('ClassNameForDebug') == internal and 'TextureForInterface' in db.read(i))
         for name, internal in names.items()}
edits = {}
for name, oid in units.items():
    unit = db.read(oid)
    icon = db.read(unit['TextureForInterface']['ref'])['FileName']
    entry = 'pc\\texture\\' + icon.removeprefix('GameData:/').lower().replace('/', '\\').removesuffix('.png') + '.tgv'
    new_entry = entry
    if name == 'j20':
        new_entry = r'pc\texture\assets\2d\interface\common\unitsicons\pact\zz_refined_j20.tgv'
    content = portrait(inner.get(entry), work / (name+'.jpg'), work / (name+'-card.png'))
    if new_entry in inner.entries:
        edits[new_entry] = content
    else:
        template = max(n for n in inner.entries if n.rsplit('\\', 1)[0] == new_entry.rsplit('\\', 1)[0])
        inner.add_sibling(inner_path, template, new_entry, content)
        inner = Edat(inner_path)
inner.write(work / 'updated.ppk', edits)
outer.write(work / 'ZZ_4.dat', {inner_member: (work/'updated.ppk').read_bytes()})
icon_oid = db.read(units['j20'])['TextureForInterface']['ref']
assert icon_oid != db.read(20690)['TextureForInterface']['ref']
new_path = 'GameData:/Assets/2D/Interface/Common/UnitsIcons/PACT/ZZ_REFINED_J20.png'
encoded = bytearray(encoded_field(db, icon_oid, 'FileName'))
struct.pack_into('<I', encoded, 4, len(db.s))
patched = replace_fields(source, {icon_oid: {'FileName': bytes(encoded)}}, [new_path])
assert database(patched).read(icon_oid)['FileName'] == new_path
archive.write(work/'NDF_Win.dat', {MEMBER: patched})
check = Edat(work/'updated.ppk')
assert all(check.get(key) == value for key, value in edits.items())
install('01-portraits', {'116084/130278/ZZ_4.dat': work/'ZZ_4.dat', '131544/NDF_Win.dat': work/'NDF_Win.dat'})
credits = []
for name in units:
    metadata = json.loads((work/(name+'.json')).read_text(encoding='utf8'))
    ext = metadata.get('extmetadata', {})
    author = re.sub('<[^>]+>', '', ext.get('Artist', {}).get('value', metadata.get('author', '')))
    license_name = ext.get('LicenseShortName', {}).get('value', metadata.get('license', ''))
    credits.append(f"- {name} 摄影 {author}，{license_name}。裁切、缩放、BC1 编码。[来源]({metadata['descriptionurl']})")
credit_path = ROOT/'development/mod/assets/CREDITS.md'
credit_block = '\n## 四单位照片立绘\n\n'+'\n'.join(credits)+'\n'
if credit_block not in credit_path.read_text(encoding='utf8'):
    with credit_path.open('a', encoding='utf8') as stream:
        stream.write(credit_block)
print('Installed four photographic portraits with independent J-20 icon')
