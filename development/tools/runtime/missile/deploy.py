"""Separately install/restore a sealed local HJ-9 candidate; never launch the game."""
import argparse
import datetime
import json
import os
from pathlib import Path
import sys
import subprocess
import xml.etree.ElementTree as ET
from build_data import ROOT, ACTIVE, digest
from seal_candidate import STAGE, source_hashes
from verify_data import GAME, EXE_HASH, verify_hooks
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snapshot_store import snapshot, stage_copy

STATE = STAGE/'deployment.json'
PROFILE = ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
SMOKE_STATE = ROOT/'development/logs/smoke-self-capture/installed.json'
FPV_STATE = ROOT/'development/build/fpv/deployment.json'


def replace(source, target):
    temporary = target.with_name(target.name+'.hj9-stage')
    stage_copy(source, temporary)
    if digest(temporary) != digest(source):
        raise RuntimeError('Staged hash mismatch')
    os.replace(temporary, target)


def apply_transaction(mapping, checkpoint, final_status='installed'):
    records = {}
    for index, (target, source) in enumerate(mapping.items()):
        backup = checkpoint/f'{index}-{target.name}'
        original = snapshot(target, backup)
        records[str(target)] = {'backup':str(backup), 'original':original, 'installed':digest(source)}
    pending = {'status':'pending', 'checkpoint':str(checkpoint), 'files':records}
    transaction = checkpoint/'transaction.json'
    transaction.write_text(json.dumps(pending, indent=2), encoding='utf8')
    replaced = []
    try:
        for target, source in mapping.items():
            # Detect concurrent edits after the snapshot, before replacing a file.
            if digest(target) != records[str(target)]['original']:
                raise RuntimeError(f'External change during installation: {target}')
            replace(source, target); replaced.append(target)
        if any(digest(Path(p)) != info['installed'] for p,info in records.items()):
            raise RuntimeError('Installed hash mismatch')
        pending['status'] = final_status
        staged_state = checkpoint/'installed-state.json'
        staged_state.write_text(json.dumps(pending, indent=2), encoding='utf8')
        replace(staged_state, STATE)
    except BaseException:
        for target in reversed(replaced):
            replace(Path(records[str(target)]['backup']), target)
        raise
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install','restore'))
    args = parser.parse_args()
    processes = subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH'], text=True)
    if 'wargame3.exe' in processes.lower():
        raise RuntimeError('Exit game before deployment')
    if digest(GAME/'WarGame3.exe') != EXE_HASH:
        raise RuntimeError('Unsupported executable')
    state = json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else None
    if state and state['status'] == 'installed':
        for target,info in state['files'].items():
            if digest(Path(target)) != info['installed']:
                raise RuntimeError(f'External change: {target}')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    checkpoint = STAGE/'checkpoints'/stamp
    if args.action == 'restore':
        if not state or state['status'] != 'installed':
            raise RuntimeError('No active HJ-9 deployment')
        mapping = {Path(p):Path(info['backup']) for p,info in state['files'].items()}
        for p,info in state['files'].items():
            if digest(Path(info['backup'])) != info['original']:
                raise RuntimeError(f'Backup changed: {p}')
        checkpoint.mkdir(parents=True)
        apply_transaction(mapping, checkpoint, 'restored')
        print('Restored pre-HJ-9 data, runtime and registrations'); return
    if state and state['status'] == 'installed':
        raise RuntimeError('Restore the current HJ-9 checkpoint before installing a new candidate')
    report = json.loads((STAGE/'data/report.json').read_text(encoding='utf8'))
    manifest = json.loads((STAGE/'candidate.json').read_text(encoding='utf8'))
    for path,key in ((STAGE/'data/NDF_Win.dat','ndf_sha256'),
                     (STAGE/'runtime/smoke_capture.wrgp.dll','runtime_sha256'),
                     (STAGE/'data/report.json','report_sha256')):
        if digest(path) != manifest[key]: raise RuntimeError(f'Candidate changed: {path}')
    if source_hashes() != manifest['source_hashes']: raise RuntimeError('Rebuild after source changes')
    verify_hooks(GAME/'WarGame3.exe')
    ndf = ACTIVE/'131544/NDF_Win.dat'
    runtime = ACTIVE/'smoke_capture.wrgp.dll'
    if digest(ndf) != report['source_sha256'] or digest(runtime) != report['runtime_source_sha256']:
        raise RuntimeError('Current mod changed since the candidate was built')
    checkpoint.mkdir(parents=True)
    mapping = {ndf:STAGE/'data/NDF_Win.dat', runtime:STAGE/'runtime/smoke_capture.wrgp.dll'}
    tree = ET.parse(PROFILE)
    for target,source in mapping.items():
        relative = target.relative_to(GAME).as_posix()
        node = tree.getroot().find(f"check[@path='{relative}']")
        if node is None: raise RuntimeError(f'Missing runtime registration: {relative}')
        if node.get('sha256').lower() != digest(target): raise RuntimeError('Stale controller registration')
        node.set('sha256', digest(source))
    tree.write(checkpoint/'profile.xml', encoding='utf-8', xml_declaration=True)
    smoke = json.loads(SMOKE_STATE.read_text(encoding='utf-8-sig'))
    if smoke['sha256'].lower() != digest(runtime): raise RuntimeError('Stale runtime registration')
    smoke.update(sha256=digest(mapping[runtime]).upper(), fpv=True, hj9=True)
    (checkpoint/'smoke-state.json').write_text(json.dumps(smoke, indent=2), encoding='utf8')
    mapping[PROFILE] = checkpoint/'profile.xml'
    mapping[SMOKE_STATE] = checkpoint/'smoke-state.json'
    # FPV shares this runtime. Update its hash ledger in the same transaction,
    # keeping its original restoration objects. HJ-9 restore restores the ledger.
    fpv = json.loads(FPV_STATE.read_text(encoding='utf8'))
    if fpv['status'] != 'installed': raise RuntimeError('Combined FPV runtime is not active')
    for target,source in mapping.items():
        info = fpv['files'].get(str(target))
        if not info or info['installed'] != digest(target): raise RuntimeError(f'Stale FPV ledger: {target}')
        info['installed'] = digest(source)
    (checkpoint/'fpv-state.json').write_text(json.dumps(fpv, indent=2), encoding='utf8')
    mapping[FPV_STATE] = checkpoint/'fpv-state.json'
    installed = apply_transaction(mapping, checkpoint)
    print(json.dumps({'status':installed['status'], 'checkpoint':str(checkpoint),
                      'ndf_sha256':digest(ndf), 'runtime_sha256':digest(runtime)}, indent=2))


if __name__ == '__main__':
    main()
