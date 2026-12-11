"""Bind checked data, compiled adapters, controller and source files before install."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import ROOT,STAGE,digest


def sources():
    files=[p for p in (ROOT/'development/tools/runtime').rglob('*') if p.suffix in ('.py','.h','.cpp','.cmd')]
    files += [ROOT/'development/mod/weapon_targets.json',ROOT/'development/mod/loitering.json',ROOT/'development/tools/controller/Controller.cs']
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}


def payloads(stage):
    paths=[stage/'NDF_Win.dat',stage/'ZZ_Win.dat',
            stage/'runtime/smoke_capture.wrgp.dll',stage/'controller/RDController.exe',stage/'verification.json',
            ROOT/'development/build/air-command/runtime/air_command.wrgp.dll']
    paths += [stage/'missile_data.h',stage/'missile/report.json',stage/'missile/NDF_Win.dat']
    paths += [stage/'loitering_data.h',stage/'loitering/report.json',stage/'loitering/NDF_Win.dat']
    paths += [stage/'report.json']+list(stage.glob('*.h'))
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
