"""Install/restore AWACS above all five verified local gameplay layers."""
import argparse,json,subprocess,sys
from pathlib import Path
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import deck_layout as deck
import fpv.deploy as fpv
from air_command_probe import executable_evidence

STAGE=fpv.ROOT/'development/build/awacs'
STATE=STAGE/'deployment.json'
LAYERS=['fpv','deck-layout','country-probe','air-command','special-category']
def deploy(action):
    upper=fpv.ROOT/'development/build/electronic-warfare/deployment.json'
    if upper.exists() and json.loads(upper.read_text())['status']=='installed':raise RuntimeError('Restore electronic-warfare before changing AWACS')
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe')
    deck.STAGE,deck.STATE=STAGE,STATE
    current=json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No installed AWACS layer')
        for p,r in current['files'].items():
            if (deck.optional_digest(Path(p))!=r['installed'] or deck.optional_digest(Path(r['backup']) if r['backup'] else None)!=r['original']):raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in current['files'].items()},'restored');return
    if current and current['status']=='installed':raise RuntimeError('Restore AWACS before rebuilding/reinstalling')
    report=json.loads((STAGE/'candidate.json').read_text(encoding='utf8'))
    for p,h in report['source'].items():
        if deck.digest(Path(p))!=h:raise RuntimeError(f'Source changed: {p}')
    tree=ET.parse(fpv.PROFILE);mapping={}
    for rel,r in report['candidates'].items():
        target=fpv.GAME/rel
        if not target.resolve().is_relative_to(fpv.ACTIVE.resolve()):raise RuntimeError('Target outside active mod')
        source=Path(r['source'])
        if deck.digest(source)!=r['sha256']:raise RuntimeError('Candidate changed')
        node=tree.getroot().find(f"check[@path='{rel}']")
        if node is None:
            if target.exists():raise RuntimeError(f'Unregistered target: {target}')
            node=ET.SubElement(tree.getroot(),'check',path=rel)
        elif node.get('sha256').lower()!=deck.optional_digest(target):raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',r['sha256']);mapping[target]=source
    paths=[fpv.ROOT/f'development/build/{name}/deployment.json' for name in LAYERS]
    ledgers={p:json.loads(p.read_text(encoding='utf8')) for p in paths}
    # Shoreline's later receipt owns these shared files. Keep the historical
    # five ledgers byte-for-byte; never rewrite their stale hashes to adopt
    # an unknown installation. A complete matching map receipt is evidence
    # for the two documented inherited differences only.
    shared={str(fpv.PROFILE),str(fpv.GAME/'mods/load_order.txt')}
    receipt=None
    receipts=sorted((fpv.ROOT/'development/build/shoreline-lab').glob('install-*/receipt.json'),reverse=True)
    for path in receipts:
        candidate=json.loads(path.read_text(encoding='utf8'))
        if shared<=set(candidate['files']) and all(deck.optional_digest(Path(p))==r['sha256'] for p,r in candidate['files'].items()):
            receipt=path;break
    inherited=[]
    for ledger in ledgers.values():
        if ledger['status']!='installed':raise RuntimeError('Expected five installed lower layers')
        for p,r in ledger['files'].items():
            actual=deck.optional_digest(Path(p))
            if actual!=r['installed']:
                if p not in shared or receipt is None:raise RuntimeError(f'Stale lower layer: {p}')
                inherited.append({'path':p,'recorded':r['installed'],'actual':actual,'receipt':str(receipt)})
    tree.write(STAGE/'profile.xml',encoding='utf-8',xml_declaration=True);mapping[fpv.PROFILE]=STAGE/'profile.xml'
    (STAGE/'inherited-state.json').write_text(json.dumps({'inherited_shared_differences':inherited,
        'lower_ledger_sha256':{str(p):deck.digest(p) for p in paths}},indent=2),encoding='utf8')
    deck.transaction(mapping,'installed')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);STAGE.mkdir(parents=True,exist_ok=True);deploy(p.parse_args().action)
