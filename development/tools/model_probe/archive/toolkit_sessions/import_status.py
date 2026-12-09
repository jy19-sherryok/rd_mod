import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
st=payload(c.call('gui_status'))
print('status:', st.get('message'), '|', json.dumps(st.get('foreground_operation'), ensure_ascii=False)[:400])
rep=payload(c.call('gui_reports'))
text=json.dumps(rep, ensure_ascii=False)
import re
for m in re.finditer(r'.{80}(import|FBX|model).{120}', text):
    seg=m.group(0)
    if 'FBX' in seg or 'import' in seg.lower(): print(seg[:260])
