"""Install/restore the separate airport experiment above the existing mod layers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import deck_layout as deck
import country_probe as country
import fpv.deploy as fpv
from air_command_probe import executable_evidence

STAGE = fpv.ROOT/'development/build/air-command'
STATE = STAGE/'deployment.json'
PLUGIN = fpv.ACTIVE/'air_command.wrgp.dll'
NDF = fpv.ACTIVE/'131544/NDF_Win.dat'


def deploy(action):
    awacs=fpv.ROOT/'development/build/awacs/deployment.json'
    if awacs.exists() and json.loads(awacs.read_text(encoding='utf8'))['status']=='installed':
        raise RuntimeError('Restore awacs first, then change the air command layer')
    special_state = fpv.ROOT/'development/build/special-category/deployment.json'
    if special_state.exists() and json.loads(special_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore special_category first, then change the air command layer')
    if 'wargame3.exe' in subprocess.check_output(
            ['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():
        raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe')
    deck.STAGE, deck.STATE = STAGE, STATE
    current = json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else None
    if action == 'restore':
        if not current or current['status'] != 'installed':
            raise RuntimeError('No active air command experiment')
        for p, r in current['files'].items():
            if (deck.optional_digest(Path(p)) != r['installed'] or
                    deck.optional_digest(Path(r['backup']) if r['backup'] else None) != r['original']):
                raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None
                          for p,r in current['files'].items()},'restored')
        return
    if current and current['status'] == 'installed':
        raise RuntimeError('Restore current airport experiment before reinstalling')
    candidate = STAGE/'runtime/air_command.wrgp.dll'
    if not candidate.is_file() or PLUGIN.exists():
        raise RuntimeError('Build candidate first; target plugin must not already exist')
    manifest = json.loads((candidate.parent/'build.json').read_text(encoding='utf8'))
    if manifest['dll_sha256'] != deck.digest(candidate) or manifest['ndf_sha256'] != deck.digest(NDF):
        raise RuntimeError('Candidate/routing mismatch: rebuild against the installed NDF')
    paths = [fpv.STATE,fpv.ROOT/'development/build/deck-layout/deployment.json',country.STATE]
    ledgers = {p:json.loads(p.read_text(encoding='utf8')) for p in paths}
    for ledger in ledgers.values():
        if ledger['status'] != 'installed':
            raise RuntimeError('Expected installed FPV, deck and country layers')
        for p,r in ledger['files'].items():
            if deck.optional_digest(Path(p)) != r['installed']:
                raise RuntimeError(f'Stale lower layer: {p}')
    tree = ET.parse(fpv.PROFILE)
    rel = PLUGIN.relative_to(fpv.GAME).as_posix()
    if tree.getroot().find(f"check[@path='{rel}']") is not None:
        raise RuntimeError('Airport plugin already registered')
    ET.SubElement(tree.getroot(),'check',path=rel,sha256=deck.digest(candidate))
    tree.write(STAGE/'profile.xml',encoding='utf-8',xml_declaration=True)
    mapping = {PLUGIN:candidate,fpv.PROFILE:STAGE/'profile.xml'}
    # Update nested ledgers bottom-up; restoring this layer restores exact originals.
    for index,p in enumerate(paths):
        ledger = ledgers[p]
        for target,source in mapping.items():
            if str(target) in ledger['files']:
                ledger['files'][str(target)]['installed'] = deck.digest(source)
        source = STAGE/f'layer-{index}.json'
        source.write_text(json.dumps(ledger,indent=2),encoding='utf8')
        mapping[p] = source
    deck.transaction(mapping,'installed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','restore'])
    args = parser.parse_args()
    STAGE.mkdir(parents=True,exist_ok=True)
    deploy(args.action)
