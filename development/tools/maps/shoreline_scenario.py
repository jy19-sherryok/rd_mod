"""Author a square 1v1 scenario export from public game CNDF schemas."""
import json
import math
from pathlib import Path
import struct
import sys
import uuid

from edat_create import create, Edat
from ndf_source import Builder, unpack

ROOT=Path(__file__).resolve().parents[3]
from scenario_io import Ndf

WORK=ROOT/'development/build/shoreline-lab'
WORLD=1310720
NAME='shoreline_lab_1v1'
OLD='_2x2_Tension_2vs2_CONQ'
SEED=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/Maps/WarGame/PC/_2x2_Showroom_v2_v11.dat')


def v2(x,y):return (33,[x*WORLD,y*WORLD])
def v3(x,y,z=0):return (11,[x*WORLD,y*WORLD,z])
def arr(v):return (17,list(v))
def guid(name):return (26,uuid.uuid5(uuid.NAMESPACE_URL,'shoreline-lab/'+name).bytes)


# Opening alliance applies to deployment zones. Reinforcement corridors retain
# NumAlliance=-1; occupation of their command area determines access in play.
HOMES=[('HomeA',(.025,.73,.70,.985),0),('HomeB',(.73,.025,.985,.70),1)]
# Deployment zones become native command areas during conversion. Do not put
# separate ALPHA/BRAVO areas over them: the engine can capture the inner area
# while leaving the surrounding reinforcement area neutral.
# Keep the sea objectives separate from both deployment strips as well.
ZONES=[('CHARLIE',(.30,.60,.43,.70),1),('DELTA',(.60,.30,.70,.43),1),
       ('ECHO',(.20,.45,.35,.57),1),('FOXTROT',(.45,.20,.57,.35),1),
       ('GOLF',(.43,.43,.57,.57),1),('HOTEL',(.73,.73,.88,.88),1)]
ENTRIES=[('LandA','ReinforcementLocation',(.005,.79),(.07,.79)),
         ('LandB','ReinforcementLocation',(.79,.005),(.79,.07)),
         ('AirA','AerialCorridor',(.005,.75),(.07,.75)),
         ('AirB','AerialCorridor',(.75,.005),(.75,.07))]


def metadata(b,name,ranking):
    return {'Name':b.string(name),'Ranking':b.string(ranking),'GUID':guid(name)}


def center(box):return ((box[0]+box[2])/2,(box[1]+box[3])/2)
def home_anchor(alliance):return (.08,.79) if alliance==0 else (.79,.08)
def polygon(box):
    x0,y0,x1,y1=box
    return [(x0,y0),(x0,y1),(x1,y1),(x1,y0),(x0,y0)]


def zones(kind,rows):
    n=Ndf((WORK/f'scenario-compiled/{kind}.ndfbin').read_bytes());b=Builder(n)
    b.add('TMapAreaSet',{'Areas':arr(b.ref(i+1,'TMapArea') for i in range(len(rows)))})
    count=len(rows)
    for i,(name,box,extra) in enumerate(rows):
        x,y=center(box)
        if kind=='DeploymentZone':x,y=home_anchor(extra)
        fields={'BasePolygon2D':arr(v2(*p) for p in polygon(box)),'Center':v3(x,y,25800)}
        if kind!='PlayableZone':
            cls='TGameDesignAddOn_'+('DeploymentZone' if kind=='DeploymentZone' else 'CommandPoints')
            fields['AddOn']=b.ref(count+1+i,cls)
        if kind=='DeploymentZone':fields['Rotation']=(5,0. if extra==0 else math.pi/2)
        b.add('TMapArea',fields)
    if kind!='PlayableZone':
        for name,box,extra in rows:
            fields=metadata(b,name,'DeploymentZone' if kind=='DeploymentZone' else 'CommandPoints')
            if kind=='DeploymentZone':fields.update({'AllianceNum':(2,extra),'WarmupCamPath':b.string('')})
            else:fields['Points']=(2,extra)
            b.add(cls,fields)
    return b.emit()


def leveldesign():
    n=Ndf((WORK/'scenario-compiled/LevelDesign.ndfbin').read_bytes());b=Builder(n)
    records=[]
    for name,box,points in ZONES:records.append((name,'CommandPoints',center(box),points))
    for name,box,alliance in HOMES:records.append((name,'DeploymentZone',home_anchor(alliance),alliance))
    for name,kind,start,end in ENTRIES:records.append((name,kind,((start[0]+end[0])/2,(start[1]+end[1])/2),(start,end)))
    count=len(records)
    b.add('TGameDesignDatabase',{'GameDesignItemList':arr(b.ref(i+1,'TGameDesignItem') for i in range(count))})
    for i,(name,kind,pos,extra) in enumerate(records):
        angle=math.atan2(extra[1][1]-extra[0][1],extra[1][0]-extra[0][0]) if kind in ['ReinforcementLocation','AerialCorridor'] else 0
        b.add('TGameDesignItem',{'Position':v2(*pos),'Rotation':(5,angle),'AddOn':b.ref(count+1+i,'TGameDesignAddOn_'+kind)})
    for name,kind,pos,extra in records:
        ranking={'CommandPoints':'CommandPoints','DeploymentZone':'DeploymentZone',
                 'ReinforcementLocation':'ReinforcementLocations','AerialCorridor':'AerialCorridors'}[kind]
        fields=metadata(b,name,ranking)
        if kind=='CommandPoints':fields['Points']=(2,extra)
        elif kind=='DeploymentZone':fields.update({'AllianceNum':(2,extra),'WarmupCamPath':b.string('')})
        else:fields.update({'NumAlliance':(2,-1),'StartPosition':v3(*extra[0]),'EndPosition':v3(*extra[1])})
        b.add('TGameDesignAddOn_'+kind,fields)
    return b.emit()


def editor_items(playable=(.001,.001,.999,.999)):
    n=Ndf((WORK/'original-scenario-items.ndfbin').read_bytes());b=Builder(n);b.topos=[0,1]
    shapes=[('Playable_Zone','Playable',playable,None,0)]
    shapes += [('Command_Zone',name,box,'CommandPoints',points) for name,box,points in ZONES]
    shapes += [('Deployment_Zone',name,box,'DeploymentZone',alliance) for name,box,alliance in HOMES]
    shapes += [('Tag_ReinforcementAir' if kind=='AerialCorridor' else 'Tag_ReinforcementLand',name,
                (start,end),kind,-1) for name,kind,start,end in ENTRIES]
    b.add('TSaveDescriptorItemList',{'Items':arr(b.ref(i+2,'TSaveDescriptorItemPath') for i in range(len(shapes)))})
    b.add('TSaveDescriptorPatternSet',{})
    addons=[x for x in shapes if x[3]]
    addon_index=2+len(shapes)
    for desc,name,shape,kind,extra in shapes:
        surface=desc.endswith('_Zone')
        coords=polygon(shape)[:-1] if surface else list(shape)
        count=len(coords) if surface else len(coords)-1
        fields={}
        if kind:
            fields['AddOn']=b.ref(addon_index,'TGameDesignAddOn_'+kind);addon_index+=1
        fields.update({'Positions':arr(v3(*p) for p in coords),
                       'Handles':arr((34,[(11,[0,0,0]),(11,[0,0,0])]) for _ in range(count))})
        if surface:
            x,y=home_anchor(extra) if kind=='DeploymentZone' else center(shape)
            fields.update({'Circular':(0,True),'SurfaceCenterAxeX':(11,[1,0,0]),
                'SurfaceCenterAxeY':(11,[0,1,0]),'SurfaceCenterAxeZ':(11,[0,0,1]),'SurfaceCenterAxeT':v3(x,y)})
        fields['SegmentSceneryDescriptors']=arr(b.string(desc) for _ in range(count))
        if surface:fields['SurfaceSceneryDescriptor']=b.string(desc)
        b.add('TSaveDescriptorItemPath',fields)
    for desc,name,shape,kind,extra in addons:
        ranking={'CommandPoints':'CommandPoints','DeploymentZone':'DeploymentZone',
                 'ReinforcementLocation':'ReinforcementLocations','AerialCorridor':'AerialCorridors'}[kind]
        fields=metadata(b,name,ranking)
        if kind=='CommandPoints':fields['Points']=(2,extra)
        elif kind=='DeploymentZone':fields.update({'AllianceNum':(2,extra),'WarmupCamPath':b.string('')})
        else:fields.update({'NumAlliance':(2,-1),'StartPosition':v3(*shape[0]),'EndPosition':v3(*shape[1])})
        b.add('TGameDesignAddOn_'+kind,fields)
    data=b.emit();check=Ndf(data)
    for i in range(len(check.objects)):check.read(i)
    return data


def definitions():
    source=Edat(Path('D:/SteamLibrary/steamapps/common/WARNO/Data/PC/193438/Scenarios/'+OLD+'_Definition.dat'))
    files={}
    for key in source.entries:
        if not key.endswith('.ndfbin'):continue
        n=Ndf(unpack(source.get(key)))
        if '/MapConfiguration/' in key:n=Ndf(n.patch({0:{'DefaultNbSlotsOpened':2}}))
        b=Builder(n);b.objects=list(n.objects)
        b.strings=[s.replace(OLD,NAME).replace('_2x2_Tension','ShorelineLab') for s in n.strings]
        if '/ScenarioInfo/' in key:
            _,spans=n.read(0);start,end=spans['GUID'];relative=start-n.object_offsets[0]
            raw=bytearray(b.objects[0]);raw[relative:relative+end-start]=b.encode(guid(NAME));b.objects[0]=bytes(raw)
        files[key.replace(OLD,NAME)]=b.emit()
    return files


def build():
    folder=ROOT/'development/build/modeling/toolkit-workspace/imports/shoreline_lab/scenario'
    folder.mkdir(exist_ok=True)
    details={'Items.sav':editor_items(),'out/CommandZone.ndfbin':zones('CommandZone',ZONES),
             'out/DeploymentZone.ndfbin':zones('DeploymentZone',HOMES),
             'out/PlayableZone.ndfbin':zones('PlayableZone',[('Playable',(.001,.001,.999,.999),0)]),
             'out/LevelDesign.ndfbin':leveldesign()}
    # Preserve harmless camera/AI templates; the authored geometry above is the
    # sole source of starting zones, capture sectors and reinforcement entries.
    source=Edat(Path('D:/SteamLibrary/steamapps/common/WARNO/Data/PC/193438/Scenarios/'+OLD+'_Details.dat'))
    for key in source.entries:
        if key not in details and key!='Items.sav':details[key]=source.get(key)
    create(folder/(NAME+'_Details.dat'),details,SEED,flat=True)
    create(folder/(NAME+'_Definition.dat'),definitions(),SEED,flat=True)
    for key,data in details.items():
        if key in ['out/CommandZone.ndfbin','out/DeploymentZone.ndfbin','out/PlayableZone.ndfbin','out/LevelDesign.ndfbin']:
            check=Ndf(data)
            for i in range(len(check.objects)):check.read(i)
    report={'name':NAME,'opening_zones':HOMES,'capture_zones':ZONES,'land_air_entries':ENTRIES,
            'naval_entries_pending_native_conversion':[[.62,.79],[.79,.62]],'readback':'passed'}
    (folder/'scenario-authoring.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'folder':str(folder),'capture_zones':len(ZONES),'opening_zones':len(HOMES),'land_air_entries':len(ENTRIES)}))


if __name__=='__main__':build()
