import json
from pathlib import Path

meta = {p['index']: p for p in json.loads(
    Path('development/build/modeling/ztz100/parts/parts.json').read_text(encoding='utf8'))}
for index in (53, 21, 69, 34, 0, 1, 120, 11, 13, 49, 46, 43, 37, 36):
    p = meta[index]
    print(f"{index:3d} {p['name'][:50]:50s} lo={p['lo']} hi={p['hi']} size={p['size']} tris={p['tris']}")
