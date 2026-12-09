import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
st=payload(c.call('gui_status'))
print('STATUS:', st.get('message'))
print('OUTCOME:', json.dumps(st.get('foreground_operation'), ensure_ascii=False)[:600])
data=payload(c.call('gui_reports'))
text=json.dumps(data, ensure_ascii=False)
open('reports-after-repack.json','w',encoding='utf8').write(json.dumps(data,ensure_ascii=False,indent=1))
import re
idx=[m.start() for m in re.finditer('weapon_effet_tag3|clone replay|unit-clone', text)]
seen=set()
for i in idx[:10]:
    seg=text[max(0,i-600):i+600]
    if seg[:100] in seen: continue
    seen.add(seg[:100])
    print('---')
    print(seg.replace('\\n',' ')[:1200])
