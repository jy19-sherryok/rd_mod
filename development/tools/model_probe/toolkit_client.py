"""Small client for the WGRD Toolkit GUI MCP bridge (stdio)."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKSPACE = ROOT / 'development/build/modeling/toolkit-workspace'
EXE = ROOT / 'development/tools/modeling/wgrd-toolkit-0.13.6/wgrd-gui.exe'


def session_file():
    sessions = [p for p in WORKSPACE.glob('.cache/gui-mcp-*.json')
                if not p.name.endswith('.client.json')]
    if os.environ.get('WGRD_TOOLKIT_SESSION'):
        return Path(os.environ['WGRD_TOOLKIT_SESSION'])
    return max(sessions, key=lambda p: p.stat().st_mtime_ns)


class Client:
    def __init__(self):
        self.process = subprocess.Popen(
            [str(EXE), '--internal-mcp-stdio', '--internal-mcp-session', str(session_file())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', errors='replace')
        self.sequence = 0
        self.send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                                 'clientInfo': {'name': 'rd-mod', 'version': '1'}})
        self.notify('notifications/initialized')

    def send(self, method, params=None, notify=False):
        self.sequence += 1
        message = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
        if not notify:
            message['id'] = self.sequence
        self.process.stdin.write(json.dumps(message) + '\n')
        self.process.stdin.flush()
        if notify:
            return None
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError('bridge closed: ' + self.process.stderr.read()[:2000])
            try:
                reply = json.loads(line)
            except json.JSONDecodeError:
                continue
            if reply.get('id') == self.sequence:
                if 'error' in reply:
                    raise RuntimeError(json.dumps(reply['error'])[:4000])
                return reply['result']

    def notify(self, method, params=None):
        return self.send(method, params, notify=True)

    def tools(self):
        cursor, names = None, []
        while True:
            result = self.send('tools/list', {'cursor': cursor} if cursor else {})
            names.extend(tool['name'] for tool in result['tools'])
            cursor = result.get('nextCursor')
            if not cursor:
                return names

    def schema(self, name):
        cursor = None
        while True:
            result = self.send('tools/list', {'cursor': cursor} if cursor else {})
            for tool in result['tools']:
                if tool['name'] == name:
                    return tool
            cursor = result.get('nextCursor')
            if not cursor:
                raise KeyError(name)

    def call(self, name, arguments=None):
        return self.send('tools/call', {'name': name, 'arguments': arguments or {}})


if __name__ == '__main__':
    client = Client()
    command = sys.argv[1] if len(sys.argv) > 1 else 'context'
    if command == 'tools':
        print('\n'.join(client.tools()))
    elif command == 'schema':
        print(json.dumps(client.schema(sys.argv[2]), indent=1))
    elif command == 'call':
        arguments = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(client.call(sys.argv[2], arguments), ensure_ascii=False)[:8000])
    else:
        print(json.dumps(client.call('gui_context'), ensure_ascii=False)[:6000])
