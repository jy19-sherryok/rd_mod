"""Private IL-102 sensor-equipped guided bombs above illumination; never install."""
import argparse,json,math,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,token,digest
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from special_category.build import export_units

STAGE=ROOT/'development/build/datalink'
CONFIG=ROOT/'development/mod/datalink.json'

def add_trail(e,key):
    d=e.db;ref=e.ref
    gfx=e.clone(115046,key+'/drop-gfx');e.patch(gfx,UseCurvature=False,Width=85.,ArrowLength=0.,ArrowWidth=0.,EndPathShapeMode=0)
    path=e.clone(115039,key+'/drop-path');e.patch(path,GfxPath=ref(gfx),NearClipOffset=0.,FarClipOffset=0.,Opacity=.65,GrowingDuration=0.,WaitingDuration=-2.,FadingOffDuration=0.)
    bank=list(d.read(115032)['PathDrawerBank']);assert 'rd_datalink_drop' not in dict(bank)
    e.patch(115032,PathDrawerBank=bank+[['rd_datalink_drop',ref(path)]])
    return path,gfx

def profile_header(r,c,d):
    guid=lambda i:'{{'+','.join(str(x) for x in bytes.fromhex(d.read(i)['DescriptorId']))+'}}'
    h=['#pragma once','#include <array>','#include <cstdint>','namespace rd::datalink::data {','using Guid=std::array<std::uint8_t,16>;']
    for k in ('unit','ammunition','projectile'):h.append(f'inline const Guid {k}={guid(r[k])};')
    h += [f'inline constexpr float initial_speed={r["initial_speed"]:.8f}f;',f'inline constexpr float search_radius={c["search_radius_metres"]*520/7:.8f}f;',
          f'inline constexpr float search_cosine={math.cos(math.radians(c.get("search_angle_degrees",360)/2)):.8f}f;',
          f'inline constexpr std::array<unsigned,3> limits{{{c["target_limits"]["tank"]},{c["target_limits"]["vehicle"]},{c["target_limits"]["infantry"]}}};',
          'struct Profile {Guid ammunition;float initial_speed,search_radius;std::array<unsigned,3> limits;bool ballistic;float search_cosine;bool inherit_carrier_velocity;};',
          'inline const std::array<Profile,1> profiles{{Profile{ammunition,initial_speed,search_radius,limits,true,search_cosine,'+str(c.get('inherit_carrier_velocity',False)).lower()+'}}};']
    classes=sorted(set((bytes.fromhex(d.read(i)['DescriptorId']),target_kind(d,d.read(i))) for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor' and target_kind(d,d.read(i)) is not None))
    h+=['struct TargetClass {Guid guid;unsigned kind;};',f'inline const std::array<TargetClass,{len(classes)}> classes{{{{']
    h+=['TargetClass{{{'+','.join(str(x) for x in g)+'}},'+str(k)+'},' for g,k in classes]+['}};','}']
    return '\n'.join(h)+'\n',len(classes)

def target_kind(d,row):
    mods=dict(row['Modules'])
    if 'GroupeCombat' in mods:return 2
    if 'MouvementHandler' not in mods:return None
    move=d.read(body(d,mods['MouvementHandler']))
    if 'FPV' in row.get('ClassNameForDebug',''):return None
    if 'HeliApparence' in mods or d.cls(body(d,mods['MouvementHandler']))=='TMouvementHandlerHelicopterDescriptor':return 1
    if 'PhysicsConfiguration' in move or 'HeliApparence' in mods:return None
    unit_type=d.read(body(d,mods['TypeUnit'])).get('TypeUnitValue',0)
    return 0 if (row.get('Factory')==9 and unit_type!=10) or unit_type==7 else 1

def recipe(e,c,isolate_carrier_vision=False):
    d=e.db;ref=e.ref;key='datalink/v1';name=token(c['name']);bomb_name=token('DATALINK FPV')
    donor=c['donor'];u=d.read(donor);mods=dict(u['Modules']);unit=e.clone(donor,key+'/aircraft')
    source_company=d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']['ref']
    company=e.clone(source_company,key+'/company');cm=[]
    for k,r in d.read(source_company)['Modules']:
        inner=body(d,r);row=d.read(inner);fields={}
        if 'CompanyName' in row:fields['CompanyName']=name.hex()
        if 'NbUniteInCompagnieMax' in row:fields.update(NbUniteInCompagnieMax=1,NbUniteInCompagnieToSpawn=1)
        if fields:
            if d.cls(r['ref'])=='TModuleSelector':r=ref(e.selector(r['ref'],key+'/company-'+k,**fields)[0])
            else:copy=e.clone(inner,key+'/company-'+k);e.patch(copy,**fields);r=ref(copy)
        cm.append([k,r])
    e.patch(company,Modules=cm,ClassNameForDebug='Company_RD_IL102_DATALINK',_ShortDatabaseName='Descriptor_Company_RD_IL102_DATALINK')
    mods['CompanyUnit']=ref(e.selector(mods['CompanyUnit']['ref'],key+'/company-link',CompanyDescriptor=ref(company))[0])
    mods['TypeUnit']=ref(e.selector(mods['TypeUnit']['ref'],key+'/type',NameInMenuToken=name.hex(),MotherCountry='CHI')[0])
    if isolate_carrier_vision:
        # Separate test build: prove a release aircraft cannot supply spotting.
        original_scanner=body(d,mods['ScannerConfiguration']);private_scanner=e.clone(original_scanner,key+'/blind-carrier')
        fields={k:0.0 for k in d.read(original_scanner) if k.startswith(('PorteeVision','Detection','OpticalStrength'))}
        fields.update(SpecializedOpticalStrengths=[],SpecializedDetections=[])
        e.patch(private_scanner,**fields);mods['ScannerConfiguration']=ref(private_scanner)
    if 'altitude_donor' in c:
        donor_mods=dict(d.read(c['altitude_donor'])['Modules']);flight=d.read(body(d,donor_mods['MouvementHandler']));alt=flight['FlyingAltitude']
        mid=e.clone(body(d,mods['MouvementHandler']),key+'/carrier-altitude');e.patch(mid,FlyingAltitude=alt,MinimalAltitude=flight['MinimalAltitude']);mods['MouvementHandler']=ref(mid)
        pos=e.clone(body(d,mods['Position']),key+'/carrier-height');e.patch(pos,LowAltitudeFlyingAltitude=alt);mods['Position']=ref(pos)
    source_ammo=c['guided_bomb_ammunition'];base=d.read(source_ammo);source_missile=base['MissileDescriptor']['ref']
    missile=e.clone(source_missile,key+'/projectile');mm=dict(d.read(source_missile)['Modules'])
    source_movement=body(d,mm['MouvementHandler']);movement=e.clone(source_movement,key+'/movement')
    agility=c['agility_multiplier'];mv=d.read(source_movement)
    e.patch(movement,Maxspeed=mv['Maxspeed']*agility,MaxAcceleration=mv['MaxAcceleration']*agility,
            AutoGyr=mv['AutoGyr']*agility,TempsDemiTour=mv['TempsDemiTour']/agility)
    mm['MouvementHandler']=ref(movement)
    fpv=dict(d.read(c['fpv_visual_donor'])['Modules'])
    # Keep a real native guided munition. No company, order or selection module.
    app=e.clone(body(d,fpv['ApparenceModel']),key+'/fpv-appearance');e.patch(app,PickableObject=False)
    if 'model_resource' in c:
        ac=d.read(body(d,fpv['ApparenceModel']))['Depiction']['ref'];template=d.read(ac)['DepictionTemplate']['ref'];depictions=[]
        for index,item in enumerate(d.read(template)['DepictionAlternatives']):
            dep=e.clone(item['ref'],key+f'/visual-{index}');mesh=e.clone(d.read(item['ref'])['MeshDescriptor']['ref'],key+f'/mesh-{index}')
            e.patch(mesh,FileName=c['model_resource']);e.patch(dep,MeshDescriptor=ref(mesh));depictions.append(ref(dep))
        tp=e.clone(template,key+'/fpv-template');e.patch(tp,DepictionAlternatives=depictions)
        carry=e.clone(ac,key+'/fpv-carrier');e.patch(carry,DepictionTemplate=ref(tp));e.patch(app,Depiction=ref(carry))
    mm['ApparenceModel']=ref(app)
    scanner=e.clone(body(d,fpv['ScannerConfiguration']),key+'/scanner-config')
    e.patch(scanner,OpticalStrength=c['optical_strength'],OpticalStrengthAltitude=c['optical_strength'])
    mm['ScannerConfiguration']=ref(scanner);mm['Scanner']=ref(body(d,fpv['Scanner']))
    # DA2970 admits observers only with native visibility and scanner modules.
    # A scanner configuration alone is never put in the reverse scan list.
    mm['Visibility']=ref(body(d,fpv['Visibility']))
    position=e.clone(body(d,mm['Position']),key+'/projectile-position')
    # Reverse-scan observer inputs are temporary. Do not register a native
    # munition in persistent gameplay-unit spatial indices.
    e.patch(position,InGeoDb=False,AddToHexagonMap=False,PorteurMustBeVisible=True)
    mm['Position']=ref(position)
    e.patch(missile,Modules=list(mm.items()),ClassNameForDebug='Missile_RD_Datalink_FPV',_ShortDatabaseName='Descriptor_Missile_RD_Datalink_FPV')
    ammo=e.clone(source_ammo,key+'/ammunition')
    # Retain IL-102's actual fourteen-round drop sequence and stock semantics.
    original_bomb=92584;ob=d.read(original_bomb)
    timing={k:ob[k] for k in ['TempsEntreDeuxTirs','TempsEntreDeuxFx','TempsEntreDeuxSalves','NbrProjectilesSimultanes','NbTirParSalves','AffichageMunitionParSalve']}
    timing.update(NbrProjectilesSimultanes=c['simultaneous_projectiles'],TempsEntreDeuxTirs=c['release_interval_seconds'],TempsEntreDeuxFx=c['release_interval_seconds'])
    e.patch(ammo,Name=bomb_name.hex(),TypeName=bomb_name.hex(),PhysicalDamages=c['damage_he'],
            MissileDescriptor=ref(missile),MissileTimeBetweenCorrections=0.2,FireTriggeringProbability=0.0,
            PorteeMinimale=0.0,PorteeMaximale=c['release_range_metres']*520/7,
            PorteeMinimaleBateaux=0.0,PorteeMaximaleBateaux=c['release_range_metres']*520/7,**timing)
    wm=d.read(body(d,mods['WeaponManager']));turrets=[];replaced=[]
    for tr in wm['TurretDescriptorList']:
        mounts=[];changed=False
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            ar=d.read(mr['ref'])['Ammunition']['ref']
            if d.read(ar).get('ProjectileType')==4:
                mount=e.clone(mr['ref'],key+'/mount');e.patch(mount,Ammunition=ref(ammo));mounts.append(ref(mount));changed=True;replaced.append(ar)
            else:mounts.append(mr)
        if changed:
            # The bombardier's ballistic release gate cannot launch type-5
            # guided munitions. F-117 uses this native Unit turret at the same
            # tourelle2 / weapon_effet_tag3 anchors as IL-102's bomb bay.
            turret=e.clone(57248,key+'/turret');e.patch(turret,MountedWeaponDescriptorList=mounts,
                AngleRotationMinPitch=-math.pi/2,AngleRotationMaxPitch=math.pi/2,
                OwnerTurnHisChassisVerticallyToAttack=False);turrets.append(ref(turret))
        else:turrets.append(tr)
    assert replaced==[original_bomb],replaced
    mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],key+'/weapons',TurretDescriptorList=turrets)[0])
    carrier=d.read(body(d,mods['ApparenceModel']))['Depiction']['ref'];template=d.read(carrier)['DepictionTemplate']['ref']
    children=d.read(template)['SubDepictions'];retained=[r for r in children if not d.read(r['ref']).get('Anchor','').casefold().startswith(('pilot','pilote'))]
    assert any(d.read(r['ref']).get('IdName')=='Landing Gear' for r in retained)
    appearance=e.clone(template,key+'/appearance-template');e.patch(appearance,SubDepictions=retained)
    copy=e.clone(carrier,key+'/appearance-carrier');e.patch(copy,DepictionTemplate=ref(appearance))
    original=mods['ApparenceModel']['ref']
    if d.cls(original)=='TModuleSelector':private=e.selector(original,key+'/appearance',Depiction=ref(copy))[0]
    else:private=e.clone(original,key+'/appearance');e.patch(private,Depiction=ref(copy))
    mods['ApparenceModel']=ref(private)
    e.patch(unit,Factory=14,MotherCountry='CHI',Nationalite=1,NameInMenuToken=name.hex(),
            TextureMotherCountryForInterface=d.read(20807)['TextureMotherCountryForInterface'],Modules=list(mods.items()),
            ClassNameForDebug='Unit_RD_IL102_DATALINK',_ShortDatabaseName='Descriptor_Unit_RD_IL102_DATALINK')
    add_trail(e,key)
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=d.read(serializer)['PactUnitIds'];sid=next(i for i in range(1,2048) if i not in dict(ids))
    e.patch(serializer,PactUnitIds=ids+[[sid,ref(unit)]])
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(unit)])
    speed=d.read(body(d,dict(d.read(c['speed_donor'])['Modules'])['MouvementHandler']))['Maxspeed']
    return {'unit':unit,'company':company,'serializer_id':sid,'source':'IL102_DATALINK','ammunition':ammo,
            'projectile':missile,'movement':movement,'scanner':scanner,'initial_speed':speed,
            'appearance_template':appearance,'removed_pilots':len(children)-len(retained),
            'isolated_carrier_vision':isolate_carrier_vision}, {name:c['name'].encode('utf-16le'),bomb_name:'DATALINK FPV'.encode('utf-16le')}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--isolate-carrier-vision',action='store_true');args=p.parse_args()
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore datalink before build'
    lower=json.loads((STAGE.parent/'illumination/deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat');a=Edat(source)
    e=AircraftEditor(a.get(MEMBER));c=json.loads(CONFIG.read_text());r,labels=recipe(e,c,args.isolate_carrier_vision)
    packed,after=e.finish();packed=export_units(packed,[r]);a.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    final=AircraftEditor(packed).db;changed=[i for i in range(len(e.db.o)) if e.db.o[i]!=after.o[i]];assert changed==[18632,115032,122358],changed
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),labels,{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    h,class_count=profile_header(r,c,final)
    (STAGE/'datalink_data.h').write_text(h)
    for f in ('illumination_data.h','firefighter_data.h','air_ew_data.h','awacs_data.h'):shutil.copy2(STAGE.parent/'illumination'/f,STAGE/f)
    r.update(source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),modified_original_objects=changed,original_objects=len(e.db.o),class_count=class_count)
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
