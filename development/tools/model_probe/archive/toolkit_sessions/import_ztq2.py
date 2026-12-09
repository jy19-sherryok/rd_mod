import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'ZTQ15','limit':3}))
item=u['items'][0]; print(item)
s=payload(c.call('gui_context'))
if s.get('selected_unit')!=item['unit_index']:
    c.call('gui_unit_select', {'unit_index':item['unit_index'],'object_id':item['object_id'],'expected_revision':s['context_revision']})
    for _ in range(40):
        time.sleep(2); s=payload(c.call('gui_context'))
        if s.get('selected_unit'): break
s=payload(c.call('gui_context'))
r=c.call('gui_model_import_fbx', {'unit_index':item['unit_index'],'object_id':item['object_id'],
  'path':'imports/ztq15/ztq15.fbx','scope':'whole_unit','expected_revision':s['context_revision']})
print('import:', json.dumps(r.get('structuredContent'), ensure_ascii=False)[:200])
