import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztq15/rig.json').read_text())
for row in d:
    if row['type']=='ARMATURE':
        names=[b['name'] for b in row['bones']]
        print('bones', len(names))
        for n in names: print(' ', n)
        break
