"""Queue a Toolkit repack of the working mod and follow its progress."""

import json
import time

from toolkit_client import Client


def payload(result):
    data = result.get('structuredContent')
    if isinstance(data, str):
        return json.loads(data)
    if isinstance(data, dict):
        return data
    return json.loads(result.get('content', [{}])[0].get('text', '{}'))


client = Client()
state = payload(client.call('gui_context'))
result = payload(client.call('gui_mod_repack', {'name': 'ztz99a_chi',
                                                'expected_revision': state['context_revision']}))
print('repack:', json.dumps(result, ensure_ascii=False)[:600])
for _ in range(600):
    time.sleep(3)
    status = payload(client.call('gui_status'))
    if not status.get('busy') and not status.get('queued_operations') and status.get('state') != 'running':
        break
print('final:', json.dumps({k: status.get(k) for k in ('busy', 'state', 'message')}, ensure_ascii=False))
