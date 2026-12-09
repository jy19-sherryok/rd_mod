import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for i in range(120):
    st=payload(c.call('gui_status'))
    if i%8==0: print(i, st.get('busy'), st.get('state'), (st.get('message') or '')[:120])
    if not st.get('busy') and st.get('state') in ('completed','failed') and not st.get('queued_operations'):
        break
    time.sleep(5)
print('FINAL', st.get('state'), '|', (st.get('message') or '')[:300])
