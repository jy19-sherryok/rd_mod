import json
from pathlib import Path
d=json.loads(Path('development/build/modeling/toolkit-workspace/wrd_workspace.json').read_text(encoding='utf8'))
print(type(d), list(d.keys())[:20])
for k,v in d.items():
    if k in ('files','data'): continue
    print(k, ':', json.dumps(v)[:300])
