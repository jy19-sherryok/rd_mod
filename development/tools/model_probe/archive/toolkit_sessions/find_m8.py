import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for q in ('M8','AGS'):
    u=payload(c.call('gui_units_list', {'query':q,'limit':10}))
    print('==',q)
    for item in u.get('items',[])[:10]: print('  ', json.dumps(item, ensure_ascii=False))
