import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context')); rev=s['context_revision']
print('open:', json.dumps(payload(c.call('gui_workspace_open', {'expected_revision':rev})).get('error'))[:200])
for i in range(200):
    time.sleep(3)
    s=payload(c.call('gui_context')); st=payload(c.call('gui_status'))
    if s.get('loaded_workspace') and not st.get('busy') and not st.get('workspace_opening'): break
print('ctx:', json.dumps({k:s.get(k) for k in ('game_field','loaded_workspace','active_mod','context_revision')}, ensure_ascii=False))
r=payload(c.call('gui_mod_repack', {'name':'ztz99a_chi','expected_revision':s['context_revision']}))
err=r.get('error')
print('repack:', 'OK ' + json.dumps({k:r.get(k) for k in ('status','message')}, ensure_ascii=False)[:200] if not err else json.dumps(err)[:300])
if not err:
    for i in range(400):
        time.sleep(3)
        st=payload(c.call('gui_status'))
        if not st.get('busy') and not st.get('queued_operations') and st.get('state')!='running': break
    print('final:', json.dumps({k:st.get(k) for k in ('busy','state','message')}, ensure_ascii=False))
