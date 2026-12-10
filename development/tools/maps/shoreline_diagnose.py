"""Read-only comparison of native map/scenario configuration and starting items."""
import json
from pathlib import Path

from scenario_io import Edat,Ndf,Scenario
from formats import unpack_ndf

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
MOD=GAME/'mods/shoreline_lab'
SID='scenario_import_3a2c4615fba4510a30263c67be60efba'
MID='map_5b780e56019ce122d2d889afbcfa3a71'


def ndf(data):return Ndf(unpack_ndf(data)[0])


def scan_natives():
    output={}
    for label,path in [('original',ROOT/'development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat'),
                       ('map',MOD/'131547/NDF_Win.dat')]:
        e=Edat(path);matches={}
        for key in e.entries:
            if not ('mapinfo.ndfbin' in key or 'globals.ndfbin' in key or SID in key):continue
            try:n=ndf(e.get(key))
            except ValueError as ex:
                matches[key]={'error':str(ex)};continue
            records={}
            parsed={};errors={}
            for i in range(len(n.objects)):
                try:r=n.read(i)[0]
                except (ValueError,IndexError,AssertionError) as ex:
                    errors[i]=type(ex).__name__;continue
                parsed[i]=r
                if any(k in str(r) for k in [SID,MID,'Conquete_2x2_port_Wonsan','Destruction_2x2_port_Wonsan']):
                    records[i]={'class':n.cls(i),'fields':r}
            interesting={i:{k:v for k,v in r.items() if any(t in k.lower() for t in ['naval','maritime','command','fob','deploy','defeat'])}
                         for i,r in parsed.items()}
            interesting={i:v for i,v in interesting.items() if v}
            if records or (label=='map' and interesting):matches[key]={'records':records,'interaction_fields':interesting,'unread_objects':errors}
        output[label]=matches
    return output


def scene_data(path,key):
    s=Scenario(Edat(path).get(key));n=s.ndf
    referenced={r['ref'] for r in n.read(0)[0]['GameDesignItemList']}
    rows=[]
    for i in range(len(n.objects)):
        if n.cls(i)=='TGameDesignItem':
            item=n.read(i)[0];aid=item['AddOn']['ref'];kind=n.cls(aid)
            if any(k in kind for k in ['Starting','Corridor']):rows.append({'id':i,'active':i in referenced,'item':item,'addon_class':kind,'addon':n.read(aid)[0]})
    return rows


if __name__=='__main__':
    report=scan_natives()
    report['starting_items']={
        'original':scene_data(GAME/'Data/WARGAME/PC/48574/DataMap.dat','map\\scenario\\_2x2_port_wonsan\\leveldesign.scenario'),
        'map':scene_data(MOD/'131547/DataMap.dat',f'map\\scenario\\{SID}\\leveldesign.scenario')}
    path=ROOT/'development/build/shoreline-lab/interaction-diagnosis.json'
    path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(path)
    for label,files in report.items():
        if label=='starting_items':continue
        for name,fields in files.items():
            print(label,name, json.dumps(fields)[:5500])
    print('starting_items',json.dumps(report['starting_items'])[:11000])
