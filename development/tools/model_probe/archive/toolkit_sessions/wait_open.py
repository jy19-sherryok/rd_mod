import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for i in range(120):
    s=payload(c.call('gui_context')); st=payload(c.call('gui_status'))
    if i%5==0:
        print(i, 'loaded=', bool(s.get('loaded_workspace')), 'game=', s.get('game_field'), 'state=', st.get('state'), st.get('message'))
    if s.get('loaded_workspace') and not st.get('busy') and not st.get('workspace_opening'):
        break
    time.sleep(5)
print('final', json.dumps({k:s.get(k) for k in ('loaded_workspace','game_field','active_mod')}, ensure_ascii=False))
