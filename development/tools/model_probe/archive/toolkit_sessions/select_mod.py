import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=payload(c.call('gui_mod_select', {'name':'ztz99a_chi','expected_revision':s['context_revision']}))
print('select err:', json.dumps(r.get('error'))[:300] if 'error' in r else 'ok')
for i in range(100):
    time.sleep(3)
    s=payload(c.call('gui_context')); st=payload(c.call('gui_status'))
    if s.get('active_mod')=='ztz99a_chi' and not st.get('busy'):
        break
print(json.dumps({k:s.get(k) for k in ('active_mod','selected_unit','context_revision')}, ensure_ascii=False))
m=payload(c.call('gui_model_state'))
print(json.dumps({k:m.get(k) for k in ('model_sources','preview_parts','lod_count','material_count')}, ensure_ascii=False))
