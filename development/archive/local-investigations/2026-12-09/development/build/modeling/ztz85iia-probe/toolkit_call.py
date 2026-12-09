import json
import subprocess
import sys
from pathlib import Path

root = Path.cwd()
exe = root / 'development/tools/modeling/wgrd-toolkit-0.13.6/wgrd-gui.exe'
cache = root / 'development/build/modeling/toolkit-workspace/.cache'
session = max((f for f in cache.glob('gui-mcp-*.json') if not f.name.endswith('.client.json')),
              key=lambda f: f.stat().st_mtime)
process = subprocess.Popen([str(exe), '--internal-mcp-stdio', '--internal-mcp-session', str(session)],
                           cwd=exe.parent, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def send(method, params, request_id=None):
    request = {'jsonrpc': '2.0', 'method': method, 'params': params}
    if request_id is not None:
        request['id'] = request_id
    process.stdin.write(json.dumps(request) + '\n')
    process.stdin.flush()
    if request_id is not None:
        return json.loads(process.stdout.readline())


send('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {},
                   'clientInfo': {'name': 'rd-model-audit', 'version': '1.0'}}, 1)
send('notifications/initialized', {})


def call(name, arguments=None):
    response = send('tools/call', {'name': name, 'arguments': arguments or {}}, 2)
    if 'error' in response:
        raise RuntimeError(response['error'])
    return json.loads(response['result']['content'][0]['text'])


if __name__ == '__main__':
    tool, *arguments = sys.argv[1:]
    args = dict(v.split('=', 1) for v in arguments)
    args = {name: int(value) if value.isdecimal() else value for name, value in args.items()}
    if args.get('expected_revision') == 'current':
        args['expected_revision'] = call('gui_context')['context_revision']
    result = call(tool, args)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    process.stdin.close()
    process.wait(timeout=5)
