"""Read-only inventory of local artifacts and game installation; write audit files."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
TEXT_SOURCE = {'.py', '.cpp', '.h', '.ps1', '.cmd', '.wsd', '.md', '.json', '.xml', '.csv', '.txt'}
PRIVATE = {'.codex', '.agents', '.env', '.idea', '.vs', '.vscode'}
DEPLOYMENT_RECORDS = tuple(f'development/build/{name}/deployment.json' for name in
                           ['fpv', 'missile', 'deck-layout', 'country-probe', 'air-command', 'special-category',
                            'awacs', 'electronic-warfare', 'airborne-ew', 'firefighter', 'illumination',
                            'datalink', 'engineer', 'equipment-polish', 'datalink-revision',
                            'fpv-variants', 'weapon-targets'])


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def json_write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def inventory(paths, root, destination, full_hash):
    count = size = hashed = 0
    errors = []
    with destination.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['path', 'bytes', 'mtime_ns', 'sha256', 'coverage'])
        for path in paths:
            relative = path.relative_to(root).as_posix()
            try:
                before = path.stat()
                do_hash = full_hash or (path.suffix.lower() in TEXT_SOURCE and before.st_size <= 8 * 1024 * 1024)
                sha = digest(path) if do_hash else ''
                after = path.stat()
                coverage = 'sha256' if do_hash else 'metadata_only'
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise OSError('File changed during inventory')
                writer.writerow([relative, before.st_size, before.st_mtime_ns, sha, coverage])
                count += 1
                size += before.st_size
                hashed += bool(sha)
                if count % 10000 == 0:
                    print(f'{destination.name}: {count} files', flush=True)
            except OSError as error:
                errors.append({'path': relative, 'error': str(error)})
    return {'root': str(root), 'inventory': destination.name, 'files': count, 'bytes': size,
            'sha256_files': hashed, 'metadata_only_files': count - hashed, 'errors': errors}


def files(root):
    for folder, directories, filenames in os.walk(root, followlinks=False):
        directories[:] = sorted(d for d in directories if d != '.git')
        for name in sorted(filenames):
            yield Path(folder) / name


def record_configuration(game, out, result, game_hashes):
    """Copy small deployment definitions and reconcile known retail modifications."""
    result['configuration_snapshots'] = []
    selected = [(p, Path('game') / p.relative_to(game)) for p in (game / 'mods').glob('*/mod.json')]
    selected += [(game / 'mods' / name, Path('game/mods') / name)
                 for name in ['load_order.txt', 'patcher_version.txt']]
    selected += [(p, Path('controller') / p.parent.name / p.name)
                 for p in (ROOT / 'controller-data/installs').glob('*/model-loader.xml')]
    selected += [(ROOT / name, Path('repository') / name) for name in [
        'release/manifest.xml', *DEPLOYMENT_RECORDS,
        'development/build/shoreline-lab/installed-audit.json']]
    receipts = list((ROOT / 'development/build/shoreline-lab').glob('install-*/receipt.json'))
    if receipts:
        receipt = max(receipts, key=lambda p: p.stat().st_mtime_ns)
        selected.append((receipt, Path('repository') / receipt.relative_to(ROOT)))
        data = json.loads(receipt.read_text(encoding='utf-8'))
        result['map_deployment_record'] = {'source': receipt.relative_to(ROOT).as_posix(),
                                           'enabled': data.get('enabled'), 'files': []}
        for target, expected in data.get('files', {}).items():
            target = Path(target)
            actual = digest(target) if target.is_file() else None
            result['map_deployment_record']['files'].append({'target': str(target),
                'expected': expected['sha256'], 'actual': actual, 'matches': actual == expected['sha256'],
                'backup': expected.get('backup')})
    for source, relative in selected:
        if not source.is_file():
            continue
        target = out / 'configuration' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        result['configuration_snapshots'].append({'source': str(source),
            'snapshot': target.relative_to(out).as_posix(), 'sha256': digest(target)})
    manifest = ROOT / 'release/manifest.xml'
    result['controller_release_checks'] = []
    if manifest.is_file():
        release = ET.parse(manifest).getroot()
        for entry in release.findall('file'):
            relative = entry.get('path')
            actual = game_hashes.get(relative)
            result['controller_release_checks'].append({'path': relative,
                'release_version': release.get('version'), 'expected_modified': entry.get('modified'),
                'actual': actual, 'matches_release': actual == entry.get('modified')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, default=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon'))
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    game, out = args.game.resolve(), args.out.resolve()
    if not (game / 'WarGame3.exe').is_file():
        raise SystemExit('Game executable missing; refusing an incomplete installation audit')
    out.mkdir(parents=True, exist_ok=True)
    result = {'schema': 1, 'captured_utc': datetime.now(timezone.utc).isoformat(),
              'policy': 'Source and records in Git; binaries, caches, backups and private settings remain local.',
              'limits': ['Retail baseline comparison covers only the three previously verified original archives.',
                         'Ignored repository artifacts use metadata plus SHA-256 for text/source files up to 8 MiB.',
                         'Personal settings and credentials are excluded; no tokens or save contents are copied.'],
              'inventories': {}, 'loader_checks': [], 'retail_checks': [], 'deployment_records': []}
    print('Hashing every game installation file...', flush=True)
    result['inventories']['game'] = inventory(files(game), game, out / 'game-files.csv', True)
    raw = subprocess.check_output(['git', 'ls-files', '--others', '--ignored', '--exclude-standard', '-z'], cwd=ROOT)
    ignored = []
    private_count = 0
    for name in raw.split(b'\0'):
        if not name:
            continue
        relative = Path(name.decode('utf-8'))
        if any(part in PRIVATE for part in relative.parts) or relative.name.startswith('.env'):
            private_count += 1
            continue
        ignored.append(ROOT / relative)
    print(f'Inventorying {len(ignored)} ignored local artifacts...', flush=True)
    result['inventories']['ignored_repository'] = inventory(ignored, ROOT, out / 'local-artifacts.csv', False)
    result['private_paths_excluded'] = private_count
    profile_root = Path(os.environ.get('USERPROFILE', str(Path.home())))
    external = {'saved_game': profile_root / 'Saved Games/EugenSystems/WarGame3',
                'legacy_controller': profile_root / 'AppData/Local/RDModController'}
    for label, folder in external.items():
        if folder.exists():
            result['inventories'][label] = inventory(files(folder), folder, out / f'{label}-files.csv', True)
        else:
            result['inventories'][label] = {'root': str(folder), 'exists': False}
    map_source = ROOT / 'development/build/modeling/toolkit-workspace/imports/shoreline_lab/ShorelineLab'
    if map_source.is_dir():
        result['inventories']['shoreline_authoring_source'] = inventory(
            files(map_source), map_source, out / 'shoreline-authoring-files.csv', True)
    game_hashes = {}
    with (out / 'game-files.csv').open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            game_hashes[row['path']] = row['sha256']
    config = json.loads((ROOT / 'development/config/game_sources.json').read_text(encoding='utf-8'))
    for item in config['files']:
        actual = game_hashes.get(item['path'])
        result['retail_checks'].append({'path': item['path'], 'expected': item['sha256'], 'actual': actual,
                                        'matches_original': actual == item['sha256']})
    for profile in sorted((ROOT / 'controller-data/installs').glob('*/model-loader.xml')):
        source = ET.parse(profile).getroot()
        for item in source:
            relative = item.get('path')
            if not relative:
                continue
            actual = game_hashes.get(relative)
            result['loader_checks'].append({'path': relative, 'kind': item.tag, 'expected': item.get('sha256'),
                                             'actual': actual, 'matches': actual == item.get('sha256')})
    load_order = game / 'mods/load_order.txt'
    result['load_order'] = load_order.read_text(encoding='utf-8-sig').splitlines() if load_order.exists() else []
    for relative in DEPLOYMENT_RECORDS:
        source = ROOT / relative
        if not source.exists():
            continue
        record = json.loads(source.read_text(encoding='utf-8'))
        entry = {'record': relative, 'status': record.get('status'), 'files': []}
        for target, state in record.get('files', {}).items():
            path = Path(target)
            if path.is_relative_to(game):
                scope = 'game'
                relative_target = path.relative_to(game).as_posix()
                actual = game_hashes.get(relative_target)
            elif path.is_relative_to(ROOT):
                scope = 'repository'
                relative_target = path.relative_to(ROOT).as_posix()
                actual = digest(path) if path.is_file() else None
            else:
                continue
            backup = Path(state['backup']) if state.get('backup') else None
            entry['files'].append({'scope': scope, 'path': relative_target, 'recorded_installed': state.get('installed'),
                                   'actual': actual, 'matches_record': actual == state.get('installed'),
                                   'backup': str(backup) if backup else None,
                                   'backup_exists': backup.is_file() if backup else False})
        result['deployment_records'].append(entry)
    record_configuration(game, out, result, game_hashes)
    result['completed_utc'] = datetime.now(timezone.utc).isoformat()
    json_write(out / 'external-state.json', result)
    for label, data in result['inventories'].items():
        print(label, data.get('files', 0), 'files;', len(data.get('errors', [])), 'errors', flush=True)
    mismatches = [x for x in result['loader_checks'] if not x['matches']]
    errors = [x for data in result['inventories'].values() for x in data.get('errors', [])]
    print('Loader mismatches:', len(mismatches), '; inventory errors:', len(errors), flush=True)
    if mismatches or errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
