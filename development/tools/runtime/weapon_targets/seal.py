"""Bind checked data, compiled adapters, controller and source files before install."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import ROOT,STAGE,digest


def sources():
    from weapon_targets.china import sources as china_sources
    from weapon_targets.c625 import CARD, FBX, MASTER, VISUALS, WORK, BASE_ART, BASE, baseline
    files=[p for p in (ROOT/'development/tools/runtime').rglob('*') if p.suffix in ('.py','.h','.cpp','.cmd')]
    files.extend(ROOT/'campaign/tools'/name for name in ('business.py','taipei.py','sync_units.py'))
    files += [ROOT/'development/tools/model_probe/prepare_c625.py',FBX,VISUALS,
              ROOT/'development/tools/controller/formats.py',ROOT/'development/tools/model_probe/shared_liveries.py',
              ROOT/'development/mod/shared_liveries.json',MASTER]
    if BASE_ART:
        files.append(BASE/'report.json')
        files.extend(BASE/'c625'/rel for rel in baseline()['c625']['resources'])
    else:
        files.append(CARD)
    art=json.loads((ROOT/'development/mod/shared_liveries.json').read_text())['units']['C625E']
    files.append(WORK/'imports/shared'/art['country']/(art['scheme']+'.png'))
    files += [ROOT/'development/mod/weapon_targets.json',ROOT/'development/mod/loitering.json',ROOT/'development/tools/controller/Controller.cs']
    files += [ROOT/'development/tools/audit/reader.py', ROOT/'development/tools/controller/ndf_objects.py']
    files.append(ROOT/'development/tools/maps/edat_create.py')
    files += [ROOT/'development/tools/model_probe'/name for name in ('prepare_071.py','export_071.py')]
    files += china_sources()
    files.append(ROOT/'development/mod/ground_055.json')
    files.append(ROOT/'development/mod/ship_movement.json')
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}


def payloads(stage):
    paths=[stage/'NDF_Win.dat',stage/'ZZ_Win.dat',
            stage/'runtime/smoke_capture.wrgp.dll',stage/'controller/RDController.exe',stage/'verification.json',
            ROOT/'development/build/air-command/runtime/air_command.wrgp.dll',
            ROOT/'development/build/air-command/runtime/build.json',stage/'runtime/special_category.wrgp.dll']
    paths += [stage/'missile_data.h',stage/'missile/report.json',stage/'missile/NDF_Win.dat']
    paths += [stage/'loitering_data.h',stage/'loitering/report.json',stage/'loitering/NDF_Win.dat']
    paths += [stage/'report.json',stage/'chi-plan.json']+list(stage.glob('*.h'))
    paths += [stage/'c625'/rel for rel in json.loads((stage/'report.json').read_text()).get('c625',{}).get('resources',{})]
    return {str(p.relative_to(ROOT)):digest(p) for p in paths}


def validate(stage):
    r=json.loads((stage/'sealed.json').read_text())
    if r['sources']!=sources():raise RuntimeError('Source changed since sealed build; rebuild/verify/seal first')
    if r['payloads']!=payloads(stage):raise RuntimeError('Candidate changed since sealed build')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    if args.check:validate(STAGE);print('PASS: source and candidate fingerprints');return
    v=json.loads((STAGE/'verification.json').read_text());assert v['status']=='passed'
    r=dict(sources=sources(),payloads=payloads(STAGE),source_controller_sha256=digest(ROOT/'release/RDController.exe'))
    (STAGE/'sealed.json').write_text(json.dumps(r,indent=2));print('Sealed weapon-targets candidate')


if __name__=='__main__':main()
