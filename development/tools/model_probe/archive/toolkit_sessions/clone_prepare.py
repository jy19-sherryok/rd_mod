import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=payload(c.call('gui_unit_clone_prepare', {'unit_index':1155,'object_id':20690,'target_stem':'J20_CHI','expected_revision':s['context_revision']}))
print('prepare:', json.dumps(r, ensure_ascii=False)[:1500])
