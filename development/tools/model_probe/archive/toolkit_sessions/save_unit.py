import json, time
from toolkit_client import Client

def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
state=payload(c.call('gui_context'))
rev=state['context_revision']
r=c.call('gui_unit_save', {'unit_index':2369, 'object_id':20067, 'expected_revision':rev})
print('save:', json.dumps(payload(r), ensure_ascii=False)[:600])
for _ in range(30):
    time.sleep(1)
    s=payload(c.call('gui_status'))
    if not s.get('busy') and not s.get('definition_saves_pending') and not s.get('definition_saves_busy'):
        break
print('status:', json.dumps({k:s.get(k) for k in ('busy','definition_saves_busy','definition_saves_pending','state')}))
