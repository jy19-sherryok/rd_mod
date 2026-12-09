import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
c.call('gui_mod_select', {'name':'ztz99a_chi','expected_revision':s['context_revision']})
for _ in range(60):
    time.sleep(2); s=payload(c.call('gui_context'))
    if s.get('active_mod')=='ztz99a_chi': break
print('mod', s.get('active_mod'))
for q in ('M8','AGS'):
    u=payload(c.call('gui_units_list', {'query':q,'limit':10}))
    print('==',q)
    for item in u.get('items',[])[:8]: print('  ', json.dumps(item, ensure_ascii=False))
