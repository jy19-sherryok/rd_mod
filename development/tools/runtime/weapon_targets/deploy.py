"""Checkpointed weapon taxonomy layer; controller hashes and lower guards included."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import ROOT, STAGE, LOWER
import deck_layout as deck
import fpv.deploy as fpv
from air_command_probe import executable_evidence


def register_order(profile,game,work):
    """Accept only the registered base or the project's verified campaign overlay."""
    node=profile.find("check[@path='mods/load_order.txt']")
    if node is None:
        return
    order=game/'mods/load_order.txt'
    current=deck.digest(order)
    enabled='unfinished_business' in order.read_text(encoding='utf-8-sig').splitlines()
    if current==node.get('sha256') and not enabled:
        return
    original=work/'order.original'
    record=work/'installed.json'
    if (not original.is_file() or not record.is_file() or node.get('sha256') not in (current,deck.digest(original))
            or order.read_bytes()!=original.read_bytes().rstrip()+b'\r\nunfinished_business\r\n'):
        raise RuntimeError('Unregistered load order')
    overlay=game/'mods/unfinished_business'
    manifest=json.loads(record.read_bytes())
    for name,expected in manifest.items():
        path=(overlay/name).resolve()
        if not path.is_relative_to(overlay.resolve()) or deck.optional_digest(path)!=expected:
            raise RuntimeError(f'Stale campaign overlay: {name}')
    expected={'mod.json',*json.loads((overlay/'mod.json').read_bytes())['packs']}
    if (overlay/'ub_camera.wrgp.dll').exists():
        expected.add('ub_camera.wrgp.dll')
    if set(manifest)!=expected:
        raise RuntimeError('Incomplete campaign manifest')
    node.set('sha256',current)
    return True


def separate_build(work):
    """A pending map can coexist with a registered, independently verified overlay."""
    pending=json.loads((work/'build.json').read_bytes())
    root=(work/'unfinished_business').resolve()
    for name,sha in pending.items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or deck.optional_digest(path)!=sha:
            raise RuntimeError(f'Unverified campaign workspace: {name}')
    return pending!=json.loads((work/'installed.json').read_bytes())


def campaign_updates(work,game,stage):
    """Refresh the shadowed members in the same rollback transaction as the base mod."""
    out=stage/'campaign'
    separate=separate_build(work)
    args=[str(game/'mods/unfinished_business')] if separate else []
    subprocess.run([sys.executable, str(ROOT/'campaign/tools/sync_units.py'),str(stage),*args],check=True)
    manifest=out/'build.json'
    current=json.loads((work/'installed.json').read_bytes())
    updated=json.loads(manifest.read_bytes())
    permitted={'131547/NDF_Win.dat','131547/ZZ_Win.dat','131547/ZZ_4.dat'}
    if current.keys()!=updated.keys():
        raise RuntimeError('Unexpected campaign manifest')
    changes={}
    for name,digest in updated.items():
        if digest==current[name]:
            continue
        if name not in permitted or deck.digest(out/name)!=digest:
            raise RuntimeError(f'Unexpected campaign patch: {name}')
        for base in ((game/'mods',) if separate else (game/'mods',work)):
            target=base/'unfinished_business'/name
            if deck.digest(target)!=current[name]:
                raise RuntimeError(f'Campaign changed during build: {name}')
            changes[target]=out/name
    if changes:
        changes[work/'installed.json']=manifest
        if not separate:
            changes[work/'build.json']=manifest
    return changes


def deploy(action):
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower():
        raise RuntimeError('Exit game before deployment')
    executable_evidence(fpv.GAME/'WarGame3.exe')
    state=STAGE/'deployment.json';deck.STAGE,deck.STATE=STAGE,state
    current=json.loads(state.read_text()) if state.exists() else None
    if action=='restore':
        if not current or current['status']!='installed':raise RuntimeError('No installed weapon-targets')
        records=current['files'].copy()
        # A later map deployment has its own receipt. Restore only the unit layer
        # when the live overlay and its independent build still agree exactly.
        work=ROOT/'campaign/build/unfinished-business'
        overlay=fpv.GAME/'mods/unfinished_business'
        separate={work/'build.json',work/'installed.json'}
        separate.update(base/name for base in (overlay,work/'unfinished_business')
                        for name in ('131547/NDF_Win.dat','131547/ZZ_Win.dat','131547/ZZ_4.dat'))
        if any(Path(p) in separate and deck.optional_digest(Path(p))!=r['installed']
               for p,r in records.items()):
            if not register_order(ET.parse(fpv.PROFILE).getroot(),fpv.GAME,work):
                raise RuntimeError('Unverified independent campaign')
            separate_build(work)
            records={p:r for p,r in records.items() if Path(p) not in separate}
        for p,r in records.items():
            if deck.optional_digest(Path(p))!=r['installed'] or deck.optional_digest(Path(r['backup']) if r['backup'] else None)!=r['original']:
                raise RuntimeError(f'External change: {p}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in records.items()},'restored')
        return
    if current and current['status']=='installed':raise RuntimeError('Restore weapon-targets before reinstalling')
    lower=LOWER/'deployment.json';before=deck.digest(lower);old=json.loads(lower.read_text());assert old['status']=='installed'
    for p,r in old['files'].items():
        if deck.optional_digest(Path(p))!=r['installed']:raise RuntimeError(f'Stale fpv-variants: {p}')
    report=json.loads((STAGE/'report.json').read_text())
    assert deck.digest(fpv.ACTIVE/'131544/NDF_Win.dat')==report['source_sha256']
    assert deck.digest(STAGE/'NDF_Win.dat')==report['ndf_sha256'] and deck.digest(STAGE/'ZZ_Win.dat')==report['loc_sha256']
    verification=json.loads((STAGE/'verification.json').read_text());assert verification['status']=='passed'
    assert verification['ndf_sha256']==report['ndf_sha256'] and verification['loc_sha256']==report['loc_sha256'],'Stale verification'
    from weapon_targets.seal import validate
    validate(STAGE)
    air=STAGE.parent/'air-command/runtime';routing=json.loads((air/'build.json').read_text())
    assert routing['ndf_sha256']==report['ndf_sha256'] and routing['dll_sha256']==deck.digest(air/'air_command.wrgp.dll')
    transports=sum(c['branch']=='AIRBORNE' and c['role']=='TRANSPORT_PLANE'
                   for c in report.get('strait',{}).get('cards',[]))
    assert 'airborne-category' in report['components'] and routing['airborne']==1+transports+sum(c['role']=='TRANSPORT_PLANE' for c in report['lift']['cards'])
    metadata=dict(schema=1,feature='weapon-targets',version=report['version'],record='missile.md',
                  categories=report['categories'],fpv_role=38,combat_tested=False,ammo_tags=report['ammo_tags'],
                  components=report.get('components',[]),top_attack=report.get('missile'),
                  loitering=report.get('loitering'),c625=report.get('c625'),
                  artillery_fx=report['artillery_fx'],bomb_fx=report['bomb_fx'],
                  china=report.get('china'),deck_tabs=report.get('deck_tabs'),
                  naval=report['naval'],fleet=report['fleet'],lift=report['lift'],fpv_control=report['fpv_control'],sx250_aura=report['sx250_aura'],
                  ew_balance={k:v for k,v in report.get('ew_balance',{}).items() if k!='variants'},
                  full_salvo=report['full_salvo'],infantry_fire=report['infantry_fire'],cruise=report['cruise'],
                  infantry_armor=report['infantry_armor'],ground055=report['ground055'],air055=report['air055'],
                  interception_policy=report.get('interceptor_permissions'),
                  interception=report.get('interception'),fixed_wing=report.get('fixed_wing'),
                  platform_splits=report.get('platform_splits'),
                  interceptors=report.get('interceptors',[]),
                  aps=report['aps'],loitering_role=48,radar_aam_role=49)
    if 'chi46' in report:metadata['chi46']=report['chi46']
    if 'strait' in report:metadata['strait']=report['strait']
    if 'strike_vision' in report:metadata['strike_vision']=report['strike_vision']
    if 'zubr_motion' in report:metadata['zubr_motion']=report['zubr_motion']
    if 'combat-update' in report['components']:
        from weapon_targets.combat_update import PARTS
        metadata.update({key:report[key] for key in PARTS})
    (STAGE/'feature.json').write_text(json.dumps(metadata,indent=2))
    tree=ET.parse(fpv.PROFILE);mapping={}
    work=ROOT/'campaign/build/unfinished-business'
    campaign=register_order(tree.getroot(),fpv.GAME,work)
    files={'131544/NDF_Win.dat':STAGE/'NDF_Win.dat','130278/131544/ZZ_Win.dat':STAGE/'ZZ_Win.dat',
           'smoke_capture.wrgp.dll':STAGE/'runtime/smoke_capture.wrgp.dll','air_command.wrgp.dll':air/'air_command.wrgp.dll',
           'special_category.wrgp.dll':STAGE/'runtime/special_category.wrgp.dll',
           'weapon_targets.json':STAGE/'feature.json'}
    for rel,row in report.get('c625',{}).get('resources',{}).items():
        assert rel not in files and rel in json.loads((fpv.ACTIVE/'mod.json').read_text())['packs']
        assert deck.digest(fpv.ACTIVE/rel)==row['source']
        files[rel]=STAGE/'c625'/rel
        assert deck.digest(files[rel])==row['sha256']
    for rel,source in files.items():
        target=fpv.ACTIVE/rel;node=tree.getroot().find(f"check[@path='{target.relative_to(fpv.GAME).as_posix()}']")
        if node is None:
            if target.exists():raise RuntimeError(f'Unregistered target: {target}')
            node=ET.SubElement(tree.getroot(),'check',path=target.relative_to(fpv.GAME).as_posix())
        elif node.get('sha256')!=deck.digest(target):raise RuntimeError(f'Stale registration: {target}')
        node.set('sha256',deck.digest(source));mapping[target]=source
    tree.getroot().set('runtimeFeature','weapon-targets');tree.getroot().set('runtimeVersion',report['version'])
    tree.write(STAGE/'profile.xml',encoding='utf8',xml_declaration=True);mapping[fpv.PROFILE]=STAGE/'profile.xml'
    controller=fpv.ROOT/'release/RDController.exe'
    seal=json.loads((STAGE/'sealed.json').read_text())
    assert deck.digest(controller)==seal['source_controller_sha256'],'Controller changed since candidate build'
    mapping[controller]=STAGE/'controller/RDController.exe'
    if campaign:
        mapping.update(campaign_updates(work,fpv.GAME,STAGE))
    deck.transaction(mapping,'installed');assert deck.digest(lower)==before


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['install','restore'])
    deploy(parser.parse_args().action)
