import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/j20/space-j7c.json').read_text())
r=d[0]
print('dims', [round(v,4) for v in r['dimensions']])
for rig in r['rigs']:
    print('rig', rig['name'])
    for b in rig['bones']: print(' ', b['name'], [[round(v,3) for v in row] for row in b['world']])
