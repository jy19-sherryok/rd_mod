"""FPV visual asset work: compact access to the existing Toolkit bridge."""
import json
import sys
from toolkit_client import Client


def payload(result):
    value = result.get('structuredContent')
    if value is None:
        value = json.loads(result['content'][0]['text'])
    return json.loads(value) if isinstance(value, str) else value


if __name__ == '__main__':
    client = Client()
    if sys.argv[1] == 'tools':
        print('\n'.join(client.tools()))
    elif sys.argv[1] == 'schema':
        print(json.dumps(client.schema(sys.argv[2]), ensure_ascii=False, indent=2))
    elif sys.argv[1] == 'confirm-cleanup':
        context = payload(client.call('gui_context'))
        result=payload(client.call('gui_confirmation_respond', {
            'kind':'cleanup','accept':True,'expected_revision':context['context_revision']}))
        print(json.dumps({k:v for k,v in result.items() if k not in ('current','performance')},indent=2))
    elif sys.argv[1] in ('reopen', 'repack'):
        context = payload(client.call('gui_context'))
        args = {'expected_revision': context['context_revision']}
        if sys.argv[1]=='repack': args['name']=context['active_mod']
        result = payload(client.call('gui_mod_repack' if sys.argv[1]=='repack' else 'gui_workspace_open', args))
        print(json.dumps({k: v for k, v in result.items() if k not in ('current','performance')},indent=2))
    elif sys.argv[1] == 'export-selected':
        context = payload(client.call('gui_context'))
        unit = payload(client.call('gui_unit_inspect'))
        result = payload(client.call('gui_model_export_fbx', {
            'unit_index': unit['unit_index'], 'object_id': unit['object_id'],
            'path': sys.argv[2], 'expected_revision': context['context_revision']}))
        print(json.dumps({k: v for k, v in result.items() if k not in ('current', 'performance')}, indent=2))
    elif sys.argv[1] == 'import-selected':
        context = payload(client.call('gui_context'))
        unit = payload(client.call('gui_unit_inspect'))
        assert unit['unit_name_draft'] == 'XJU9_FPV_Visual_CHI', unit['name']
        result = payload(client.call('gui_model_import_fbx', {
            'unit_index': unit['unit_index'], 'object_id': unit['object_id'],
            'path': sys.argv[2], 'scope': 'whole_unit',
            'expected_revision': context['context_revision']}))
        print(json.dumps({k: v for k, v in result.items() if k not in ('current', 'performance')}, indent=2))
    else:
        result = payload(client.call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}))
        print(json.dumps({k: v for k, v in result.items() if k not in ('current', 'performance', 'contract')},
                         ensure_ascii=False, indent=2))
