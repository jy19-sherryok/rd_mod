"""Open the workspace and repack the mod in one bridge session."""

import json
import sys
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
if not state.get('loaded_workspace'):
    print('opening workspace...', flush=True)
    client.call('gui_workspace_open', {'expected_revision': state['context_revision']})
    for _ in range(200):
        time.sleep(3)
        state = payload(client.call('gui_context'))
        status = payload(client.call('gui_status'))
        if state.get('loaded_workspace') and not status.get('busy'):
            break
        if status.get('state') == 'failed':
            print('open failed:', status.get('message'), flush=True)
            break
print('workspace:', state.get('loaded_workspace'), 'mod:', state.get('active_mod'), flush=True)
if not state.get('loaded_workspace'):
    raise SystemExit(1)
if state.get('active_mod') != 'ztz99a_chi':
    client.call('gui_mod_select', {'name': 'ztz99a_chi', 'expected_revision': state['context_revision']})
    for _ in range(60):
        time.sleep(2)
        state = payload(client.call('gui_context'))
        if state.get('active_mod') == 'ztz99a_chi':
            break
print('active mod:', state.get('active_mod'), flush=True)
if '--repack' in sys.argv:
    result = payload(client.call('gui_mod_repack', {'name': 'ztz99a_chi',
                                                    'expected_revision': state['context_revision']}))
    print('repack:', json.dumps(result.get('error') or result.get('status'), ensure_ascii=False)[:400], flush=True)
    for _ in range(600):
        time.sleep(3)
        status = payload(client.call('gui_status'))
        if not status.get('busy') and not status.get('queued_operations') and status.get('state') != 'running':
            break
    print('final:', json.dumps({k: status.get(k) for k in ('busy', 'state', 'message')}, ensure_ascii=False), flush=True)
