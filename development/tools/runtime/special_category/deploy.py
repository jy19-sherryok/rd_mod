"""Checkpoint the category experiment above the installed air/naval layer."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import deck_layout as deck
import fpv.deploy as fpv
from air_command_probe import executable_evidence

STAGE=fpv.ROOT/'development/build/special-category'
STATE=STAGE/'deployment.json'
LAYERS=['fpv','deck-layout','country-probe','air-command']

def deploy(action):
    awacs=fpv.ROOT/'development/build/awacs/deployment.json'
    if awacs.exists() and json.loads(awacs.read_text(encoding='utf8'))['status']=='installed':
        raise RuntimeError('Restore awacs first, then change the SPECIAL layer')
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():
        raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe')
    deck.STAGE,deck.STATE=STAGE,STATE
    current=json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No active category experiment')
        for p,r in current['files'].items():
            if (deck.optional_digest(Path(p))!=r['installed'] or
                deck.optional_digest(Path(r['backup']) if r['backup'] else None)!=r['original']):
                raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in current['files'].items()},'restored')
        return
    if current and current['status']=='installed':raise RuntimeError('Restore the category layer before reinstalling')
    report=json.loads((STAGE/'candidate.json').read_text(encoding='utf8'))
    for p,digest in report['source'].items():
        if deck.digest(Path(p))!=digest:raise RuntimeError(f'Source changed: {p}')
    mapping={}
    tree=ET.parse(fpv.PROFILE)
    for rel,r in report['candidates'].items():
        target=fpv.GAME/rel
        if not target.resolve().is_relative_to(fpv.ACTIVE.resolve()):raise RuntimeError('Target outside active mod')
        candidate=Path(r['source'])
        if deck.digest(candidate)!=r['sha256']:raise RuntimeError('Candidate changed')
        node=tree.getroot().find(f"check[@path='{rel}']")
        if node is None:
            if target.exists():raise RuntimeError(f'Unregistered target: {target}')
            node=ET.SubElement(tree.getroot(),'check',path=rel)
        elif not target.exists() or node.get('sha256').lower()!=deck.digest(target):
            raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',r['sha256'])
        mapping[target]=candidate
    paths=[fpv.ROOT/f'development/build/{name}/deployment.json' for name in LAYERS]
    ledgers={p:json.loads(p.read_text(encoding='utf8')) for p in paths}
    for ledger in ledgers.values():
        if ledger['status']!='installed':raise RuntimeError('Expected all four installed lower layers')
        for p,r in ledger['files'].items():
            if deck.optional_digest(Path(p))!=r['installed']:raise RuntimeError(f'Stale lower layer: {p}')
    tree.write(STAGE/'profile.xml',encoding='utf-8',xml_declaration=True)
    mapping[fpv.PROFILE]=STAGE/'profile.xml'
    for index,p in enumerate(paths):
        ledger=ledgers[p]
        for target,source in mapping.items():
            if str(target) in ledger['files']:ledger['files'][str(target)]['installed']=deck.digest(source)
        source=STAGE/f'layer-{index}.json'
        source.write_text(json.dumps(ledger,indent=2),encoding='utf8')
        mapping[p]=source
    deck.transaction(mapping,'installed')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','restore'])
    STAGE.mkdir(parents=True,exist_ok=True)
    deploy(parser.parse_args().action)
