import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
r=c.call('gui_unit_clone_commit', {
  'expected_revision':s['context_revision'],
  'database_revision':s.get('database_revision'),
  'source_name':'J7C_CHI','target_name':'XJU9_J20_CHI',
  'source_session':s.get('source_session')})
print('commit result:', json.dumps(r.get('structuredContent', r), ensure_ascii=False)[:600])
for _ in range(120):
    time.sleep(2)
    st=payload(c.call('gui_object_actions_status'))
    if st.get('last_saved_name') or st.get('error'): break
print('status:', json.dumps({k:st.get(k) for k in ('queued','working','last_saved_name','error')}, ensure_ascii=False)[:400])
s=payload(c.call('gui_context'))
print('selected', s.get('selected_unit'), 'rev', s.get('context_revision'))
