import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
m=payload(c.call('gui_model_state'))
print('model', json.dumps({k:m.get(k) for k in ('selected_unit','model_sources','lod_count','preview_parts','material_count','model_import_loading')}, ensure_ascii=False))
st=payload(c.call('gui_status'))
print('status', st.get('state'), st.get('message'), json.dumps(st.get('queued_operations'), ensure_ascii=False)[:200])
