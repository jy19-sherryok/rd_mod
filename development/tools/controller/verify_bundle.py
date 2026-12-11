"""Rehearse the shipped controller against an isolated retail-file copy.

No game launch and no writes to the real installation. Requires the developer's
verified original cache to seed the copy; the player package needs no Python.
"""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
CACHE=ROOT/'controller-data/installs/870c605eb220e9160cd187b9/objects'
PACKAGE=ROOT/'development/build/friend-package/RD_Mod_0.18_Integrated_Test'

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--fixture',type=Path,required=True);args=p.parse_args()
    fixture=args.fixture.resolve();allowed=(ROOT/'development/build').resolve()
    assert fixture.is_relative_to(allowed) and not fixture.exists(),'Use a new isolated folder under development/build'
    game=fixture/'g';game.mkdir(parents=True);state=fixture/'s'
    release=PACKAGE/'release';manifest=ET.parse(release/'manifest.xml').getroot();bundle=ET.parse(release/'bundle.xml').getroot()
    required={e.get('path'):e.get('original') for e in manifest}
    required.update({e.get('base'):e.get('original') for e in bundle if e.get('kind')=='delta'})
    required['WarGame3.exe']=bundle.get('executable')
    for rel,expected in required.items():
        source=CACHE/expected
        if not source.exists():source=GAME/rel
        assert digest(source)==expected,f'Original unavailable: {rel}'
        target=game/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    print('Prepared isolated retail-file copy',fixture,flush=True)
    report={'fixture':str(fixture),'package':str(PACKAGE),'steps':[]}
    for action in ('enable','restore','enable'):
        begin=time.monotonic()
        result=subprocess.run([str(release/'RDController.exe'),'--game',str(game),'--state',str(state),'--'+action],capture_output=True)
        message=(result.stdout+result.stderr).decode('gbk',errors='replace').strip()
        report['steps'].append({'action':action,'exit':result.returncode,'seconds':round(time.monotonic()-begin,2),'output':message})
        (fixture/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
        assert result.returncode==0,message
        for item in manifest:
            expected=item.get('modified' if action=='enable' else 'original')
            assert digest(game/item.get('path'))==expected,item.get('path')
        if action=='enable':
            for item in bundle:assert digest(game/item.get('path'))==item.get('sha256'),item.get('path')
            system=Path(os.environ['WINDIR'])/'SysWOW64/version.dll'
            assert digest(game/'version_real.dll')==digest(system)
        else:assert not any((game/name).exists() for name in ('version.dll','version_real.dll'))
        print(action,'PASS',report['steps'][-1]['seconds'],'seconds',flush=True)
    report['passed']=True;report['bundle_files']=len(bundle);report['retail_files']=len(required)
    (fixture/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('PASS: isolated first install, exact restored retail hashes/proxy removal, and repeat enable',flush=True)

if __name__=='__main__':main()
