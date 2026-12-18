"""Import a prepared FBX through the Toolkit bridge and checkpoint its report."""
from pathlib import Path
import json
import sys
import time
from toolkit_client import Client, WORKSPACE
from refinement_io import STAGE
from strip_pilots import clean_file


def payload(result):
    data = result.get('structuredContent')
    if isinstance(data, str):
        return json.loads(data)
    return data or json.loads(result['content'][0]['text'])


query, path = sys.argv[1:]
client = Client()
units = payload(client.call('gui_units_list', {'query': query, 'limit': 10}))['items']
assert len(units) == 1, units
unit = units[0]
context = payload(client.call('gui_context'))
print(payload(client.call('gui_unit_select', {k: unit[k] for k in ('unit_index', 'object_id')} | {'expected_revision': context['context_revision']})).get('error'), flush=True)
for _ in range(120):
    time.sleep(1)
    status = payload(client.call('gui_status'))
    if not status.get('busy') and not status.get('model_loading'):
        break
context = payload(client.call('gui_context'))
selected = payload(client.call('gui_unit_inspect'))
assert selected['name'] == unit['name']
unit['object_id'] = selected['object_id']
mod = context['active_mod']
assert mod and Path(mod).name == mod
result = payload(client.call('gui_model_import_fbx', {k: unit[k] for k in ('unit_index', 'object_id')} | {'expected_revision': context['context_revision'], 'path': path, 'scope': 'whole_unit'}))
assert not result.get('error'), result
print('IMPORT', result.get('error') or result.get('status'), flush=True)
for i in range(240):
    time.sleep(1)
    status = payload(client.call('gui_status'))
    if i > 5 and not any(status.get(k) for k in ('busy', 'queued_operations', 'model_import_pending', 'model_preparation_pending', 'definition_saves_pending')):
        break
model = payload(client.call('gui_model_state'))
assert not any(status.get(k) for k in ('busy', 'model_import_pending', 'definition_saves_pending')), status
name = unit['name'].removeprefix('Descriptor_')
names = {name, 'Unit_' + name}
sources = [p for p in (WORKSPACE/'mods'/mod/'source/units').glob('*.unit.wsd')
           if any(f"ClassNameForDebug : t07 = '{name}'" in p.read_text(encoding='utf8') for name in names)]
assert len(sources) == 1, f'Cannot uniquely locate imported unit source: {sources}'
removed = clean_file(sources[0])
if removed:
    context = payload(client.call('gui_context'))
    result = payload(client.call('gui_mod_select', {
        'name': sources[0].relative_to(WORKSPACE/'mods').parts[0],
        'expected_revision': context['context_revision']}))
    assert not result.get('error'), result
print('PILOTS_REMOVED', removed, flush=True)
(STAGE / (query+'-import.json')).write_text(json.dumps({'unit': unit, 'status': status, 'model': model}, indent=2), encoding='utf8')
print('DONE', status.get('state'), status.get('message'), model.get('preview_parts'), flush=True)
