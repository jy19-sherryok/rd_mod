"""Prepare/check and install the isolated map overlay without unit DB overrides."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import time
import xml.etree.ElementTree as ET

from edat_create import create
from scenario_io import Edat, Ndf
from formats import unpack_ndf, pack_ndf, dictionary, extend_dictionary
from shoreline_navigation import MAP, prepare as prepare_navigation

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
DIST=ROOT/'development/build/modeling/toolkit-workspace/mods/shoreline_lab/.dist'
WORK=ROOT/'development/build/shoreline-lab'
GFX='pc\\ndf\\patchable\\gfx\\everything.ndfbin'
PROFILE=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def archive_dist():
    destination=WORK/f'dist-before-{time.time_ns()}'
    assert DIST.resolve().is_relative_to(ROOT/'development/build/modeling/toolkit-workspace/mods/shoreline_lab')
    assert destination.resolve().is_relative_to(WORK) and not destination.exists()
    shutil.move(str(DIST),str(destination));DIST.mkdir()
    print(json.dumps({'archived_packed_output':str(destination)}))


def archive_installed():
    source=GAME/'mods/shoreline_lab';destination=WORK/f'installed-before-{time.time_ns()}'
    assert source.resolve()==(GAME/'mods/shoreline_lab').resolve() and source.is_dir()
    assert destination.resolve().is_relative_to(WORK) and not destination.exists()
    assert 'shoreline_lab' not in (GAME/'mods/load_order.txt').read_text().splitlines()
    processes=subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True)
    assert 'wargame3.exe' not in processes.lower()
    shutil.move(str(source),str(destination))
    print(json.dumps({'archived_installed_map':str(destination)}))


def prepare():
    source=DIST/'131547/NDF_Win.dat'
    archive=Edat(source)
    assert len(archive.entries) in (28,29), 'Unexpected map overlay layout'
    files={k:archive.get(k) for k in archive.entries if k!=GFX}
    assert len(files)==28 and all('map' in k or 'scenario' in k or k.endswith('misc\\globals.ndfbin') for k in files)
    asset=next((DIST.parent/'assets/scenarios').glob('*.wscenario'))
    with sqlite3.connect(asset.resolve().as_uri()+'?mode=ro',uri=True) as c:
        overlays=c.execute("SELECT vpath,payload FROM record WHERE pack_id LIKE '%~NDF_Win' AND kind='raw_overlay'").fetchall()
    assert len(overlays)==6
    for name,payload in overlays:
        key=name.replace('/','\\').lower()
        assert key in files and 'scenario_import_3a2c4615fba4510a30263c67be60efba' in key
        files[key]=payload
    key='pc\\ndf\\patchable\\misc\\globals.ndfbin'
    raw,_=unpack_ndf(files[key]);menu=Ndf(raw)
    matches=[]
    for i in range(len(menu.objects)):
        if menu.cls(i)=='TModernWarfareMultiMapInfo':
            fields,_=menu.read(i)
            if fields.get('NetworkName')=='Conquete_scenario_import_3a2c4615fba4510a30263c67be60efba':matches.append(i)
    assert len(matches)==1
    files[key]=pack_ndf(menu.patch({matches[0]:{'IsPlayableWithNavalUnitsAndTerrestrialUnits':True}}))
    folder=WORK/'install-ready';folder.mkdir(exist_ok=True)
    result=folder/'NDF_Win.dat';create(result,files,source)
    assert GFX not in Edat(result).entries
    print(json.dumps({'prepared':str(result),'kept_entries':len(files),'removed':GFX}))
    with sqlite3.connect(asset.resolve().as_uri()+'?mode=ro',uri=True) as c:
        rows=c.execute("SELECT vpath,kind,payload FROM record WHERE pack_id LIKE '%~DataMap'").fetchall()
    assert len(rows)==6 and all(kind=='raw_overlay' and name.startswith('map/scenario/scenario_import_3a2c4615fba4510a30263c67be60efba/') for name,kind,_ in rows)
    create(folder/'DataMap.dat',{name:payload for name,_,payload in rows},DIST/'131547/DataMap.dat')
    print(json.dumps({'prepared_scenario_entries':len(rows)}))
    language_source=DIST/'131547/ZZ_Win.dat';languages=Edat(language_source)
    language_files={k:languages.get(k) for k in languages.entries}
    tagged='#1vs1 #land_sea Shoreline Lab 1v1'
    name_tokens={bytes.fromhex(v) for v in ['4750d2b9eecd6e08','28c3220329011a75']}
    changes=0
    for key,data in list(language_files.items()):
        if key.endswith('localisation\\maps.dic'):
            values=dictionary(data)
            assert bytes.fromhex('28c3220329011a75') in values
            tokens={token for token,value in values.items() if value.decode('utf-16-le') in ['Shoreline Lab 1v1',tagged]}
            assert len(tokens)==2
            replacements={token:tagged.encode('utf-16-le') for token in tokens}
            language_files[key]=extend_dictionary(data,{},replacements);changes+=len(replacements)
            assert all(dictionary(language_files[key])[token]==replacements[token] for token in tokens)
    assert changes==26
    create(folder/'ZZ_Win.dat',language_files,language_source)
    print(json.dumps({'map_label':tagged,'localized_rows':changes}))
    print(json.dumps(prepare_navigation(DIST/f'Maps/WarGame/PC/{MAP}.dat',folder/'Map.dat')))


def install(enable):
    awacs=ROOT/'development/build/awacs/deployment.json'
    if awacs.exists() and json.loads(awacs.read_text(encoding='utf8'))['status']=='installed':
        raise RuntimeError('Restore awacs first, then change the shared map registration')
    processes=subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True)
    assert 'wargame3.exe' not in processes.lower(), 'Close Red Dragon before installation'
    source=WORK/'install-ready/NDF_Win.dat';assert source.is_file()
    assert GFX not in Edat(source).entries
    folder=WORK/f'install-{time.time_ns()}';folder.mkdir()
    order=GAME/'mods/load_order.txt'
    previous=order.read_text(encoding='utf-8-sig').splitlines()
    lines=[line for line in previous if line.strip()!='shoreline_lab']
    if enable:lines.append('shoreline_lab')
    staged_order=folder/'load_order.txt';staged_order.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    mapping={DIST/'131547/NDF_Win.dat':source,GAME/'mods/shoreline_lab/131547/NDF_Win.dat':source,order:staged_order}
    scenario=WORK/'install-ready/DataMap.dat'
    assert scenario.is_file(), 'Prepare the scenario overlay before installing'
    mapping[DIST/'131547/DataMap.dat']=scenario
    mapping[GAME/'mods/shoreline_lab/131547/DataMap.dat']=scenario
    language=WORK/'install-ready/ZZ_Win.dat';assert language.is_file()
    mapping[DIST/'131547/ZZ_Win.dat']=language
    mapping[GAME/'mods/shoreline_lab/131547/ZZ_Win.dat']=language
    world_map=WORK/'install-ready/Map.dat';assert world_map.is_file()
    map_target=GAME/f'mods/shoreline_lab/Maps/WarGame/PC/{MAP}.dat'
    mapping[DIST/f'Maps/WarGame/PC/{MAP}.dat']=world_map
    mapping[map_target]=world_map
    profile=ET.parse(PROFILE)
    for target in [order,map_target,*[GAME/f'mods/shoreline_lab/131547/{name}.dat' for name in ['NDF_Win','DataMap','ZZ_Win']]]:
        key=target.relative_to(GAME).as_posix()
        element=profile.getroot().find(f"check[@path='{key}']")
        if element is None:element=ET.SubElement(profile.getroot(),'check',path=key)
        element.set('sha256',sha(mapping[target]))
    staged_profile=folder/'model-loader.xml';profile.write(staged_profile,encoding='utf-8',xml_declaration=True)
    mapping[PROFILE]=staged_profile
    backups={}
    for i,target in enumerate(mapping):
        if target.exists():
            backup=folder/f'before-{i}-{target.name}';shutil.copy2(target,backup);backups[target]=backup
    replaced=[]
    try:
        for target,src in mapping.items():
            assert target.resolve().is_relative_to(ROOT) or target.resolve().is_relative_to(GAME/'mods/shoreline_lab') or target==order
            temp=target.with_name(target.name+'.shoreline-stage');shutil.copy2(src,temp)
            assert sha(temp)==sha(src);os.replace(temp,target);replaced.append(target)
        assert all(sha(t)==sha(s) for t,s in mapping.items())
    except BaseException:
        for target in reversed(replaced):
            if target in backups:shutil.copy2(backups[target],target)
            else:target.unlink()
        raise
    report={'enabled':enable,'load_order':lines,'files':{str(t):{'sha256':sha(t),'backup':str(backups.get(t,''))} for t in mapping}}
    (folder/'receipt.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'receipt':str(folder/'receipt.json'),'enabled':enable,'load_order':lines}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','enable','disable','archive-dist','archive-installed'])
    a=p.parse_args()
    if a.action=='archive-installed':archive_installed()
    elif a.action=='archive-dist':archive_dist()
    elif a.action=='prepare':prepare()
    else:install(a.action=='enable')
