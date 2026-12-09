"""Export the donor ZTZ-100 model and import the prepared replacement FBX."""

import json
import shutil
import time
from pathlib import Path

from toolkit_client import Client, WORKSPACE, ROOT

UNIT_INDEX = 2369
OBJECT_ID = 20067
IMPORT_DIR = WORKSPACE / 'imports/ztz100'
IMPORT_DIR.mkdir(parents=True, exist_ok=True)
SOURCE_FBX = ROOT / 'development/build/modeling/ztz100/build/ztz100.fbx'
TARGET_FBX = IMPORT_DIR / 'ztz100.fbx'


def payload(result):
    data = result.get('structuredContent')
    if isinstance(data, str):
        return json.loads(data)
    if isinstance(data, dict):
        return data
    return json.loads(result.get('content', [{}])[0].get('text', '{}'))


def wait_idle(client, timeout=180):
    for _ in range(timeout):
        state = payload(client.call('gui_status'))
        if not state.get('busy') and not state.get('model_import_pending') and not state.get('model_preparation_pending'):
            return state
        time.sleep(1)
    return state


client = Client()
state = payload(client.call('gui_context'))
revision = state['context_revision']
print('revision', revision)

export = payload(client.call('gui_model_export_fbx', {
    'unit_index': UNIT_INDEX, 'object_id': OBJECT_ID,
    'path': 'imports/ztz100/original_type_85_iii.fbx',
    'expected_revision': revision}))
print('export:', json.dumps({k: export.get(k) for k in ('status', 'error', 'message')}, ensure_ascii=False)[:400])

shutil.copy2(SOURCE_FBX, TARGET_FBX)
print('copied', TARGET_FBX, TARGET_FBX.stat().st_size)

state = payload(client.call('gui_context'))
revision = state['context_revision']
result = payload(client.call('gui_model_import_fbx', {
    'unit_index': UNIT_INDEX, 'object_id': OBJECT_ID,
    'path': 'imports/ztz100/ztz100.fbx', 'scope': 'whole_unit',
    'expected_revision': revision}))
print('import:', json.dumps(result, ensure_ascii=False)[:1200])

state = wait_idle(client)
model = payload(client.call('gui_model_state'))
print('model:', json.dumps({k: model.get(k) for k in (
    'selected_unit', 'model_sources', 'selected_lod', 'lod_count', 'preview_parts',
    'model_import_loading', 'material_count', 'material_drafts')}, ensure_ascii=False)[:1200])

