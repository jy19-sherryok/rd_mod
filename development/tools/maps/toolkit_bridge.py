"""Call a documented tool on the running Toolkit GUI; keep full local receipts."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'development/tools/model_probe'))
import toolkit_client as toolkit


def unpack(reply):
    text = '\n'.join(item['text'] for item in reply.get('content', []) if item.get('type') == 'text')
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {'text': text, 'isError': reply.get('isError', False)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool')
    parser.add_argument('--arguments-file', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--session', type=Path, help='Explicit session descriptor for an already open GUI.')
    parser.add_argument('--wait', action='store_true', help='Keep this bridge connected until queued GUI work settles.')
    parser.add_argument('--quiet', action='store_true', help='Save the full receipt without printing its body.')
    args = parser.parse_args()
    config = json.loads((toolkit.EXE.parent / 'wrd_toolkit.json').read_text(encoding='utf-8'))
    session = (args.session or toolkit.WORKSPACE / config['mcp']['session']).resolve()
    if not session.is_file():
        raise RuntimeError('No configured running Toolkit GUI session')
    toolkit.session_file = lambda: session
    client = toolkit.Client()
    try:
        arguments = json.loads(args.arguments_file.read_text(encoding='utf-8')) if args.arguments_file else {}
        if args.tool in ('resources/list', 'resources/templates/list', 'resources/read'):
            reply = client.send(args.tool, arguments)
            value = reply
        else:
            schema = client.schema(args.tool)
            if 'expected_revision' in schema['inputSchema'].get('required', []) and 'expected_revision' not in arguments:
                context = unpack(client.call('gui_context'))
                arguments['expected_revision'] = context['context_revision']
            reply = client.call(args.tool, arguments)
            value = unpack(reply)
        folder = ROOT / 'development/build/shoreline-lab/receipts'
        folder.mkdir(parents=True, exist_ok=True)
        target = args.output or folder / f'{time.time_ns()}-{args.tool.replace("/", "-")}.json'
        target.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        brief = {k: v for k, v in value.items() if k not in ('current', 'performance')}
        if args.tool == 'gui_map_import_state' and brief.get('inspection'):
            inspection = brief['inspection']
            brief['inspection'] = {k: v for k, v in inspection.items() if k not in ('inputs', 'components', 'source')}
            brief['inspection']['components'] = [{k:v for k,v in component.items() if k!='files'} for component in inspection.get('components',[])]
        if not args.quiet:print(json.dumps(brief, ensure_ascii=False)[:12500])
        print('Receipt:', target)
        if args.wait and (value.get('accepted') or value.get('state') in ('queued', 'accepted', 'running')):
            deadline = time.monotonic() + 50
            while time.monotonic() < deadline:
                time.sleep(0.5)
                status = unpack(client.call('gui_status'))
                if not status.get('busy') and not status.get('queued_operations') and not status.get('workspace_opening'):
                    check_path = target.with_name(target.stem + '-settled.json')
                    check_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
                    print('Settled:', json.dumps({k: v for k, v in status.items() if k not in ('current', 'performance')}, ensure_ascii=False)[:5000])
                    break
        if reply.get('isError'):
            raise SystemExit(1)
    finally:
        client.process.terminate()


if __name__ == '__main__':
    main()
