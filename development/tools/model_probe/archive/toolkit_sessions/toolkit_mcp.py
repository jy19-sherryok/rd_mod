"""Minimal stdio MCP client for the running WGRD Toolkit GUI."""

import json
import subprocess
import sys
from pathlib import Path

WORKSPACE = Path('development/build/modeling/toolkit-workspace').resolve()
session = [p for p in WORKSPACE.glob('.cache/gui-mcp-*.json') if not p.name.endswith('.client.json')][0]
EXE = Path('development/tools/modeling/wgrd-toolkit-0.13.6/wgrd-gui.exe').resolve()

process = subprocess.Popen([str(EXE), '--internal-mcp-stdio', '--internal-mcp-session', str(session)],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           encoding='utf-8', errors='replace')
STATE = {'id': 0}


def send(method, params=None):
    STATE['id'] += 1
    message = {'jsonrpc': '2.0', 'id': STATE['id'], 'method': method, 'params': params or {}}
    process.stdin.write(json.dumps(message) + '\n')
    process.stdin.flush()
    while True:
        line = process.stdout.readline()
        if not line:
            raise RuntimeError('MCP server closed stdout: ' + process.stderr.read()[:2000])
        line = line.strip()
        if not line:
            continue
        try:
            reply = json.loads(line)
        except json.JSONDecodeError:
            continue
        if reply.get('id') == STATE['id']:
            return reply


if __name__ == '__main__':
    print(send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                              'clientInfo': {'name': 'rd-mod', 'version': '1'}}))
    tools = send('tools/list')
    for tool in tools['result']['tools']:
        print(tool['name'], '-', (tool.get('description') or '')[:90])
