"""Exact-hash EW overlay above AWACS; preserve all lower deployment ledgers."""
import argparse,json,subprocess,sys
from pathlib import Path
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import deck_layout as deck
import fpv.deploy as fpv
from electronic_warfare.build_data import STAGE
from air_command_probe import executable_evidence

STATE=STAGE/'deployment.json'
LOWER=fpv.ROOT/'development/build/awacs/deployment.json'

def deploy(action):
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():raise RuntimeError('Exit game before deployment')
    upper=fpv.ROOT/'development/build/airborne-ew/deployment.json'
    if STAGE.name=='electronic-warfare' and upper.exists() and json.loads(upper.read_text())['status']=='installed':raise RuntimeError('Restore airborne EW before changing its lower EW layer')
    executable_evidence(fpv.GAME/'WarGame3.exe')
    deck.STAGE,deck.STATE=STAGE,STATE
    current=json.loads(STATE.read_text()) if STATE.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No installed EW layer')
        for p,r in current['files'].items():
            if deck.optional_digest(Path(p))!=r['installed'] or deck.optional_digest(Path(r['backup']) if r['backup'] else None)!=r['original']:
                raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in current['files'].items()},'restored');return
    if current and current['status']=='installed':raise RuntimeError('Restore EW before reinstalling')
    lower=json.loads(LOWER.read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():
        if deck.optional_digest(Path(p))!=r['installed']:raise RuntimeError(f'Stale AWACS layer: {p}')
    report=json.loads((STAGE/'report.json').read_text())
    assert deck.digest(fpv.ACTIVE/'131544/NDF_Win.dat')==report['source_sha256']
    air=fpv.ROOT/'development/build/air-command/runtime'
    routing=json.loads((air/'build.json').read_text())
    assert routing['ndf_sha256']==deck.digest(STAGE/'NDF_Win.dat') and routing['dll_sha256']==deck.digest(air/'air_command.wrgp.dll')
    tree=ET.parse(fpv.PROFILE);mapping={}
    for rel,source in [('131544/NDF_Win.dat',STAGE/'NDF_Win.dat'),('130278/131544/ZZ_Win.dat',STAGE/'ZZ_Win.dat'),
                       ('smoke_capture.wrgp.dll',STAGE/'runtime/smoke_capture.wrgp.dll'),('air_command.wrgp.dll',air/'air_command.wrgp.dll')]:
        target=fpv.ACTIVE/rel;relative=target.relative_to(fpv.GAME).as_posix()
        node=tree.getroot().find(f"check[@path='{relative}']")
        if node is None or node.get('sha256')!=deck.digest(target):raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',deck.digest(source));mapping[target]=source
    tree.write(STAGE/'profile.xml',encoding='utf-8',xml_declaration=True);mapping[fpv.PROFILE]=STAGE/'profile.xml'
    before=deck.digest(LOWER);deck.transaction(mapping,'installed');assert deck.digest(LOWER)==before

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
