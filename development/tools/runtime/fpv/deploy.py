"""Checkpointed local FPV test deployment, with hash-checked restoration."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snapshot_store import snapshot, stage_copy
GAME=Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE=GAME/'mods/ztz85iia_model_probe'
STAGE=ROOT/'development/build/fpv'
STATE=STAGE/'deployment.json'
PROFILE=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
SMOKE_STATE=ROOT/'development/logs/smoke-self-capture/installed.json'
EXE_HASH='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(source,target):
    temporary=target.with_name(target.name+'.fpv-stage')
    stage_copy(source,temporary)
    if digest(temporary)!=digest(source): raise RuntimeError('Staged hash mismatch')
    os.replace(temporary,target)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','restore'])
    args=parser.parse_args()
    for layer in ('awacs','special-category','air-command','country-probe','deck-layout'):
        layer_state=ROOT/'development/build'/layer/'deployment.json'
        if layer_state.exists() and json.loads(layer_state.read_text(encoding='utf8'))['status']=='installed':
            raise RuntimeError(f'Restore {layer} first, then change the FPV layer')
    processes=subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True)
    if 'wargame3.exe' in processes.lower(): raise RuntimeError('Exit game before deployment')
    if digest(GAME/'WarGame3.exe')!=EXE_HASH: raise RuntimeError('Unsupported executable')
    state=json.loads(STATE.read_text()) if STATE.exists() else None
    if state and state['status']=='installed':
        for target,info in state['files'].items():
            if digest(Path(target))!=info['installed']: raise RuntimeError(f'External change: {target}')
    if args.action=='restore':
        if not state or state['status']!='installed': raise RuntimeError('No active FPV deployment')
        for target,info in state['files'].items():
            if digest(Path(info['backup']))!=info['original']: raise RuntimeError('Backup changed')
        for target,info in state['files'].items(): replace(Path(info['backup']),Path(target))
        state['status']='restored'; STATE.write_text(json.dumps(state,indent=2))
        print('Restored pre-FPV data, runtime and registrations'); return
    report=json.loads((STAGE/'data/report.json').read_text())
    ndf=ACTIVE/'131544/NDF_Win.dat'
    if not state or state['status']!='installed':
        if digest(ndf)!=report['source_sha256']: raise RuntimeError('Input NDF changed since build')
    mapping={ndf:STAGE/'data/NDF_Win.dat', ACTIVE/'130278/131544/ZZ_Win.dat':STAGE/'data/ZZ_Win.dat',
             ACTIVE/'smoke_capture.wrgp.dll':STAGE/'runtime/smoke_capture.wrgp.dll'}
    resources=STAGE/'visuals/resources.json'
    if report.get('visual_model'):
        for rel,info in json.loads(resources.read_text(encoding='utf8')).items():
            source=Path(info['source']).resolve()
            target=(ACTIVE/rel).resolve()
            if not source.is_relative_to(STAGE.resolve()) or not target.is_relative_to(ACTIVE.resolve()):
                raise RuntimeError('Visual resource path escapes its stage or mod')
            if digest(source)!=info['sha256']: raise RuntimeError('Visual candidate changed')
            if digest(target)!=info['input_sha256'] and (not state or
                state['files'].get(str(target),{}).get('installed')!=digest(target)):
                raise RuntimeError(f'Visual resource input changed: {rel}')
            mapping[target]=source
    if digest(mapping[ndf])!=report['ndf_sha256']: raise RuntimeError('Candidate NDF changed')
    if digest(mapping[ACTIVE/'130278/131544/ZZ_Win.dat'])!=report['localisation_sha256']: raise RuntimeError('Candidate localisation changed')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    checkpoint=STAGE/'checkpoints'/stamp; checkpoint.mkdir(parents=True)
    if report.get('visual_model'):
        # Toolkit Repack enables its raw build too. The combined entry owns
        # the FPV gameplay graph and remains the only enabled delivery.
        (checkpoint/'load_order.txt').write_text('ztz85iia_model_probe\n',encoding='utf8')
        mapping[GAME/'mods/load_order.txt']=checkpoint/'load_order.txt'
    tree=ET.parse(PROFILE)
    for target,source in mapping.items():
        rel=target.relative_to(GAME).as_posix()
        element=tree.getroot().find(f"check[@path='{rel}']")
        if element is None: element=ET.SubElement(tree.getroot(),'check',path=rel)
        element.set('sha256',digest(source))
    tree.write(checkpoint/'profile.xml',encoding='utf-8',xml_declaration=True)
    smoke=json.loads(SMOKE_STATE.read_text(encoding='utf-8-sig'))
    smoke['sha256']=digest(mapping[ACTIVE/'smoke_capture.wrgp.dll']).upper()
    smoke['fpv']=True
    (checkpoint/'smoke-state.json').write_text(json.dumps(smoke,indent=2),encoding='utf8')
    mapping[PROFILE]=checkpoint/'profile.xml'; mapping[SMOKE_STATE]=checkpoint/'smoke-state.json'
    rollback={}
    records=dict(state['files']) if state and state['status']=='installed' else {}
    for index,(target,source) in enumerate(mapping.items()):
        backup=checkpoint/f'{index}-{target.name}'
        snapshot(target,backup); rollback[target]=backup
        prior=state['files'].get(str(target)) if state and state['status']=='installed' else None
        records[str(target)]={'backup':prior['backup'] if prior else str(backup),
                              'original':prior['original'] if prior else digest(backup),'installed':digest(source)}
    pending={'status':'pending','files':records,'checkpoint':str(checkpoint)}
    (checkpoint/'transaction.json').write_text(json.dumps(pending,indent=2))
    replaced=[]
    try:
        for target,source in mapping.items(): replace(source,target); replaced.append(target)
        for target,source in mapping.items():
            if digest(target)!=digest(source): raise RuntimeError('Installed hash mismatch')
    except BaseException:
        for target in reversed(replaced): replace(rollback[target],target)
        raise
    pending['status']='installed'; STATE.write_text(json.dumps(pending,indent=2))
    print(json.dumps({'status':'installed','checkpoint':str(checkpoint),'ndf':digest(ndf)},indent=2))

if __name__=='__main__': main()
