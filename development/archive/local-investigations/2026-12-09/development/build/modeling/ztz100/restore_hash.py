import xml.etree.ElementTree as ET
from pathlib import Path
p=Path('controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml')
tree=ET.parse(p); root=tree.getroot()
orig='01088dbcbfb00b5d82f3ec9cf798fd73b373581bcf3bd9ef6d5f00e136d772f8'
for c in root.findall('check'):
    if c.get('path')=='mods/load_order.txt': c.set('sha256', orig)
ET.indent(tree); tree.write(p, encoding='utf-8', xml_declaration=True)
print('restored')
