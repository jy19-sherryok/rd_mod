import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztz100/rig-readback.json').read_text(encoding='utf8'))
for row in d:
    if row['type']=='ARMATURE':
        names=[b['name'] for b in row['bones']]
        print('bones', len(names))
        print([n for n in names if 'tir' in n.lower() or 'fx' in n.lower() or 'canon' in n.lower() or 'tourelle' in n.lower()])
    elif row['type']=='MESH':
        print('mesh', row['name'], 'parent', row['parent'])
