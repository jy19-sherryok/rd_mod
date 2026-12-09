import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/j20/j7-rig.json').read_text())
for row in d:
    if row['type']=='ARMATURE':
        print('bones', len(row['bones']))
        for b in row['bones']: print(' ', b['name'], 'parent', b['parent'])
    else:
        print(row['type'], row['name'], 'parent', row['parent'])
