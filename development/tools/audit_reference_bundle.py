"""Read the actual 0.18 ZIP and reconcile its complete inventory with this build.

No package extraction, installation or writes to the game. Full source evidence
stays in an ignored JSON report; no commercial payload is copied into Git.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def audit(package,out):
    stage=ROOT/'development/build/weapon-targets'
    profile=ET.parse(ROOT/'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml').getroot()
    game=Path(profile.get('game'));report=json.loads((stage/'report.json').read_text())
    with ZipFile(package) as z:
        prefix=next(n[:-len('release/bundle.xml')] for n in z.namelist() if n.endswith('/release/bundle.xml'))
        index=json.loads(z.read(prefix+'files.sha256.json').decode('utf-8-sig'))
        verified=[]
        for name,expected in index.items():
            with z.open(prefix+name) as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
            verified.append(dict(path=name,matches=actual==expected))
        assert all(v['matches'] for v in verified),'Reference ZIP payload changed'
        bundle=ET.fromstring(z.read(prefix+'release/bundle.xml'))
        manifest=ET.fromstring(z.read(prefix+'release/manifest.xml'))
        readme_name=next(n for n in z.namelist() if n.rsplit('/',1)[-1].startswith('README_'))
        readme=z.read(readme_name).decode('utf-8-sig')
        changes=list(csv.DictReader(io.StringIO(z.read(prefix+'release/changes.csv').decode('utf-8-sig'))))
        features=[r for r in changes if r['unit_id']=='bundle']
        source=stage/'source-NDF_Win.dat';rows=[]
        # Only these four files are rebuilt. All other package-delivered game
        # assets, including models, portraits and the loader, must match exactly.
        rebuilt={'mods/ztz85iia_model_probe/131544/NDF_Win.dat':'combined NDF with mechanisms and taxonomy',
                 'mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat':'added taxonomy names',
                 'mods/ztz85iia_model_probe/smoke_capture.wrgp.dll':'combined shared runtime',
                 'mods/ztz85iia_model_probe/air_command.wrgp.dll':'routing regenerated for final NDF'}
        deployment=json.loads((stage/'deployment.json').read_text())
        for item in bundle:
            path=item.get('path');actual=digest(game/path)
            row=dict(path=path,reference=item.get('sha256'),actual=actual)
            if path in rebuilt:
                row.update(status='verified-successor',reason=rebuilt[path])
                state=deployment['files'][str(game/path)]
                assert actual==state['installed'],path
            else:
                row['status']='identical';assert actual==item.get('sha256'),path
            if path.endswith('/131544/NDF_Win.dat'):
                assert digest(source)==item.get('sha256')==report['source_sha256']
            rows.append(row)
        base=[]
        for item in manifest.findall('file'):
            actual=digest(game/item.get('path'));assert actual==item.get('modified'),item.get('path')
            base.append(dict(path=item.get('path'),matches=True))
        result=dict(reference_package=str(package),reference_zip_sha256=digest(package),
                    reference_version=bundle.get('version'),current_version=profile.get('runtimeVersion'),
                    inventory_checks=verified,game_files=rows,base_data=base,
                    readme=readme,bundle_feature_rows=features,
                    source_ndf_matches_reference=True,current_ndf_sha256=report['ndf_sha256'],
                    components=report['components'],aps_range_m=report['aps']['range_m'],
                    limits=['Local injected development baseline; the reference ZIP is not rewritten',
                            'Data and loading evidence do not replace combined combat/multiplayer/replay tests'])
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(version=result['current_version'],zip_files_verified=len(verified),
        reference_game_files=len(rows),identical=sum(r['status']=='identical' for r in rows),
        verified_successors=sum(r['status']=='verified-successor' for r in rows),
        feature_rows=len(features),source_ndf_matches_reference=True,aps_range_m=result['aps_range_m'],output=str(out))))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package',type=Path,default=ROOT/'dist/RD_Mod_0.18_Integrated_Test.zip')
    p.add_argument('--out',type=Path,default=ROOT/'development/build/weapon-targets/diagnostics/reference-bundle.json')
    a=p.parse_args();audit(a.package,a.out)
