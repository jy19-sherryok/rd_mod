import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
u=payload(c.call('gui_units_list', {'query':'Type_85','limit':3}))
print('mod active:', payload(c.call('gui_context')).get('active_mod'))
units=payload(c.call('gui_units_list', {'query':'J7C','limit':5}))
print(json.dumps(units.get('items'), ensure_ascii=False)[:400])
