import hashlib, json, xml.etree.ElementTree as ET
from pathlib import Path
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
profile=Path('controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml')
root=ET.parse(profile).getroot()
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
bad=[]
for check in root.findall('check'):
    rel=check.get('path'); expected=check.get('sha256')
    p=GAME/rel
    if not p.exists(): bad.append((rel,'MISSING')); continue
    actual=digest(p)
    if actual!=expected: bad.append((rel, actual[:12]+' != '+expected[:12]))
print('checks', len(root.findall('check')), 'mismatch', len(bad))
for b in bad: print(b)
