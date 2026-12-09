import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context'))
print('ctx rev', s['context_revision'], 'source_session', s.get('source_session'))
prep=payload(c.call('gui_unit_clone_prepare', {'unit_index':1155,'object_id':20690,'target_stem':'J20_CHI','expected_revision':s['context_revision']}))
clone=prep['clone']; db_rev=prep.get('database_revision') or prep.get('current',{}).get('database_revision')
print('prep', clone, 'db_rev', db_rev)
s=payload(c.call('gui_context'))
r=payload(c.call('gui_unit_clone_commit', {
  'expected_revision':s['context_revision'],
  'database_revision':s.get('database_revision'),
  'source_name':'J7C_CHI','target_name':clone['target_name'],
  'source_session':s.get('source_session')}))
print('commit:', json.dumps({k:r.get(k) for k in ('accepted','queued','request_id','error')}, ensure_ascii=False))
for _ in range(120):
    time.sleep(2)
    st=payload(c.call('gui_object_actions_status'))
    if st.get('last_saved_name') or st.get('error'): break
print('status:', json.dumps({k:st.get(k) for k in ('queued','working','last_saved_name','error')}, ensure_ascii=False)[:500])
cf=payload(c.call('gui_context'))
print('selected', cf.get('selected_unit'), 'active_mod', cf.get('active_mod'))
