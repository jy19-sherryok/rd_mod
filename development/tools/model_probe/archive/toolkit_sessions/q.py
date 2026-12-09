import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
st=payload(c.call('gui_status'))
print('queue', st.get('queued_operations'), 'reason', st.get('queue_wait_reason'), 'msg', st.get('message'))
