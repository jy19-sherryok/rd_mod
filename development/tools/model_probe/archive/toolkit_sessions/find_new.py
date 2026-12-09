import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'J20','limit':10}))
print(json.dumps(u.get('items'), ensure_ascii=False)[:800])
m=payload(c.call('gui_model_state'))
print('model:', json.dumps({k:m.get(k) for k in ('selected_unit','model_sources','lod_count','preview_parts')}, ensure_ascii=False))
