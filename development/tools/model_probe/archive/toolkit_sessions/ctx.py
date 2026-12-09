import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context')); st=payload(c.call('gui_status'))
print(json.dumps({k:s.get(k) for k in ('loaded_workspace','active_mod')}, ensure_ascii=False), st.get('state'), st.get('message'))
