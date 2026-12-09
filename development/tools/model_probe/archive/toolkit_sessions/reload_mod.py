import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
def select(name):
    s=payload(c.call('gui_context'))
    r=payload(c.call('gui_mod_select', {'name':name,'expected_revision':s['context_revision']}))
    for _ in range(60):
        time.sleep(2)
        s=payload(c.call('gui_context'))
        if s.get('active_mod')==name: return s
    return s
print('switch1', select('arsenal_edits').get('active_mod'))
print('switch2', select('ztz99a_chi').get('active_mod'))
