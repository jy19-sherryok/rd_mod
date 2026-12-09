"""Seal generated routing and candidate identity after a successful native build."""
import hashlib
import json
from pathlib import Path

stage = Path(__file__).resolve().parents[3]/'build/air-command/runtime'
routing = json.loads((stage/'routing.json').read_text(encoding='utf8'))
routing['dll_sha256'] = hashlib.sha256((stage/'air_command.wrgp.dll').read_bytes()).hexdigest()
(stage/'build.json').write_text(json.dumps(routing, indent=2), encoding='utf8')
