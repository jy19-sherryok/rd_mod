"""Add two native naval reinforcement points to an offline converted scenario.

Reads the installed Wonsan schema and preserves all existing AREA/GDP0 bytes.
Never writes the installed game's DataMap.dat.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import struct
import uuid

from ndf_source import Builder
from scenario_io import Edat, Ndf, Scenario, read_areas, align_scenario

DATAMAP=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Data/WARGAME/PC/48574/DataMap.dat')
WORLD=1310720
ADDON='TGameDesignAddOn_MaritimeCorridor'
# Native reinforcement code subtracts the rotated X axis from the marker.
# Point inward so the generated origin lies near the outer sea-side edge.
NAVAL_ENTRIES=[('NavalA',(.62,.79),-math.pi/2),('NavalB',(.79,.62),math.pi)]


def add_naval(data,water_z):
    scenario=Scenario(data);n=scenario.ndf
    assert not any(n.cls(i)==ADDON for i in range(len(n.objects))), 'Naval entries already present'
    baseline=Scenario(Edat(DATAMAP).get('map\\scenario\\_2x2_port_wonsan\\leveldesign.scenario')).ndf
    source=next(baseline.read(i)[0] for i in range(len(baseline.objects)) if baseline.cls(i)==ADDON)
    assert set(source)=={'Name','Ranking','GUID','NumAlliance'}
    b=Builder(n);b.objects=list(n.objects)
    b.ensure_class(ADDON,source)
    b.ensure_class('TGameDesignItem',['Position','Rotation','Scale','AddOn'])
    root,_=n.read(0)
    assert n.cls(0)=='TGameDesignItemList' and set(root)=={'GameDesignItemList'}
    refs=[b.ref(row['ref'],n.cls(row['ref'])) for row in root['GameDesignItemList']]
    added=[]
    for name,uv,angle in NAVAL_ENTRIES:
        item=len(b.objects);addon=item+1
        fields={'Position':(11,[uv[0]*WORLD,uv[1]*WORLD,water_z]),'Rotation':(5,angle),
                'Scale':(11,[1,1,1]),'AddOn':b.ref(addon,ADDON)}
        assert b.add('TGameDesignItem',fields)==item
        assert b.add(ADDON,{'Name':b.string('Shoreline_'+name),'Ranking':b.string(source['Ranking']),
            'GUID':(26,uuid.uuid5(uuid.NAMESPACE_URL,'shoreline-lab/'+name).bytes),
            'NumAlliance':(2,source['NumAlliance'])})==addon
        refs.append(b.ref(item,'TGameDesignItem'));added.append({'name':name,'item':item,'addon':addon,'uv':uv})
    # Native opening markers are consumed by the engine to allocate each
    # player's command vehicle and (when supplied by the deck) starting FOB.
    starters=[]
    for suffix in ['StartingCommandUnit','StartingFOB']:
        kind='TGameDesignAddOn_'+suffix
        donor=next(baseline.read(i)[0] for i in range(len(baseline.objects)) if baseline.cls(i)==kind)
        b.ensure_class(kind,[*donor,'AllocationPriority'])
        for team,uv,z in [('A',(.085,.785) if suffix=='StartingCommandUnit' else (.11,.78),12826.923828125),
                          ('B',(.785,.085) if suffix=='StartingCommandUnit' else (.78,.11),12824.779296875)]:
            name='Shoreline_'+suffix+'_'+team
            item=len(b.objects);addon=item+1
            b.add('TGameDesignItem',{'Position':(11,[uv[0]*WORLD,uv[1]*WORLD,z]),'Rotation':(5,0),
                                   'Scale':(11,[1,1,1]),'AddOn':b.ref(addon,kind)})
            b.add(kind,{'Name':b.string(name),'Ranking':b.string(donor['Ranking']),
                       'GUID':(26,uuid.uuid5(uuid.NAMESPACE_URL,'shoreline-lab/'+name).bytes),
                       'AllocationPriority':(2,0)})
            refs.append(b.ref(item,'TGameDesignItem'))
            starters.append({'name':name,'item':item,'addon':addon,'uv':uv})
    cls=b.classes.index('TGameDesignItemList');prop=b.props[('TGameDesignItemList','GameDesignItemList')]
    b.objects[0]=struct.pack('<II',cls,prop)+b.encode((17,refs))
    replacement=b.emit();checked=Ndf(replacement)
    for i in range(len(checked.objects)):checked.read(i)
    assert len(checked.read(0)[0]['GameDesignItemList'])==len(root['GameDesignItemList'])+6
    for i in range(1,len(n.objects)):assert n.objects[i]==checked.objects[i]
    ends=[]
    geometry=read_areas(scenario.parts[0],accept_import_marker=True,end_offsets=ends)
    area=bytearray(scenario.parts[0]);normalized=0
    for pos in ends:
        if area[pos:pos+4]==b'EUG0':area[pos:pos+4]=b'END0';normalized+=1
    area=bytes(area);assert read_areas(area)==geometry
    parts=list(scenario.parts);parts[0]=area;parts[1]=replacement
    result=bytearray(data[:36]+b''.join(struct.pack('<I',len(p))+p for p in parts))
    result[10:26]=hashlib.md5(result[:10]+result[28:]).digest()
    result=align_scenario(bytes(result));check=Scenario(result)
    assert check.parts[0]==area and check.parts[2]==scenario.parts[2]
    return result,{'added':added,'starting_markers':starters,'native_NumAlliance':source['NumAlliance'],
        'schema_reference':'Wonsan Port native MaritimeCorridor','area_geometry_preserved':True,
        'area_end_markers_normalized':normalized,'area_layer_counts':[len(x) for x in geometry],
        'gdp0_preserved':True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--water-z',type=float,required=True)
    a=p.parse_args();assert a.source.resolve()!=a.output.resolve()
    result,report=add_naval(a.source.read_bytes(),a.water_z)
    a.output.write_bytes(result);a.output.with_suffix('.naval.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


def update_asset(asset,backup,water_z):
    """Update our generated WSCN resource, retaining a complete original copy."""
    assert asset.suffix=='.wscenario' and not backup.exists()
    shutil.copy2(asset,backup)
    with sqlite3.connect(asset) as c:
        rows=c.execute("SELECT pack_id,vpath,kind,target,payload FROM record WHERE vpath LIKE '%/leveldesign.scenario'").fetchall()
        assert len(rows)==1
        pack,vpath,kind,target,payload=rows[0]
        assert kind=='raw_overlay'
        updated,report=add_naval(payload,water_z)
        c.execute('UPDATE record SET payload=? WHERE pack_id=? AND vpath=? AND kind=? AND target=?',
                  (updated,pack,vpath,kind,target))
        registration=json.loads(c.execute('SELECT registration FROM scenario').fetchone()[0])
        name='Shoreline Lab 1v1'
        registration['display_name']=name
        c.execute('UPDATE scenario SET name=?,registration=?',
                  (name,json.dumps(registration,separators=(',',':')).encode()))
        count=c.execute("UPDATE record SET payload=? WHERE kind='dic_text' AND payload=?",
                        (name.encode(),b'shoreline_lab_1v1')).rowcount
        assert count>=2
        assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
    with sqlite3.connect(asset.resolve().as_uri()+'?mode=ro',uri=True) as c:
        readback=c.execute("SELECT payload FROM record WHERE vpath LIKE '%/leveldesign.scenario'").fetchone()[0]
        assert readback==updated
    report.update({'asset':str(asset),'backup':str(backup),'display_name':name,'localized_name_rows':count})
    backup.with_suffix('.naval-update.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':main()
