"""Run the official local WARNO map build steps, with persistent stage logs.

No Wargame installation or launch is performed by this helper.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/WARNO')
SOURCE=ROOT/'development/build/modeling/toolkit-workspace/imports/shoreline_lab/ShorelineLab'
LOCAL=Path.home()/'Saved Games/EugenSystems/WARNO'
LOGS=ROOT/'development/build/shoreline-lab/build-logs'


def run(name,args,cwd):
    LOGS.mkdir(parents=True,exist_ok=True)
    stamp=time.time_ns()
    log=LOGS/f'{stamp}-{name}.log'
    startup=subprocess.STARTUPINFO()
    startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow=0
    print(f'Starting {name}: {log}',flush=True)
    with log.open('wb') as stream:
        completed=subprocess.run([str(x) for x in args],cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,
                                 startupinfo=startup)
    print(f'{name}: exit {completed.returncode}',flush=True)
    if completed.returncode:
        print(log.read_text(encoding='utf-8',errors='replace')[-6000:],flush=True)
        raise RuntimeError(f'{name} failed: {completed.returncode}')


def build(stage,sync):
    if sync:
        target=LOCAL/'LevelBuild/ShorelineLab'
        assert target.is_dir() and 'ShorelineLab' in (target/'Map.ndf').read_text()
        for p in SOURCE.iterdir():
            if p.is_file() and p.suffix not in ['.dat']:
                shutil.copy2(p,target/p.name)
        print(f'Synchronized source into {target}',flush=True)
    tools=GAME/'Tools'
    if stage in ['all','generate']:
        run('generate',[GAME/'WARNO.exe','CommonData:Clusters/Bootstrap/ClusterBootstrapGeneration.ndf',
                        '-headless','-uselocaldata'],tools)
        run('cook',[tools/'AssetCooker.exe','-e','ProgDir:/CoreCatalog.cat','-g','../Gen','-l','EugenSystems/WARNO'],tools)
    if stage in ['all','bake']:
        run('bake',[GAME/'WARNO.exe','CommonData:Clusters/Bootstrap/ClusterBootstrapBaking.ndf',
                    '-uselocaldata','-mapname','ShorelineLab'],tools)
    if stage in ['all','pack']:
        run('pack-source',[tools/'DataPacker.exe','pack','DataPacking/datapack_local_maps.ndf',
                           '-gendir','../Gen','-local-data','EugenSystems/WARNO'],tools)
        run('pack-baked',[tools/'DataPacker.exe','pack','DataPacking/datapack_baked_map.ndf',
                         '../Gen/DatasMap/MapName.ndf','-gendir','../Gen','-local-data',
                         'EugenSystems/WARNO','-outputdir',LOCAL/'Datapacks/Maps'],tools)
        for p in (LOCAL/'Datapacks/Maps').glob('ShorelineLab*.dat'):
            shutil.copy2(p,SOURCE/p.name)
        print(json.dumps({'stage':'packed','maps':[p.name for p in SOURCE.glob('*.dat')]}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['all','generate','bake','pack'])
    parser.add_argument('--sync-source',action='store_true')
    args=parser.parse_args();build(args.stage,args.sync_source)
