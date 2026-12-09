import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'Buford','limit':5}))
print(json.dumps(u.get('items'), ensure_ascii=False)[:500])
item=u['items'][0]
s=payload(c.call('gui_context'))
c.call('gui_unit_select', {'unit_index':item['unit_index'],'object_id':item['object_id'],'expected_revision':s['context_revision']})
for _ in range(40):
    time.sleep(2); s=payload(c.call('gui_context'))
    if s.get('selected_unit'): break
print('selected', s.get('selected_unit'))
prep=payload(c.call('gui_unit_clone_prepare', {'unit_index':item['unit_index'],'object_id':item['object_id'],'target_stem':'ZTQ15_CHI','expected_revision':s['context_revision']}))
print('prep:', json.dumps(prep.get('clone'), ensure_ascii=False)[:400])
