import json
from pathlib import Path
for name in ('space-original.json','space-toolkit.json'):
    d=json.loads(Path('development/build/modeling/ztz100/'+name).read_text())
    for r in d:
        print(name, Path(r['source']).name, [round(v,4) for v in r['dimensions']])
        for rig in r['rigs']:
            for b in rig['bones']:
                print('  ', b['name'], [[round(v,3) for v in row] for row in b['world']])
