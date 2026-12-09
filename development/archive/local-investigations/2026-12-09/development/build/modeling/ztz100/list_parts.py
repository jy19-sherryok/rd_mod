import json
from pathlib import Path

meta = json.loads(Path('development/build/modeling/ztz100/parts/parts.json').read_text(encoding='utf8'))
rows = sorted(meta, key=lambda p: -max(p['size']))
print('parts >= 0.10 long:')
for p in rows:
    if max(p['size']) < 0.10:
        break
    print(f"{p['index']:3d} {p['name'][:52]:52s} size={p['size']} tris={p['tris']}")
print('\nlargest planform area:')
for p in sorted(meta, key=lambda p: -(p['size'][0] * p['size'][1]))[:20]:
    print(f"{p['index']:3d} {p['name'][:52]:52s} size={p['size']} tris={p['tris']}")
