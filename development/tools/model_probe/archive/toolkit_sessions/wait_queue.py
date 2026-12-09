import json, time
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
for i in range(120):
    st=payload(c.call('gui_status'))
    qa=payload(c.call('gui_object_actions_status'))
    print(i, 'busy', st.get('busy'), 'queue', st.get('queued_operations'), 'reason', st.get('queue_wait_reason'),
          '| clone queued', qa.get('clone',{}).get('queued') if isinstance(qa.get('clone'),dict) else qa.get('queued'),
          'working', qa.get('clone',{}).get('working') if isinstance(qa.get('clone'),dict) else qa.get('working'))
    if not st.get('busy') and not st.get('queued_operations') and not st.get('queue_wait_reason'):
        break
    time.sleep(3)
