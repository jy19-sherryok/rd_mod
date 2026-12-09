import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztq15/rig.json').read_text())
for row in d:
    if row['type']!='ARMATURE':
        print(row['type'], row['name'], 'parent', row['parent'], 'dims', [round(v,3) for v in row.get('dimensions',[])])
