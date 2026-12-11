"""Transactional data/mesh/runtime revision above equipment-polish."""
import argparse,json,sys,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datalink_revision.build_data import STAGE
import deck_layout as deck
import fpv.deploy as fpv
from air_command_probe import executable_evidence
def deploy(action):
    upper=STAGE.parent/'fpv-variants/deployment.json'
    if upper.exists() and json.loads(upper.read_text())['status']=='installed':raise RuntimeError('Restore fpv-variants before changing datalink-revision')
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe');state=STAGE/'deployment.json';deck.STAGE,deck.STATE=STAGE,state
    current=json.loads(state.read_text()) if state.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No installed datalink-revision')
        for p,row in current['files'].items():
            if deck.optional_digest(Path(p))!=row['installed'] or deck.optional_digest(Path(row['backup']) if row['backup'] else None)!=row['original']:raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(row['backup']) if row['backup'] else None for p,row in current['files'].items()},'restored');return
    if current and current['status']=='installed':raise RuntimeError('Restore datalink-revision before reinstalling')
    lower=STAGE.parent/'equipment-polish/deployment.json';before=deck.digest(lower);old=json.loads(lower.read_text());assert old['status']=='installed'
    for p,row in old['files'].items():
        if deck.optional_digest(Path(p))!=row['installed']:raise RuntimeError(f'Stale equipment-polish: {p}')
    report=json.loads((STAGE/'report.json').read_text());assert deck.digest(fpv.ACTIVE/'131544/NDF_Win.dat')==report['source_sha256']
    assert deck.digest(STAGE/'NDF_Win.dat')==report['ndf_sha256']
    air=STAGE.parent/'air-command/runtime';routing=json.loads((air/'build.json').read_text())
    assert routing['ndf_sha256']==report['ndf_sha256'] and routing['dll_sha256']==deck.digest(air/'air_command.wrgp.dll')
    tree=ET.parse(fpv.PROFILE);mapping={}
    files={'131544/NDF_Win.dat':STAGE/'NDF_Win.dat','smoke_capture.wrgp.dll':STAGE/'runtime/smoke_capture.wrgp.dll','air_command.wrgp.dll':air/'air_command.wrgp.dll',
        'special_category.wrgp.dll':STAGE.parent/'special-category/runtime/special_category.wrgp.dll'}
    for rel,row in report['visuals']['resources'].items():
        assert deck.digest(fpv.ACTIVE/rel)==row['source_sha256'] and deck.digest(Path(row['candidate']))==row['sha256']
        files[rel]=Path(row['candidate'])
    for rel,source in files.items():
        target=fpv.ACTIVE/rel;node=tree.getroot().find(f"check[@path='{target.relative_to(fpv.GAME).as_posix()}']")
        if node is None or node.get('sha256')!=deck.digest(target):raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',deck.digest(source));mapping[target]=source
    tree.write(STAGE/'profile.xml',encoding='utf8',xml_declaration=True);mapping[fpv.PROFILE]=STAGE/'profile.xml'
    deck.transaction(mapping,'installed');assert deck.digest(lower)==before
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
