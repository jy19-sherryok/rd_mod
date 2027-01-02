"""Rehearse a portable package and lost-old-package upgrades in a private fixture.

Uses real retail-file copies, never launches the game or changes its installation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile

from build_bundle import BASE_PACKAGE, BASE_VERSION, PACKAGE, upgrade_baseline

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
CACHE=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/objects'


def after_baseline(package):
    name=package.name
    return name.startswith('RD') and name[2:].isdigit() and int(name[2:])>int(BASE_PACKAGE.name[2:])


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def package_inventory(package):
    records=json.loads((package/'files.sha256.json').read_text(encoding='utf8'))
    for name,expected in records.items():
        target=(package/name).resolve()
        assert target.is_relative_to(package.resolve()),name
        assert digest(target)==expected,name
    return records


def verify_metadata(package):
    release=package/'release'
    bundle=ET.parse(release/'bundle.xml').getroot()
    info=json.loads((package/'build-info.json').read_bytes())
    assert info['package_version']==bundle.get('version')==ET.parse(release/'manifest.xml').getroot().get('version')
    if after_baseline(package):
        assert BASE_VERSION in info['old_versions']
        recovery=ET.parse(release/'recovery.xml').getroot()
        known={(e.get('path'),e.get('sha256')) for e in recovery.findall('file')}
        assert {(e.get('path'),e.get('sha256')) for e in upgrade_baseline()}<=known
        assert (package/'LICENSE_rd_mod.txt').read_bytes()==(ROOT/'LICENSE').read_bytes()
    assert info['runtime_version']==bundle.get('runtimeVersion')
    if 'multiplayer' not in info:
        assert bundle.get('runtimeVersion') not in ('0.45.0-MP045','0.49.0-chi','0.50.0-chi','0.54.2-command-sleeves')
        return
    files={e.get('path'):e for e in bundle}
    plugin=files['mods/ztz85iia_model_probe/smoke_capture.wrgp.dll']
    meta=files['mods/ztz85iia_model_probe/weapon_targets.json']
    data=json.loads((release/meta.get('payload')).read_bytes())
    assert data['version']==info['runtime_version']
    assert data['components']==info['components']
    assert data['multiplayer']==info['multiplayer']
    assert digest(release/plugin.get('payload'))==plugin.get('sha256')==info['multiplayer']['plugin_sha256']
    code=(release/plugin.get('payload')).read_bytes()
    assert b'mp: MP045 wire=1' in code
    if info['runtime_version'] in ('0.54.2-command-sleeves','0.55.6-cn-lift'):
        assert {'ew-balance','infantry-armor','infantry-fire'} <= set(info['components'])
        assert 'mods/unfinished_business/ub_camera.wrgp.dll' in files
        maps=[p for p in files if p.startswith('mods/unfinished_business/Maps/WarGame/PC/map_')]
        assert len(maps)==len(info['skirmish_maps'])==(8 if info['runtime_version']=='0.55.6-cn-lift' else 3)
        if info['runtime_version']=='0.55.6-cn-lift':
            assert (package/'Update-RD.ps1').is_file()
            assert info['ndf_sha256']==files['mods/ztz85iia_model_probe/131544/NDF_Win.dat'].get('sha256')
            assert '0.54.2-integrated-test' in info['old_versions']
            series=[f'0.56.{n}-integrated-test' for n in range(8)]
            version=info['package_version']
            if version in series[1:]:
                assert (package/'LICENSE_rd_mod.txt').read_bytes()==(ROOT/'LICENSE').read_bytes()
                assert {'0.55.7-integrated-test','0.55.8-integrated-test','0.55.9-integrated-test',
                        '0.56.0-integrated-test'} <= set(info['old_versions'])
            if version in series[2:]:
                assert '0.56.1-integrated-test' in info['old_versions']
            if version in series[3:]:
                assert '0.56.2-integrated-test' in info['old_versions']
                cards=[c for c in data['strait']['cards'] if c['code'].startswith('TW')]
                assert len(cards)==94 and {c['nation'] for c in cards}=={'NOR'}
            if version in series[4:]:
                assert '0.56.3-integrated-test' in info['old_versions']
                smoke=data['landing_smoke']
                assert (smoke['capacity'],smoke['slot'],len(smoke['units']))==(2,28,7)
                motion=data['zubr_motion']
                assert (motion['land_kmh'],motion['road_kmh'],motion['water_kmh'])==(70,110,112.5)
                assert (data['vls_maneuver']['delay_s'],data['vls_maneuver']['radius_m'])==(.5,50)
                assert data['air_salvo_update']['total_yaw_deg']==120
                assert len(data['air_salvo_update']['full_salvo'])==11
                assert len(data['strike_vision']['cards'])==105 and len(data['naval_cycle']['units'])==73
                art=data['special_portraits']
                assert len(art)==25 and sum(len(row['units']) for row in art.values())==31
                assert len({row['texture'] for row in art.values()})==25
            if version in series[5:]:
                assert '0.56.4-integrated-test' in info['old_versions']
                assert {'sea-entry','ship-movement','amphibious-fx'} <= set(data['components'])
                assert data['ndf_sha256']==info['ndf_sha256']
                for rel,record in data['c625']['resources'].items():
                    assert files['mods/ztz85iia_model_probe/'+rel].get('sha256')==record['sha256']
                assert all(token in code for token in (b'ship-movement: position bounds owner=',
                    b'fpv: advanced orders expanded to 2x3',b'mp-hull:'))
                campaign=files['mods/unfinished_business/ub_camera.wrgp.dll']
                adapter=(release/campaign.get('payload')).read_bytes()
                assert all(token in adapter for token in (b'UB carrier reassign installed',b'UB starting CV installed'))
            if version in series[6:]:
                assert '0.56.5-integrated-test' in info['old_versions']
                assert b'UB air-only strategic arrows filtered' in adapter
                assert hashlib.sha256(adapter).hexdigest()==campaign.get('sha256')==campaign.get('payloadHash')
            if version in series[7:]:
                assert '0.56.6-integrated-test' in info['old_versions']
                assert {'small-arms','projectile-visuals','ship-armament','link-targets'}<=set(data['components'])
                assert info['localisation_sha256']==files['mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat'].get('sha256')
                rows=data['ship_armament']['ciws']
                assert len({row['uid'] for row in rows})==42
                assert sum(row['kind']=='gun' for row in rows)==88
                assert sum(row['kind']=='launcher' for row in rows)==4
                assert data['combat_tested'] is False
                assert all(s not in (release/meta.get('payload')).read_bytes().lower()
                           for s in (b'd:\\',b'c:\\',b'source_path',b'xnovo'))
            assert 'mods/unfinished_business/Briefing/SC.dat' in files
        assert all(files[p].get('kind')=='delta' for p in maps)
        assert '0.50.0-integrated-test' in info['old_versions']
    if info['runtime_version'] in ('0.50.0-chi','0.54.2-command-sleeves','0.55.6-cn-lift'):
        assert 'mp050' in info['components']
        assert all(t in code for t in (b'mp-geo:',b'mp-heat:',b'mp-cruise:'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',type=Path,required=True)
    parser.add_argument('--package',type=Path,default=PACKAGE)
    parser.add_argument('--upgrade-from',type=Path,action='append',default=[])
    parser.add_argument('--zip',type=Path)
    parser.add_argument('--historic',action='store_true')
    args=parser.parse_args()
    fixture=args.fixture.resolve();package=args.package.resolve()
    if not args.upgrade_from and after_baseline(package):
        args.upgrade_from=[BASE_PACKAGE]
    assert fixture.is_relative_to((ROOT/'development/build').resolve()) and not fixture.exists(),'Use a new isolated fixture under development/build'
    records=package_inventory(package)
    verify_metadata(package)
    if args.zip:
        assert args.zip.with_suffix('.zip.sha256').read_text(encoding='ascii').split()==[digest(args.zip),args.zip.name]
        with zipfile.ZipFile(args.zip) as archive:
            expected={package.name+'/'+name for name in records}|{package.name+'/files.sha256.json'}
            assert set(archive.namelist())==expected,'Unexpected ZIP contents'
            assert len(archive.namelist())==len(expected)
            assert max(map(len,archive.namelist()))<=64,'Excessive ZIP path length'
            assert archive.read(package.name+'/files.sha256.json')==(package/'files.sha256.json').read_bytes()
            for name,sha in records.items():
                with archive.open(package.name+'/'+name) as stream:
                    assert hashlib.file_digest(stream,'sha256').hexdigest()==sha,name
    game=fixture/'Steam Library'/'g';game.mkdir(parents=True)
    release=package/'release'
    manifest=ET.parse(release/'manifest.xml').getroot()
    bundle=ET.parse(release/'bundle.xml').getroot()
    recovery=ET.parse(release/'recovery.xml').getroot()
    required={e.get('path'):e.get('original') for e in manifest}
    required.update({e.get('base'):e.get('original') for e in bundle if e.get('kind')=='delta'})
    required['WarGame3.exe']=bundle.get('executable')
    for rel,sha in required.items():
        source=CACHE/sha
        if not source.exists():source=GAME/rel
        assert digest(source)==sha,f'Original unavailable: {rel}'
        target=game/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    unrelated=game/'mods/unrelated/personal.txt'
    unrelated.parent.mkdir(parents=True,exist_ok=True);unrelated.write_text('unrelated data stays',encoding='utf8')
    print('Prepared isolated retail-file copy',fixture,flush=True)
    report={'fixture':str(fixture),'package':str(package),'steps':[]}

    def run(action,state,controller=release/'RDController.exe',label=None):
        begin=time.monotonic()
        result=subprocess.run([str(controller),'--game',str(game),'--state',str(state),'--'+action],capture_output=True)
        message=(result.stdout+result.stderr).decode('gbk',errors='replace').strip()
        report['steps'].append({'action':label or action,'exit':result.returncode,'seconds':round(time.monotonic()-begin,2),'output':message})
        (fixture/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
        assert result.returncode==0,message
        print(label or action,'PASS',report['steps'][-1]['seconds'],'seconds',flush=True)
        return message

    def check(action):
        for item in manifest:
            assert digest(game/item.get('path'))==item.get('modified' if action=='enable' else 'original'),item.get('path')
        assert unrelated.read_text(encoding='utf8')=='unrelated data stays'
        if action=='enable':
            for item in bundle:
                assert item.get('path')!='version_real.dll'
                assert not (item.get('kind')=='copy' and item.get('path').endswith('.dat'))
                assert digest(game/item.get('path'))==item.get('sha256'),item.get('path')
            system=Path(os.environ['WINDIR'])/'SysWOW64/version.dll'
            assert digest(game/'version_real.dll')==digest(system)
        else:
            assert not any((game/x).exists() for x in ['version.dll','version_real.dll'])
            assert not any((game/e.get('path')).exists() for e in recovery.findall('file')),'Old Mod resources remain after restore'

    state=fixture/'current-state'
    for action in ['enable','restore','enable']:
        run(action,state);check(action)
    expected_runtime=bundle.get('runtimeVersion')
    if expected_runtime:
        assert run('runtime-status',state)==f'mod runtime={expected_runtime}'
    # Even the current version must restore when its portable state is gone.
    run('restore',fixture/'current-state-lost',label='restore-current-without-backups');check('restore')
    if args.historic:
        root=ROOT/'development'
        early=[*(root/'logs/2026-12-05').rglob('manifest.xml'),
               *(root/'build').glob('previous-release-*/manifest.xml'),
               *(CACHE.parent).glob('releases/*/manifest.xml'),
               root/'build/smoke-self/release-0.5.0/manifest.xml',ROOT/'release/manifest.xml']
        seen=set()
        for path in early:
            past=ET.parse(path).getroot()
            version=past.get('version')
            if version in seen:continue
            seen.add(version)
            for item in past:
                h=item.get('modified')
                src=CACHE/h
                if not src.is_file():src=root/'build/friend-package/historic'/h
                assert digest(src)==h
                shutil.copyfile(src,game/item.get('path'))
            fresh=fixture/('legacy-'+version)
            assert run('status',fresh)=='previous'
            run('restore',fresh,label='uninstall-'+version)
            check('restore')
        assert seen=={'0.1','0.1.1','0.2.0','0.3.0','0.4.0','0.4.1','0.4.2','0.5.0'},seen
        report['legacy_data']=sorted(seen)
        leftover=next(x for x in bundle if x.get('path').endswith('/mod.json'))
        residual=game/leftover.get('path')
        shutil.copyfile(release/leftover.get('payload'),residual)
        assert run('status',state)=='previous'
        run('restore',state,label='clean-leftover-on-vanilla')
        check('restore')
        foreign=residual.parent/'personal.txt'
        foreign.write_bytes(b'private')
        failure=subprocess.run([str(release/'RDController.exe'),'--game',str(game),'--state',str(state),'--enable'],capture_output=True)
        assert failure.returncode!=0 and foreign.read_bytes()==b'private'
        check('restore')
        foreign.unlink()
        report['unknown_blocked']=True
    for index,old_source in enumerate(args.upgrade_from):
        old_source=old_source.resolve();old_records=package_inventory(old_source)
        old=fixture/f'old-package-{index}';old.mkdir()
        for name in [*old_records,'files.sha256.json']:
            target=old/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(old_source/name,target)
        old_state=fixture/f'old-state-{index}'
        run('enable',old_state,old/'release/RDController.exe',f'install-old-{old_source.name}')
        # Rename only within this verified fixture: neither old path exists
        # during the new installation, and no old package/cache is consulted.
        assert old.is_relative_to(fixture) and old_state.is_relative_to(fixture)
        old.rename(fixture/f'unavailable-old-package-{index}')
        old_state.rename(fixture/f'unavailable-old-state-{index}')
        assert not old.exists() and not old_state.exists()
        fresh=fixture/f'fresh-upgrade-state-{index}'
        assert run('status',fresh)=='previous'
        run('restore',fresh,label=f'uninstall-without-old-backups-{old_source.name}');check('restore')
        assert run('status',fresh)=='vanilla'
        run('enable',fresh,label=f'install-after-uninstall-{old_source.name}');check('enable')
        history=next(fresh.glob('*/history.xmls')).read_text(encoding='utf-8-sig')
        assert history.index('cleanup-complete')<history.rindex('begin-mod'),'Cleanup must precede new injection'
        if expected_runtime:assert run('runtime-status',fresh)==f'mod runtime={expected_runtime}'
        run('restore',fixture/f'upgraded-state-lost-{index}',label=f'restore-upgrade-without-backups-{index}');check('restore')
    report.update(passed=True,bundle_files=len(bundle),retail_files=len(required),
                  upgrade_versions=[p.name for p in args.upgrade_from],zip_verified=bool(args.zip))
    (fixture/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('PASS: portable install/restore, exact payloads and originals, lost-state recovery, and clean-before-inject upgrade',flush=True)


if __name__=='__main__':main()
