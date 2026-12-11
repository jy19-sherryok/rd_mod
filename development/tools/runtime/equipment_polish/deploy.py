"""Checkpointed data/art overlay, retaining the existing mechanics DLL."""
import argparse,json,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from equipment_polish.build_data import STAGE,ART_REL
import deck_layout as deck
import fpv.deploy as fpv
from air_command_probe import executable_evidence

def deploy(action):
    upper=STAGE.parent/'datalink-revision/deployment.json'
    if upper.exists() and json.loads(upper.read_text())['status']=='installed':raise RuntimeError('Restore datalink-revision before changing equipment-polish')
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe');state=STAGE/'deployment.json';lower=STAGE.parent/'engineer/deployment.json'
    deck.STAGE,deck.STATE=STAGE,state;current=json.loads(state.read_text()) if state.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No installed equipment-polish layer')
        for p,r in current['files'].items():
            if deck.optional_digest(Path(p))!=r['installed'] or deck.optional_digest(Path(r['backup']) if r['backup'] else None)!=r['original']:raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in current['files'].items()},'restored');return
    if current and current['status']=='installed':raise RuntimeError('Restore equipment-polish before reinstalling')
    old=json.loads(lower.read_text());assert old['status']=='installed'
    for p,r in old['files'].items():
        if deck.optional_digest(Path(p))!=r['installed']:raise RuntimeError(f'Stale engineer layer: {p}')
    report=json.loads((STAGE/'report.json').read_text());assert deck.digest(fpv.ACTIVE/'131544/NDF_Win.dat')==report['source_sha256']
    assert deck.digest(fpv.ACTIVE/ART_REL)==report['art_source_sha256']
    assert deck.digest(STAGE/'NDF_Win.dat')==report['ndf_sha256'] and deck.digest(STAGE/'ZZ_4.dat')==report['art_sha256']
    air=fpv.ROOT/'development/build/air-command/runtime';routing=json.loads((air/'build.json').read_text())
    assert routing['ndf_sha256']==report['ndf_sha256'] and routing['dll_sha256']==deck.digest(air/'air_command.wrgp.dll')
    tree=ET.parse(fpv.PROFILE);mapping={}
    for rel,source in [('131544/NDF_Win.dat',STAGE/'NDF_Win.dat'),('130278/131544/ZZ_Win.dat',STAGE/'ZZ_Win.dat'),(ART_REL,STAGE/'ZZ_4.dat'),('air_command.wrgp.dll',air/'air_command.wrgp.dll')]:
        target=fpv.ACTIVE/rel;relative=target.relative_to(fpv.GAME).as_posix();node=tree.getroot().find(f"check[@path='{relative}']")
        if node is None or node.get('sha256')!=deck.digest(target):raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',deck.digest(source));mapping[target]=source
    tree.write(STAGE/'profile.xml',encoding='utf-8',xml_declaration=True);mapping[fpv.PROFILE]=STAGE/'profile.xml'
    before=deck.digest(lower);deck.transaction(mapping,'installed');assert deck.digest(lower)==before
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
