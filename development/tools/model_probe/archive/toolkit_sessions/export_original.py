import json
from toolkit_client import Client
def payload(r):
    d=r.get('structuredContent')
    if isinstance(d,str): return json.loads(d)
    if isinstance(d,dict): return d
    return json.loads(r.get('content',[{}])[0].get('text','{}'))
c=Client()
s=payload(c.call('gui_context')); rev=s['context_revision']
r=payload(c.call('gui_model_export_fbx', {'unit_index':2369,'object_id':20067,
  'path':'imports/ztz100/original_type_85_iii.fbx','expected_revision':rev}))
print(json.dumps({k:r.get(k) for k in ('status','error','message','path')}, ensure_ascii=False)[:500])
