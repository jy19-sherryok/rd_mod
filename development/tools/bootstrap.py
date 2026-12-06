"""Prepare a local source mirror and catalogue without altering the game."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

DEV = Path(__file__).resolve().parents[1]
MIRROR = DEV / 'build/source-game'
CATALOGUE = DEV / 'baseline/131544/RedDragon_131544.sqlite'


def digest(path):
    try:
        with path.open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()
    except FileNotFoundError:
        return None


def sources(item, game):
    relative, expected = item['path'], item['sha256']
    yield MIRROR / relative
    if game:
        yield game / relative
    stores = [DEV.parent / 'controller-data/installs']
    local = os.environ.get('LOCALAPPDATA')
    if local:
        stores.append(Path(local) / 'RDModController/installs')
    profile = os.environ.get('USERPROFILE')
    if profile:
        stores.append(Path(profile) / 'AppData/Local/RDModController/installs')
    for installs in stores:
        if installs.is_dir():
            for store in installs.iterdir():
                if store.is_dir():
                    yield store / 'objects' / expected


def catalogue_valid(expected):
    if not CATALOGUE.exists():
        return False
    try:
        with sqlite3.connect(f'file:{CATALOGUE.as_posix()}?mode=ro', uri=True) as con:
            row = con.execute("select value from meta where key='ndf_container_sha256'").fetchone()
            return bool(row and row[0] == expected and con.execute('select count(*) from units where factory_raw is not null').fetchone()[0] > 0)
    except sqlite3.DatabaseError:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, help='Directory containing WarGame3.exe')
    parser.add_argument('--check', action='store_true', help='Read-only local readiness check')
    parser.add_argument('--rebuild-catalogue', action='store_true')
    args = parser.parse_args()
    config = json.loads((DEV / 'config/game_sources.json').read_text(encoding='utf-8'))
    game = args.game or Path(os.environ.get('WGRD_GAME_DIR', r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon'))
    for item in config['files']:
        target = MIRROR / item['path']
        if digest(target) == item['sha256']:
            print('VERIFIED', item['path'])
            continue
        if args.check:
            parser.error('Missing or mismatched source: ' + str(target) + '. Run bootstrap without --check.')
        found = next((p for p in sources(item, game) if digest(p) == item['sha256']), None)
        if found is None:
            parser.error('No verified original source for ' + item['path'] + '. The installed build may differ, or the controller original backup is missing.')
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + '.tmp')
        shutil.copyfile(found, tmp)
        if digest(tmp) != item['sha256']:
            raise RuntimeError('Copied source digest differs: ' + str(found))
        os.replace(tmp, target)
        print('PREPARED', item['path'])
    ready = catalogue_valid(config['files'][0]['sha256'])
    if args.check:
        if not ready:
            parser.error('Local catalogue is missing or mismatched. Run bootstrap without --check.')
        print('READY: original archives and catalogue; game installation untouched.')
        return
    env = dict(os.environ, WGRD_GAME_DIR=str(MIRROR), PYTHONIOENCODING='utf-8')
    if not ready or args.rebuild_catalogue:
        subprocess.run([sys.executable, str(DEV / 'tools/audit/build.py')], env=env, check=True)
        built = DEV / 'build/audit-131544/RedDragon_131544.sqlite'
        CATALOGUE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(built, CATALOGUE)
        if not catalogue_valid(config['files'][0]['sha256']):
            raise RuntimeError('Generated catalogue failed baseline verification')
    portraits = DEV / 'build/editor/assets'
    if not portraits.is_dir() or not any(portraits.glob('*.webp')):
        subprocess.run([sys.executable, str(DEV / 'tools/editor/assets.py')], env=env, check=True)
    print('READY: open RDDataEditor.cmd. Custom portrait originals are prepared separately; see development/docs/SETUP.md.')


if __name__ == '__main__':
    main()
