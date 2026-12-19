"""Build/install/restore only the armored deck rules on the current local mod."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent/'fpv'))
from build_data import Editor, Edat, MEMBER, ROOT
from deck_rules import armored_deck_patches
from scenario import edit_objects
import deploy as fpv_deploy
from snapshot_store import snapshot

STAGE = ROOT/'development/build/deck-layout'
STATE = STAGE/'deployment.json'
NDF = fpv_deploy.ACTIVE/'131544/NDF_Win.dat'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def optional_digest(path):
    return digest(path) if path is not None and path.exists() else None


def transaction(mapping, status):
    if any(source is not None and not source.is_file() for source in mapping.values()):
        raise FileNotFoundError('Deployment candidate missing')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    checkpoint = STAGE/'checkpoints'/stamp
    checkpoint.mkdir(parents=True)
    records = {}
    for index, (target, source) in enumerate(mapping.items()):
        backup = checkpoint/f'{index}-{target.name}'
        original = snapshot(target, backup) if target.exists() else None
        if original is None:
            backup = None
        records[str(target)] = dict(backup=str(backup) if backup else None,
                                   original=original, installed=optional_digest(source))
    pending = dict(status='pending', checkpoint=str(checkpoint), files=records)
    (checkpoint/'transaction.json').write_text(json.dumps(pending, indent=2), encoding='utf8')
    replaced = []
    try:
        for target, source in mapping.items():
            if optional_digest(target) != records[str(target)]['original']:
                raise RuntimeError(f'Concurrent edit: {target}')
            if source is None:
                target.unlink(missing_ok=True)
            else:
                fpv_deploy.replace(source, target)
            replaced.append(target)
        if any(optional_digest(Path(p)) != r['installed'] for p, r in records.items()):
            raise RuntimeError('Installed hash mismatch')
        pending['status'] = status
        STATE.write_text(json.dumps(pending, indent=2), encoding='utf8')
    except BaseException:
        for target in reversed(replaced):
            backup = records[str(target)]['backup']
            if backup is None:
                target.unlink(missing_ok=True)
            else:
                fpv_deploy.replace(Path(backup), target)
        raise
    print(json.dumps(dict(status=status, checkpoint=str(checkpoint)), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'install', 'restore'])
    args = parser.parse_args()
    STAGE.mkdir(parents=True, exist_ok=True)
    if args.action == 'build':
        archive = Edat(NDF)
        before = Editor(archive.get(MEMBER)).db
        options = json.loads((ROOT/'development/mod/combat_changes.json').read_text(encoding='utf8'))['armored_deck']
        patches = armored_deck_patches(before, options)
        changes = []
        packed = edit_objects(archive.get(MEMBER), {'armored_deck': options}, changes)
        output = STAGE/'NDF_Win.dat'
        archive.write(output, {MEMBER: packed})
        readback = Edat(output)
        assert all(archive.get(n) == readback.get(n) for n in archive.entries if n != MEMBER)
        after = Editor(readback.get(MEMBER)).db
        changed = [i for i in range(len(before.o)) if before.o[i] != after.o[i]]
        expected_changes = [p['object'] for p in patches
                            if any(v['before'] != v['after'] for v in p['fields'].values())]
        assert changed == expected_changes
        armor_id = patches[0]['object']
        armor = after.read(armor_id)
        manager = next(after.read(i) for i in range(len(after.o)) if after.cls(i) == 'TShowRoomDeckRuleManager')
        discounts, extra_slots = dict(armor['ActivationCost']), dict(armor['SlotsAvailable'])
        for category, costs in manager['DefaultCostMatrix']:
            assert [max(0 if category == 12 else 1, c+discounts[category]) for c in costs] == [1]*9
        assert all(n+extra_slots[k] == 9 for k,n in manager['DefaultSlotMatrix'])
        assert manager['DefaultActivationPoints']+armor['ActivationPoints'] >= 81
        assert armor['ExperienceBonus'] == before.read(armor_id)['ExperienceBonus']
        report = dict(source_sha256=digest(NDF), ndf_sha256=digest(output),
                      changed_objects=changed, options=options, changes=changes,
                      status='offline-candidate-not-installed')
        (STAGE/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        print(json.dumps(report, indent=2))
        return
    awacs=ROOT/'development/build/awacs/deployment.json'
    if awacs.exists() and json.loads(awacs.read_text(encoding='utf8'))['status']=='installed':
        raise RuntimeError('Restore awacs first, then change the deck layer')
    special_state = ROOT/'development/build/special-category/deployment.json'
    if special_state.exists() and json.loads(special_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore special_category first, then change the deck layer')
    air_state = ROOT/'development/build/air-command/deployment.json'
    if air_state.exists() and json.loads(air_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore air_command first, then change the deck layer')
    country_state = ROOT/'development/build/country-probe/deployment.json'
    if country_state.exists() and json.loads(country_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore country_probe first, then change the deck layer')
    processes = subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'], text=True)
    if 'wargame3.exe' in processes.lower():
        raise RuntimeError('Exit game before deployment')
    if digest(fpv_deploy.GAME/'WarGame3.exe') != fpv_deploy.EXE_HASH:
        raise RuntimeError('Unsupported executable')
    if args.action == 'restore':
        state = json.loads(STATE.read_text(encoding='utf8'))
        if state['status'] != 'installed':
            raise RuntimeError('No active deck layout deployment')
        for target, info in state['files'].items():
            if digest(Path(target)) != info['installed'] or digest(Path(info['backup'])) != info['original']:
                raise RuntimeError(f'External change: {target}')
        transaction({Path(p): Path(r['backup']) for p,r in state['files'].items()}, 'restored')
        return
    if STATE.exists() and json.loads(STATE.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore the current deck layout before installing again')
    report = json.loads((STAGE/'report.json').read_text(encoding='utf8'))
    if digest(NDF) != report['source_sha256'] or digest(STAGE/'NDF_Win.dat') != report['ndf_sha256']:
        raise RuntimeError('Rebuild after source/candidate changes')
    fpv = json.loads(fpv_deploy.STATE.read_text(encoding='utf8'))
    if fpv['status'] != 'installed':
        raise RuntimeError('Expected active FPV deployment')
    for target, info in fpv['files'].items():
        if digest(Path(target)) != info['installed']:
            raise RuntimeError(f'Stale FPV ledger: {target}')
    tree = ET.parse(fpv_deploy.PROFILE)
    node = tree.getroot().find(f"check[@path='{NDF.relative_to(fpv_deploy.GAME).as_posix()}']")
    if node is None or node.get('sha256').lower() != digest(NDF):
        raise RuntimeError('Stale controller registration')
    node.set('sha256', report['ndf_sha256'])
    tree.write(STAGE/'profile.xml', encoding='utf-8', xml_declaration=True)
    mapping = {NDF: STAGE/'NDF_Win.dat', fpv_deploy.PROFILE: STAGE/'profile.xml'}
    for target, source in mapping.items():
        fpv['files'][str(target)]['installed'] = digest(source)
    (STAGE/'fpv-state.json').write_text(json.dumps(fpv, indent=2), encoding='utf8')
    mapping[fpv_deploy.STATE] = STAGE/'fpv-state.json'
    transaction(mapping, 'installed')


if __name__ == '__main__':
    main()
