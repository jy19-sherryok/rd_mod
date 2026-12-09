import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context')); rev=s['context_revision']
r=payload(c.call('gui_workspace_open', {'expected_revision':rev}))
print('open err:', json.dumps(r.get('error'))[:300] if 'error' in r else 'ok')
for i in range(200):
    time.sleep(3)
    s=payload(c.call('gui_context'))
    st=payload(c.call('gui_status'))
    if not st.get('busy') and not st.get('workspace_opening') and s.get('loaded_workspace'):
        break
print(json.dumps({k:s.get(k) for k in ('active_mod','loaded_workspace','game_field','workspace_field','context_revision')}, ensure_ascii=False))
