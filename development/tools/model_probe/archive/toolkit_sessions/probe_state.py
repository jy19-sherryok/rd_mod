import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_status'))
print(json.dumps({k:s.get(k) for k in ('busy','state','message','workspace_opening')}, ensure_ascii=False))
print(json.dumps(s.get('foreground_operation'), ensure_ascii=False)[:600])
