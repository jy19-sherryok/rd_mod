import json
from toolkit_client import Client

def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
print(json.dumps(payload(c.call('gui_save_status')), ensure_ascii=False)[:1200])
