import json
from pathlib import Path
links=json.loads(Path('development/build/modeling/ztz100/auto/links.json').read_text(encoding='utf8'))
keys=['Cube.205','Cube.181','Cylinder.063','Cube.191','Cube.166','Cube.171','Cube.186','x_root']
for k in keys:
    rows=[r for r in links if k in r['a'] or k in r['b']]
    print('==',k,len(rows))
    for r in rows[:12]:
        print(f"  {r['fraction']:.2f} {r['score']:5d}/{r['vertices_b']:5d} sh={r['shared']:3d} {r['a'][:34]} <- {r['b'][:34]}")
