import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/ztz100/build/build-inspect.json').read_text())
rows=sorted(d['rows'], key=lambda r:-r['hi'][2])
for r in rows[:8]:
    print(r['name'], r['tris'], 'lo',r['lo'],'hi',r['hi'])
print('--- widest')
for r in sorted(d['rows'], key=lambda r:-max(abs(r['lo'][1]),abs(r['hi'][1])))[:6]:
    print(r['name'], r['tris'], r['lo'], r['hi'])
