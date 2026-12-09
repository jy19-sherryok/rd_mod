import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
c.call('gui_unit_select', {'unit_index':1155,'object_id':20690,'expected_revision':s['context_revision']})
for _ in range(60):
    time.sleep(2)
    s=payload(c.call('gui_context'))
    if s.get('selected_unit'): break
print('selected', s.get('selected_unit'))
s=payload(c.call('gui_context'))
r=payload(c.call('gui_model_export_fbx', {'unit_index':1155,'object_id':20690,
  'path':'imports/j20/original_j7c.fbx','expected_revision':s['context_revision']}))
print('export:', json.dumps(r.get('error') or {k:r.get(k) for k in ('status','message')}, ensure_ascii=False)[:300])
