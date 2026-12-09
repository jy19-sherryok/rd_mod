import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=c.call('gui_model_import_fbx', {'unit_index':2619,'object_id':127123,
  'path':'imports/j20/j20.fbx','scope':'whole_unit','expected_revision':s['context_revision']})
print('import raw:', json.dumps(r.get('structuredContent'), ensure_ascii=False)[:300])
for i in range(90):
    time.sleep(2)
    st=payload(c.call('gui_status'))
    if i%5==0: print('poll', i, st.get('message'), 'pending', st.get('model_import_pending'), 'busy', st.get('busy'))
    if not st.get('model_import_pending') and not st.get('busy') and not st.get('model_preparation_pending'): break
m=payload(c.call('gui_model_state'))
print('after', json.dumps({k:m.get(k) for k in ('model_sources','lod_count','preview_parts','material_count')}, ensure_ascii=False))
