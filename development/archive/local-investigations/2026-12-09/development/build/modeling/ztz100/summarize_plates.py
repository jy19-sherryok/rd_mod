import json
from pathlib import Path

d = json.loads(Path('development/build/modeling/ztz100/plates/plates.json').read_text(encoding='utf8'))
for plate in sorted(d):
    rows = [r for r in d[plate]['objects'] if 'lo' in r]
    rows.sort(key=lambda r: -((r['hi'][0] - r['lo'][0]) * (r['hi'][1] - r['lo'][1])))
    print('===', plate, 'objects', len(rows))
    for r in rows[:14]:
        size = [round(r['hi'][i] - r['lo'][i], 4) for i in range(3)]
        print(f"  {r['tris']:7d} {r['name'][:46]:46s} size={size} lo={r['lo']} mats={r['mats']}")
