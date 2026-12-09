import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=payload(c.call('gui_confirmation_respond', {'kind':'cleanup','accept':True,'expected_revision':s['context_revision']}))
print('respond:', json.dumps(r.get('error') or {k:r.get(k) for k in ('status','message')}, ensure_ascii=False)[:300])
for i in range(600):
    time.sleep(3)
    st=payload(c.call('gui_status'))
    if i%20==0: print('build', i, st.get('state'), st.get('message'))
    if not st.get('busy') and not st.get('queued_operations') and st.get('state') not in ('running','queued'):
        break
print('final:', json.dumps({k:st.get(k) for k in ('busy','state','message')}, ensure_ascii=False))
