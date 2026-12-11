"""Rehearse old-package deletion and state-free recovery in an isolated copy.

Uses verified retail originals as test input. Never changes or launches the
real game. The shipped Windows controller performs every installation action.
"""
import argparse
import json
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from verify_bundle import ROOT, GAME, CACHE, PACKAGE, digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',type=Path,required=True)
    parser.add_argument('--prior-zip',type=Path,required=True)
    args=parser.parse_args()
    fixture=args.fixture.resolve();allowed=(ROOT/'development/build').resolve()
    assert fixture.is_relative_to(allowed) and not fixture.exists(),'Use a new isolated build folder'
    game=fixture/'g';game.mkdir(parents=True)
    release=PACKAGE/'release';manifest=ET.parse(release/'manifest.xml').getroot()
    bundle=ET.parse(release/'bundle.xml').getroot();recovery=ET.parse(release/'recovery.xml').getroot()
    required={e.get('path'):e.get('original') for e in manifest}
    required.update({e.get('base'):e.get('original') for e in bundle if e.get('kind')=='delta'})
    required['WarGame3.exe']=bundle.get('executable')
    for rel,expected in required.items():
        source=CACHE/expected
        if not source.exists():source=GAME/rel
        assert digest(source)==expected,rel
        target=game/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    old=fixture/'old';old.mkdir()
    with zipfile.ZipFile(args.prior_zip) as archive:
        for name in archive.namelist():
            destination=(old/name).resolve()
            assert destination.is_relative_to(old.resolve()),'Unsafe ZIP entry'
        archive.extractall(old)
    old_release=next(old.glob('*/release'))
    old_package=old_release.parent
    for rel,expected in json.loads((old_package/'files.sha256.json').read_text()).items():
        assert digest(old_package/rel)==expected,rel
    report={'fixture':str(fixture),'old_package':str(args.prior_zip),'package':str(PACKAGE),'steps':[]}

    def save():
        (fixture/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')

    def run(binary,state,action):
        begin=time.monotonic()
        result=subprocess.run([str(binary),'--game',str(game),'--state',str(state),'--'+action],capture_output=True)
        message=(result.stdout+result.stderr).decode('gbk',errors='replace').strip()
        report['steps'].append({'action':action,'controller':str(binary),'state':str(state),'exit':result.returncode,
                                'seconds':round(time.monotonic()-begin,2),'output':message})
        save();assert result.returncode==0,message
        print(action,message,report['steps'][-1]['seconds'],'seconds',flush=True)
        return message

    def remove_test_directory(path):
        resolved=path.resolve()
        assert resolved.is_relative_to(fixture) and resolved!=fixture
        shutil.rmtree(resolved)

    state0=fixture/'s0';state1=fixture/'s1';state2=fixture/'s2'
    run(old_release/'RDController.exe',state0,'enable')
    # Actually delete the old program AND all its state before using the new
    # package. Its release-relative development fallback is absent too.
    remove_test_directory(old);remove_test_directory(state0)
    report['prior_package_and_state_deleted']=not old.exists() and not state0.exists();save()
    assert run(release/'RDController.exe',state1,'status')=='previous'
    run(release/'RDController.exe',state1,'enable')
    for e in manifest:assert digest(game/e.get('path'))==e.get('modified')
    for e in bundle:assert digest(game/e.get('path'))==e.get('sha256')
    history=next(state1.glob('*/history.xmls')).read_text(encoding='utf8')
    assert history.count('action="reconstruct-original"')==len(manifest)
    assert history.index('action="commit"')<history.index('action="begin-mod"')
    report['all_originals_rebuilt_from_reverse_patches']=True
    # Drop the new backups as well and recover using a completely empty store.
    remove_test_directory(state1)
    run(release/'RDController.exe',state2,'restore')
    for e in manifest:assert digest(game/e.get('path'))==e.get('original')
    for rel in {e.get('path') for e in recovery.findall('file')}|{'version_real.dll'}:
        assert not (game/rel).exists(),rel
    report['state_free_restore_and_resource_cleanup']=True;save()
    run(release/'RDController.exe',state2,'enable')
    for e in bundle:assert digest(game/e.get('path'))==e.get('sha256')
    report['passed']=True;save()
    print('PASS: deleted old package/state -> recover, clean, install; lose new state -> restore -> reinstall',flush=True)


if __name__=='__main__':main()
