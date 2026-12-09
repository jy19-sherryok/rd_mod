import json
from toolkit_client import Client
c = Client()
for q in ('ZTZ', 'Type_85', '85'):
    r = c.call('gui_units_list', {'query': q, 'limit': 20})
    data = r.get('structuredContent', r)
    print('QUERY', q, 'total', data.get('total'))
    for item in data.get('items', [])[:20]:
        print('  ', json.dumps(item, ensure_ascii=False)[:300])
