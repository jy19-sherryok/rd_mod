import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
m=payload(c.call('gui_mods_list'))
print('keys', list(m.keys()))
for row in m.get('mods', m.get('items', [])):
    print(json.dumps(row, ensure_ascii=False)[:300])
