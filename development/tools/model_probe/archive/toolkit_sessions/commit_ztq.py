import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=c.call('gui_unit_clone_commit', {'expected_revision':s['context_revision'],'database_revision':s.get('database_revision'),
  'source_name':'M8_Buford','target_name':'XJU9_ZTQ15_CHI','source_session':s.get('source_session')})
print('commit:', json.dumps(r.get('structuredContent'), ensure_ascii=False)[:300])
for _ in range(90):
    time.sleep(2)
    st=payload(c.call('gui_object_actions_status'))
    if st.get('last_saved_name') or st.get('error'): break
print('status:', json.dumps({k:st.get(k) for k in ('last_saved_name','error')}, ensure_ascii=False))
s=payload(c.call('gui_context'))
print('selected', s.get('selected_unit'))
