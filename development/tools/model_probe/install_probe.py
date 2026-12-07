"""Install the locally built M1 probe without starting the game.

Requires a before.json audit and a compiled controller in the audit directory.
Copies only new files, validates the extension/executable contract, and registers
the loader with the existing controller. Never overwrites retail data archives.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inside(base, relative):
    path = base / relative
    path.resolve().relative_to(base.resolve())
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, default=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon'))
    args = parser.parse_args()
    game = args.game.resolve()
    audit = ROOT / 'development/build/modeling/m1-injection'
    before = json.loads((audit / 'before.json').read_text(encoding='utf8'))
    if Path(before['game']).resolve() != game:
        raise ValueError('Backup belongs to another game directory')
    processes = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'],
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=True).stdout
    if b'wargame3.exe' in processes.lower():
        raise RuntimeError('Close WarGame3.exe before installing')
    bundle = ROOT / 'development/build/modeling/toolkit-workspace/mods/ztz85iia_model_probe/.dist'
    metadata = json.loads((bundle / 'mod.json').read_text(encoding='utf8'))
    if metadata['name'] != 'ztz85iia_model_probe' or metadata['delivery'] != 'replace':
        raise ValueError('Unexpected model package')
    extension = (bundle / 'blacktearemos_extensions.dll').read_bytes()
    start = extension.index(b'WRG-EXTENSION-MANIFEST/1\n')
    contract = dict(row.split('=', 1) for row in extension[start:].decode('ascii', errors='ignore').splitlines()[1:11])
    if digest(game / 'WarGame3.exe') != contract['game_sha256'].lower():
        raise ValueError('Extension targets a different game executable')
    if digest_bytes(extension[:int(contract['dll_size'])]) != contract['dll_sha256'].lower():
        raise ValueError('Extension image differs from its embedded manifest')
    loader = ROOT / 'development/tools/modeling/downloads/version.dll'
    if digest(loader) != '836af52ac6f2bb2eff0c7dcee0cf29abfb236cf6a057fa87e8eece23a042b7e7':
        raise ValueError('Loader differs from the verified official download')
    windows_dir = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetWindowsDirectoryW(windows_dir, len(windows_dir)):
        raise ctypes.WinError()
    real = Path(windows_dir.value) / 'SysWOW64/version.dll'
    for row in before['targets']:
        if row['exists'] and digest(game / row['path']) != row['sha256']:
            raise ValueError('Existing game file changed since backup: ' + row['path'])
    planned = [(bundle / rel, 'mods/ztz85iia_model_probe/' + rel)
               for rel in ['mod.json', 'blacktearemos_extensions.dll', *metadata['packs']]]
    planned += [(loader, 'version.dll'), (real, 'version_real.dll')]
    rows = []
    for source, rel in planned:
        target = inside(game, rel)
        expected = digest(source)
        if target.exists() and digest(target) != expected:
            raise ValueError('Refusing to overwrite an unknown file: ' + rel)
        rows.append({'path': rel, 'sha256': expected, 'size': source.stat().st_size})
    order = game / 'mods/load_order.txt'
    order_text = 'ztz85iia_model_probe\n'
    if order.exists() and order.read_text(encoding='utf8') != order_text:
        raise ValueError('Existing load order needs separate review')
    state_id = hashlib.sha256(str(game).upper().encode('utf8')).hexdigest()[:24]
    state = ROOT / 'controller-data/installs' / state_id
    profile = state / 'model-loader.xml'
    if profile.exists():
        raise ValueError('Loader is already registered; use the controller')
    # All preflight checks passed; retain each newly published path in the log.
    with (audit / 'install-events.jsonl').open('a', encoding='utf8') as log:
        for (source, rel), row in zip(planned, rows):
            target = inside(game, rel)
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                log.write(json.dumps({'intent': 'create', **row}) + '\n'); log.flush()
                with source.open('rb') as src, target.open('xb') as dst:
                    shutil.copyfileobj(src, dst); dst.flush(); os.fsync(dst.fileno())
            assert digest(target) == row['sha256'], rel
            log.write(json.dumps({'verified': True, **row}) + '\n'); log.flush()
    order.write_text(order_text, encoding='utf8')
    rows.append({'path': 'mods/load_order.txt', 'sha256': digest(order), 'size': order.stat().st_size})
    doc = ET.Element('modelLoader', schema='1', game=str(game), enabled='true')
    objects = state / 'objects'
    objects.mkdir(parents=True, exist_ok=True)
    for row in rows:
        if row['path'] in ('version.dll', 'version_real.dll'):
            cached = objects / row['sha256']
            if not cached.exists():
                shutil.copy2(game / row['path'], cached)
            assert digest(cached) == row['sha256']
            ET.SubElement(doc, 'file', path=row['path'], sha256=row['sha256'])
        else:
            ET.SubElement(doc, 'check', path=row['path'], sha256=row['sha256'])
    ET.indent(doc)
    ET.ElementTree(doc).write(profile, encoding='utf-8', xml_declaration=True)
    controller = ROOT / 'release/RDController.exe'
    shutil.copy2(controller, audit / 'RDController-before.exe')
    shutil.copy2(audit / 'RDController.exe', controller)
    completed = dict(game=str(game), installed=rows, controller_sha256=digest(controller),
                     profile=str(profile), game_launched=False)
    (audit / 'installed.json').write_text(json.dumps(completed, indent=2), encoding='utf8')
    print('INSTALLED:', len(rows), 'verified files; model loader registered with controller')


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


if __name__ == '__main__':
    main()
