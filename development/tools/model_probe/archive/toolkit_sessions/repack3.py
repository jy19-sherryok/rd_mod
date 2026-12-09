import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
print('ctx:', json.dumps({k:s.get(k) for k in ('loaded_workspace','game_field','active_mod','context_revision')}, ensure_ascii=False))
st=payload(c.call('gui_status'))
print('status:', json.dumps({k:st.get(k) for k in ('busy','state','message')}, ensure_ascii=False))
for i in range(120):
    if not st.get('busy') and not st.get('workspace_opening'): break
    time.sleep(5); st=payload(c.call('gui_status'))
    if i%6==0: print('wait', i, st.get('busy'), st.get('message'))
s=payload(c.call('gui_context'))
r=payload(c.call('gui_mod_repack', {'name':'ztz99a_chi','expected_revision':s['context_revision']}))
print('repack:', json.dumps(r.get('error') or {k:r.get(k) for k in ('status','message')}, ensure_ascii=False)[:400])
if not r.get('error'):
    for i in range(600):
        time.sleep(3)
        st=payload(c.call('gui_status'))
        if not st.get('busy') and not st.get('queued_operations') and st.get('state')!='running': break
        if i%20==0: print('build', i, st.get('message'))
    print('final:', json.dumps({k:st.get(k) for k in ('busy','state','message')}, ensure_ascii=False))
