import xml.etree.ElementTree as ET
from pathlib import Path
p=Path('controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml')
tree=ET.parse(p); root=tree.getroot()
import hashlib
actual=hashlib.sha256(Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\load_order.txt').read_bytes()).hexdigest()
for check in root.findall('check'):
    if check.get('path')=='mods/load_order.txt':
        check.set('sha256', actual)
ET.indent(tree); tree.write(p, encoding='utf-8', xml_declaration=True)
print('updated', actual)
