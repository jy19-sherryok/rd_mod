import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'J20','limit':5}))
item=u['items'][0]
print('unit', item)
s=payload(c.call('gui_context'))
c.call('gui_unit_select', {'unit_index':item['unit_index'],'object_id':item['object_id'],'expected_revision':s['context_revision']})
for _ in range(60):
    time.sleep(2); s=payload(c.call('gui_context'))
    if s.get('selected_unit'): break
print('selected', s.get('selected_unit'))
m=payload(c.call('gui_model_state'))
print('model', json.dumps({k:m.get(k) for k in ('model_sources','lod_count','preview_parts')}, ensure_ascii=False))
s=payload(c.call('gui_context'))
r=payload(c.call('gui_model_import_fbx', {'unit_index':item['unit_index'],'object_id':item['object_id'],
  'path':'imports/j20/j20.fbx','scope':'whole_unit','expected_revision':s['context_revision']}))
print('import:', json.dumps(r.get('error') or {k:r.get(k) for k in ('status','message')}, ensure_ascii=False)[:300])
for _ in range(60):
    time.sleep(2)
    st=payload(c.call('gui_status'))
    if not st.get('model_import_pending') and not st.get('busy'): break
m=payload(c.call('gui_model_state'))
print('after', json.dumps({k:m.get(k) for k in ('model_sources','lod_count','preview_parts','material_count')}, ensure_ascii=False))
