"""Audit installed map containers and registrations without launching the game."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from scenario_io import Edat, Ndf, Scenario, read_areas
from formats import unpack_ndf, dictionary
from mapinfo import covers, nodes, path
from shoreline_naval import NAVAL_ENTRIES

ROOT=Path(__file__).resolve().parents[3]
GAME=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
MOD=GAME/'mods/shoreline_lab'
MAP='map_5b780e56019ce122d2d889afbcfa3a71'
SCENARIO='scenario_import_3a2c4615fba4510a30263c67be60efba'


def refs(value):
    if isinstance(value,dict):
        if 'ref' in value:yield value['ref']
        else:
            for v in value.values():yield from refs(v)
    elif isinstance(value,list):
        for v in value:yield from refs(v)


def main():
    index_count=0
    for p in MOD.rglob('*.dat'):
        e=Edat(p)
        assert hashlib.md5(e.data[e.index:e.index+e.index_size]).digest()==e.data[49:65]
        for key,(entry,_,_) in e.entries.items():
            assert hashlib.md5(e.get(key)).digest()==e.data[entry+24:entry+40],(p,key)
        index_count+=len(e.entries)
    e=Edat(MOD/'131547/NDF_Win.dat')
    assert not any(k.endswith('gfx\\everything.ndfbin') for k in e.entries)
    floor_key=next(k for k in e.entries if MAP in k and k.endswith('mapconstante.ndfbin'))
    floor=Ndf(unpack_ndf(e.get(floor_key))[0])
    floor_levels=[floor.read(i)[0]['WaterHeight'] for i in range(len(floor.objects))
                  if floor.cls(i)=='TWorldFloorStreamedMeshKdTree']
    # Imported KDT vertices use absolute Z. Keep the converter's zero offset;
    # this field cannot be inferred from the visible sea level alone.
    assert floor_levels==[0.0]*4
    menu=Ndf(unpack_ndf(e.get('pc\\ndf\\patchable\\misc\\globals.ndfbin'))[0])
    selected=[]
    for i in range(len(menu.objects)):
        if menu.cls(i)=='TModernWarfareMultiMapInfo':
            r=menu.read(i)[0]
            if SCENARIO in r.get('NetworkName',''):selected.append((i,r))
    assert len(selected)==1
    oid,registration=selected[0]
    assert registration['NbMaxPlayers']==2 and registration['GameModeAvailability']==[4]
    assert registration['IsPlayableWithNavalUnitsAndTerrestrialUnits']
    parents=[i for i in range(len(menu.objects)) if i!=oid and oid in refs(menu.read(i)[0])]
    assert parents,'New map not referenced by menu graph'
    dm=Edat(MOD/'131547/DataMap.dat')
    scene=Scenario(dm.get(next(k for k in dm.entries if k.endswith('leveldesign.scenario'))))
    n=scene.ndf;counts=Counter();positions={}
    for ref in n.read(0)[0]['GameDesignItemList']:
        item=n.read(ref['ref'])[0];addon=item['AddOn']['ref'];data=n.read(addon)[0]
        counts[n.cls(addon)]+=1;positions[data.get('Name',str(addon))]=item['Position']
        if n.cls(addon)=='TGameDesignAddOn_MaritimeCorridor':
            expected=next(angle for name,_,angle in NAVAL_ENTRIES if data['Name']=='Shoreline_'+name)
            assert abs(item['Rotation']-expected)<1e-6
    assert counts['TGameDesignAddOn_StartingPoint']==2
    assert counts['TGameDesignAddOn_StartingCommandUnit']==2
    assert counts['TGameDesignAddOn_StartingFOB']==2
    for kind in ['ReinforcementLocation','AerialCorridor','MaritimeCorridor']:
        assert counts['TGameDesignAddOn_'+kind]==2
    areas=read_areas(scene.parts[0]);assert [len(x) for x in areas]==[0,8,9,0]
    assert counts['TGameDesignAddOn_CommandPoints']==8
    assert not any(name in positions for name in ['ALPHA','BRAVO'])
    # Every capture polygon is a disjoint rectangle; adjacent edges are fine.
    bounds=[[(min(v[i] for v in a['vertices']),max(v[i] for v in a['vertices'])) for i in range(2)] for a in areas[1]]
    for i,a in enumerate(bounds):
        for j,b in enumerate(bounds[:i]):
            assert any(min(a[k][1],b[k][1])<=max(a[k][0],b[k][0]) for k in range(2)),('Overlapping command areas',i,j)
    world=Edat(MOD/f'Maps/WarGame/PC/{MAP}.dat')
    navigation=world.get('output\\mapinfo.win')
    coarse=path(navigation,0).payload
    assert sum(n[2]>0 for n in nodes(coarse))==77
    assert all(covers(coarse,(1310720*x,1310720*y)) for x,y in [(.62,.79),(.79,.62),(.62,.9885),(.9885,.62)])
    data=world.get(next(k for k in world.entries if k.endswith('occlusioninfo_wateronly.kdt')))
    # Inspect only the leading typed bounding-box fields; no opaque Storage scan.
    toc=struct.unpack_from('<Q',data,16)[0]
    table={name.rstrip(b'\0').decode():(offset,size) for name,offset,size in struct.iter_unpack('<8sQQ',data[toc+8:])}
    offset,size=table['OBJE'];obj=data[offset:offset+size]
    assert struct.unpack_from('<4I',obj)==(0,0,7,0)
    assert struct.unpack_from('<II',obj,16)==(1,11)
    assert struct.unpack_from('<II',obj,36)==(2,11)
    water_z=struct.unpack_from('<f',obj,32)[0]
    assert water_z==8525
    assert all(p[2]>water_z for name,p in positions.items() if '__deployment_command_' in name)
    assert all(positions[name][2]<water_z for name in ['CHARLIE','DELTA'])
    assert all(positions['Shoreline_'+name][2]==water_z for name in ['NavalA','NavalB'])
    for name,expected in [('NavalA',[.62,.79]),('NavalB',[.79,.62])]:
        p=positions['Shoreline_'+name]
        assert all(abs(p[i]/1310720-expected[i])<1e-6 for i in range(2))
    for area_index,name in [(0,'NavalA'),(1,'NavalB')]:
        polygon=areas[1][area_index]['vertices'];p=positions['Shoreline_'+name]
        assert min(v[0] for v in polygon)<=p[0]<=max(v[0] for v in polygon)
        assert min(v[1] for v in polygon)<=p[1]<=max(v[1] for v in polygon)
    textures=Edat(MOD/'131547/ZZ_2.dat')
    previews=[k for k in textures.entries if f'map\\levelbuild\\{MAP}' in k]
    assert len(previews)==3
    language=Edat(MOD/'131547/ZZ_Win.dat')
    text=language.get('pc\\localisation\\us\\localisation\\maps.dic')
    assert dictionary(text)[bytes.fromhex('28c3220329011a75')].decode('utf-16-le')=='#1vs1 #land_sea Shoreline Lab 1v1'
    report={'archive_entries_verified':index_count,'menu_object':oid,'menu_parent_objects':parents,
            'mode':'Conquest','mixed_land_naval':True,'root_item_counts':dict(counts),
            'area_counts':[len(x) for x in areas],'water_z':water_z,'positions':positions,
            'preview_entries':previews,'display_name':'Shoreline Lab 1v1',
            'unit_database_override_absent':True,'gameplay_verified':False}
    out=ROOT/'development/build/shoreline-lab/installed-audit.json'
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
