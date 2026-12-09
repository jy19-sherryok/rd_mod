import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
c.call('gui_unit_select', {'unit_index':1155,'object_id':20690,'expected_revision':s['context_revision']})
for _ in range(30):
    time.sleep(2); s=payload(c.call('gui_context'))
    if s.get('selected_unit'): break
print('selected', s.get('selected_unit'))
