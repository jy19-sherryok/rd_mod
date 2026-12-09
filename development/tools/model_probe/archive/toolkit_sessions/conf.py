import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for tool in ('gui_confirmation','gui_status'):
    r=payload(c.call(tool))
    print(tool, json.dumps(r, ensure_ascii=False)[:900])
