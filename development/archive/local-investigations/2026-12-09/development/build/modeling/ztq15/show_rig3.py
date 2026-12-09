import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztq15/rig3.json').read_text())
for row in d:
    if row['type']=='ARMATURE':
        names=[b['name'] for b in row['bones']]
        print('bones', len(names))
        print([n for n in names if 'Chenille' in n])
        break
