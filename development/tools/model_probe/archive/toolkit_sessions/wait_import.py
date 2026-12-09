import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for i in range(60):
    time.sleep(3)
    st=payload(c.call('gui_status'))
    qa=st.get('queued_operations')
    if i%4==0: print(i, st.get('busy'), st.get('message'), '| queue', qa)
    if not qa and not st.get('busy') and not st.get('model_import_pending') and not st.get('model_preparation_pending'):
        break
m=payload(c.call('gui_model_state'))
print('model:', json.dumps({k:m.get(k) for k in ('model_sources','lod_count','preview_parts','material_count')}, ensure_ascii=False))
