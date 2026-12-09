import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for i in range(30):
    time.sleep(2)
    st=payload(c.call('gui_status'))
    if not st.get('busy') and not st.get('queued_operations') and not st.get('model_import_pending'):
        break
print('status', st.get('state'), st.get('message'), json.dumps(st.get('queued_operations'), ensure_ascii=False)[:200])
m=payload(c.call('gui_model_state'))
print('model', json.dumps({k:m.get(k) for k in ('model_sources','lod_count','preview_parts')}, ensure_ascii=False))
