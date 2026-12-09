import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztq15/space.json').read_text())
r=d[0]
print('dims', [round(v,4) for v in r['dimensions']])
for rig in r['rigs']:
    for b in rig['bones']:
        print(b['name'], [[round(v,3) for v in row] for row in b['world']])
