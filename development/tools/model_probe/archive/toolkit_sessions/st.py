import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
st=payload(c.call('gui_status'))
print(st.get('state'), '|', st.get('message'), '|', json.dumps(st.get('queued_operations'), ensure_ascii=False)[:200])
print(json.dumps(st.get('foreground_operation'), ensure_ascii=False)[:400])
