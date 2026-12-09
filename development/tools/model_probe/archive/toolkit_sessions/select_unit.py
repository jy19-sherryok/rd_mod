import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'Type_85_III','limit':5}))
print('units:', json.dumps(u.get('items'), ensure_ascii=False)[:400])
item=u['items'][0]
s=payload(c.call('gui_context'))
r=payload(c.call('gui_unit_select', {'unit_index':item['unit_index'],'object_id':item['object_id'],'expected_revision':s['context_revision']}))
print('select err:', json.dumps(r.get('error'))[:300] if 'error' in r else 'ok')
for i in range(60):
    time.sleep(2)
    s=payload(c.call('gui_context'))
    if s.get('selected_unit'): break
m=payload(c.call('gui_model_state'))
print(json.dumps({k:m.get(k) for k in ('selected_unit','model_sources','preview_parts','lod_count','material_count')}, ensure_ascii=False))
