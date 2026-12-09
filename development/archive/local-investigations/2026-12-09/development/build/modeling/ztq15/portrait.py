"""Create the ZTQ-15 unit icon from the store-page screenshot and install it.

Adds a new texture entry to the nested portrait archive and a new FileName
string to the NDF string table, then repoints the cloned unit's icon.
"""

import hashlib
import os
import struct
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, pack_ndf, replace_sections
from reader import DB
from scenario import portrait

GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
STAGE = ROOT / 'development/build/modeling/ztq15/deploy'
STAGE.mkdir(parents=True, exist_ok=True)

# 1. Crop the store-page screenshot around the model viewer.
page = Image.open(ROOT / 'development/build/modeling/ztq15/page-clean.png').convert('RGB')
crop = page.crop((700, 430, 1320, 850))
card = crop.resize((656, 336), Image.Resampling.LANCZOS)
card.save(STAGE / 'ztq15-card.png')

# 2. Encode the portrait with the retail M8 AGS card as the format template.
outer_path = ACTIVE / '116084/130278/ZZ_4.dat'
outer = Edat(outer_path)
inner_member = r'pc\texture\pack\commoninterface.ppk'
inner_path = STAGE / 'commoninterface-original.ppk'
inner_path.write_bytes(outer.get(inner_member))
inner = Edat(inner_path)
template_name = r'pc\texture\assets\2d\interface\common\unitsicons\otan\zippo.tgv'
template = inner.get(template_name)
new_name = 'zz_xju9_ztq15_chi.tgv'
tgv = portrait(template, STAGE / 'ztq15-card.png', STAGE / 'ztq15-card-preview.png')
new_entry = r'pc\texture\assets\2d\interface\common\unitsicons\otan\zz_xju9_ztq15_chi.tgv'
if new_entry in inner.entries:
    print('icon entry already present, replacing texture')
    inner_path2 = STAGE / 'inner-copy.ppk'
    inner_path2.write_bytes(inner_path.read_bytes())
    inner2 = Edat(inner_path2)
    inner2.write(inner_path2, {new_entry: tgv})
    assert Edat(inner_path2).get(new_entry) == tgv, 'portrait replacement mismatch'
    outer_mod = STAGE / 'ZZ_4.dat'
    outer.write(outer_mod, {inner_member: inner_path2.read_bytes()})
else:
    pact_entries = sorted(n for n in inner.entries if 'unitsicons' in n and '\\otan\\' in n)
    print('otan entries', len(pact_entries), 'last', pact_entries[-1])
    assert new_entry > pact_entries[-1]
    inner_path2 = STAGE / 'inner-copy.ppk'
    inner_path2.write_bytes(inner_path.read_bytes())
    inner2 = Edat(inner_path2)
    inner2.add_sibling(inner_path2, template_name, new_entry, tgv)
    verify = Edat(inner_path2)
    assert verify.get(new_entry) == tgv, 'portrait entry mismatch'
    outer_mod = STAGE / 'ZZ_4.dat'
    outer.write(outer_mod, {inner_member: inner_path2.read_bytes()})
print('portrait archive staged', outer_mod)

# 3. Add the icon path string to the NDF and repoint the unit icon object.
candidate = ACTIVE / '131544/NDF_Win.dat'
member = r'pc\ndf\patchable\gfx\everything.ndfbin'
archive = Edat(candidate)
data, sections = unpack_ndf(archive.get(member))
db = DB({name: bytes(data[offset:offset + size]) for name, (offset, size) in sections.items()})
unit_id = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_ZTQ15_CHI')
unit = db.read(unit_id)
icon_id = unit['TextureForInterface']['ref']
print('unit', unit_id, 'icon object', icon_id, db.read(icon_id)['FileName'])

new_path = b'GameData:/Assets/2D/Interface/Common/UnitsIcons/OTAN/ZZ_XJU9_ZTQ15_CHI.png'
strg_offset, strg_size = sections['STRG']
strg = bytearray(data[strg_offset:strg_offset + strg_size])
new_index = len(db.s)
strg.extend(struct.pack('<I', len(new_path)) + new_path)
data2 = replace_sections(data, sections, {'STRG': bytes(strg)})
data2, sections2 = unpack_ndf(pack_ndf(data2))
db2 = DB({name: bytes(data2[offset:offset + size]) for name, (offset, size) in sections2.items()})
spans = {}
db2.decode(icon_id, spans)
start, end = spans['FileName']
print('icon FileName span', start, end, 'kind', struct.unpack_from('<I', db2.o[icon_id], start)[0])
objects = list(db2.o)
patched = bytearray(objects[icon_id])
struct.pack_into('<I', patched, start + 4, new_index)
objects[icon_id] = bytes(patched)
sep = b'\xab' * 4
obje = sep.join(objects) + sep
data3 = replace_sections(data2, sections2, {'OBJE': obje})
ndf_member = pack_ndf(data3)
staged_ndf_dir = STAGE / '131544'
staged_ndf_dir.mkdir(parents=True, exist_ok=True)
archive.write(staged_ndf_dir / 'NDF_Win.dat', {member: ndf_member})
check = Edat(staged_ndf_dir / 'NDF_Win.dat')
raw3, parts3 = unpack_ndf(check.get(member))
db3 = DB({n: bytes(raw3[o:o + s]) for n, (o, s) in parts3.items()})
print('new icon:', db3.read(icon_id)['FileName'], 'expected index', new_index, 'count', len(db3.s))
assert db3.read(icon_id)['FileName'].endswith('ZZ_XJU9_ZTQ15_CHI.png')

if '--install' not in sys.argv:
    print('dry run')
    raise SystemExit(0)

import shutil
import xml.etree.ElementTree as ET

for source, target in ((outer_mod, outer_path), (staged_ndf_dir / 'NDF_Win.dat', ACTIVE / '131544/NDF_Win.dat')):
    backup = STAGE / ('before-' + target.name)
    backup.write_bytes(target.read_bytes())
    temp = target.with_name(target.name + '.ztq15-stage')
    temp.write_bytes(source.read_bytes())
    os.replace(temp, target)
    print('installed', target.relative_to(GAME))

profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
tree = ET.parse(profile)
for check in tree.getroot().findall('check'):
    for rel in ('116084/130278/ZZ_4.dat', '131544/NDF_Win.dat'):
        if check.get('path') == 'mods/ztz85iia_model_probe/' + rel:
            digest = hashlib.sha256((ACTIVE / rel).read_bytes()).hexdigest()
            check.set('sha256', digest)
ET.indent(tree)
tree.write(profile, encoding='utf-8', xml_declaration=True)
print('registration updated')






