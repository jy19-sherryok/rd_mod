"""Build KJ-2000 and private aura ammunition above the installed SPECIAL layer."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Editor,Edat,MEMBER,ROOT,dictionary,extend_dictionary
from fpv.deploy import ACTIVE,GAME
from special_category.build import export_units
from awacs.graph_import import import_unit
from awacs.eligibility import radar_asm

STAGE=ROOT/'development/build/awacs/data'
SOURCE=ACTIVE/'131544/NDF_Win.dat'
ASSETS=ROOT/'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/.dist'
def token(name):return (int.from_bytes(hashlib.sha256(('rd_mod/awacs/'+name).encode()).digest()[:8],'little')&((1<<60)-1)).to_bytes(8,'little')
UNIT_TOKEN,RADAR_TOKEN=token('kj2000'),token('radar')
def body(d,r):
    oid=r['ref'];return d.read(oid)['Default']['ref'] if d.cls(oid)=='TModuleSelector' else oid
def recipe(e,uid):
    d=e.db;ref=e.ref;u=d.read(uid);modules=dict(u['Modules'])
    e.patch(uid,Factory=14,MotherCountry='CHI',Nationalite=1,NameInMenuToken=UNIT_TOKEN.hex(),
        ProductionYear=2003,ProductionPrice=[250]*5,MaxPacks=2,MaxDeployableAmount=[0,2,0,1,0],
        ShowInMenu=[True]*5,ClassNameForDebug='Unit_RD_AWACS_KJ2000_CHI',
        _ShortDatabaseName='Descriptor_Unit_RD_AWACS_KJ2000_CHI')
    # Toolkit unit cloning historically defaulted some aircraft companies to
    # four vehicles; enforce one native aircraft and one company label.
    company=body(d,modules['CompanyUnit']);cid=d.read(company)['CompanyDescriptor']['ref']
    cm=dict(d.read(cid)['Modules'])
    for key,r in cm.items():
        bid=body(d,r);row=d.read(bid)
        if 'NbUniteInCompagnieMax' in row:
            e.patch(bid,NbUniteInCompagnieMax=1,NbUniteInCompagnieToSpawn=1)
        if 'CompanyName' in row:e.patch(bid,CompanyName=UNIT_TOKEN.hex())
    typ=d.read(modules['TypeUnit']['ref'])
    for tid in [typ['Default']['ref']]+[d.read(r['ref']).get('Descriptor',{}).get('ref') for r in typ.get('Selection',[])]:
        if tid is not None:e.patch(tid,NameInMenuToken=UNIT_TOKEN.hex())
    # Use a ballistic donor, with no projectile/missile entity, no targetable
    # range and no automatic or forced reflex fire. Retained main stock=1
    # keeps the native automatic ammunition-EVAC condition false.
    radar=e.clone(92674,'awacs/radar-ammunition')
    hit=e.clone(95273,'awacs/radar-hit')
    e.patch(hit,HitProbability=0.0,HitProbabilityWhileMoving=0.0,MinimalHitProbability=0.0,MinimalCritProbability=0.0)
    e.patch(radar,Name=RADAR_TOKEN.hex(),TypeArme=RADAR_TOKEN.hex(),TypeName=RADAR_TOKEN.hex(),
        PorteeMaximale=0.0,PorteeMaximaleTBA=0.0,PorteeMaximaleHA=0.0,PorteeMaximaleBateaux=0.0,
        PorteeMinimale=0.0,PorteeMinimaleTBA=0.0,PorteeMinimaleHA=0.0,
        PhysicalDamages=0.0,SuppressDamages=0.0,RadiusSplashPhysicalDamages=0.0,
        RadiusSplashSuppressDamages=0.0,RayonPinned=0.0,FireTriggeringProbability=0.0,
        TirReflexe=False,InterdireTirReflexe=True,FX_tir_sans_physic=True,NoiseDissimulationMalus=0.0,
        # CEFA2A divides the native stock record by its per-round supply cost.
        # A non-firing round still requires a positive accounting cost.
        NbTirParSalves=1,AffichageMunitionParSalve=1,TempsEntreDeuxSalves=1.0,SupplyCost=1,
        HitRollRule=ref(hit))
    mount=e.clone(79057,'awacs/radar-mount');e.patch(mount,Ammunition=ref(radar),SalvoStockIndex=0,SalvoStockIndex_ForInterface=0,TirContinu=False)
    turret=e.clone(57835,'awacs/radar-turret');e.patch(turret,MountedWeaponDescriptorList=[ref(mount)])
    wm,_=e.selector(modules['WeaponManager']['ref'],'awacs/weapon-manager',TurretDescriptorList=[ref(turret)],
        Salves=[1]+[-1]*28,HasMainSalvo=True,SalvoIsMainSalvo=[True])
    modules['WeaponManager']=ref(wm)
    # Remove donor bomb and missile payload display; keep native landing gear.
    modules.pop('MissileCarriage',None)
    # Remove the donor's separate pilot mesh, rather than moving its anchor.
    # Only the newly imported appearance template is edited; native gear stays.
    appearance=d.read(body(d,modules['ApparenceModel']))
    carrier=d.read(appearance['Depiction']['ref'])
    template=carrier['DepictionTemplate']['ref'];depiction=d.read(template)
    assert template>=uid, 'Refuse editing a shared pre-existing appearance'
    children=depiction['SubDepictions']
    pilots=[r for r in children if d.read(r['ref']).get('Anchor','').casefold() in ('pilot','pilote')]
    retained=[r for r in children if r not in pilots]
    assert any(d.read(r['ref']).get('IdName')=='Landing Gear' for r in retained)
    e.patch(template,SubDepictions=retained)
    fuel,_=e.selector(modules['Fuel']['ref'],'awacs/fuel',FuelMoveDuration=600.0)
    modules['Fuel']=ref(fuel)
    e.patch(uid,Modules=list(modules.items()))
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=d.read(serializer)['PactUnitIds'];used=set(dict(ids));sid=next(i for i in range(1,2048) if i not in used)
    e.patch(serializer,PactUnitIds=ids+[[sid,ref(uid)]])
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    playable=d.read(catalog)['PlayableUnits'];assert ref(uid) not in playable
    e.patch(catalog,PlayableUnits=playable+[ref(uid)])
    # Radar AA and radar ASMs only. Native RAD tags omit most air/shore ASMs,
    # so classify those through their actual bound missile descriptors.
    pairs=[]
    for oid in range(len(d.o)):
        if d.cls(oid)!='TAmmunition':continue
        row=d.read(oid)
        air=row.get('Guidance')==1 and any(row.get(k,0)>0 for k in ('PorteeMaximaleHA','PorteeMaximaleTBA'))
        sea=radar_asm(d,row)
        if not (air or sea):continue
        if 'HitRollRule' not in row:continue
        ammo=e.clone(oid,f'awacs/enhanced-ammo/{oid}')
        rule=e.clone(row['HitRollRule']['ref'],f'awacs/enhanced-hit/{oid}')
        hr=d.read(row['HitRollRule']['ref'])
        e.patch(rule,**{k:min(.9,hr[k]*1.5) for k in ('HitProbability','HitProbabilityWhileMoving') if k in hr})
        ranges=(['PorteeMaximaleTBA','PorteeMaximaleHA'] if air else [])+(['PorteeMaximaleBateaux'] if sea else [])+['PorteeMaximaleProjectile']
        e.patch(ammo,HitRollRule=ref(rule),**{k:row[k]*1.25 for k in ranges if row.get(k,0)>0})
        pairs.append({'source':oid,'enhanced':ammo,'rule':rule,'fire_and_forget':bool(row.get('IsFireAndForget')),
            'air_radar':air,'anti_ship':sea})
    return {'unit':uid,'company':cid,'source':'AWACS_KJ2000','serializer_id':sid,'radar':radar,'ammo_pairs':pairs,
        'appearance_template':template,'removed_pilots':len(pilots)}

def header(db,report):
    def guid(oid):return '{'+','.join(str(x) for x in bytes.fromhex(db.read(oid)['DescriptorId']))+'}'
    rows=['#pragma once','#include <array>','#include <cstdint>','namespace rd::awacs::data {',
        'struct Platform { std::array<std::uint8_t,16> guid; unsigned kind; bool provider; };']
    platforms=[]
    for i in range(len(db.o)):
        if db.cls(i)!='TUniteAuSolDescriptor':continue
        u=db.read(i);modules=dict(u.get('Modules',[]))
        kind=1 if 'AttacheAeroport' in modules else 2 if u.get('UnitMovingType')==9 else 0
        if u.get('UnitMovingType')==7 or (u.get('UnitMovingType')==6 and kind!=1):kind=3
        platforms.append(f'    Platform{{{guid(i)},{kind},{str(i==report["unit"]).lower()}}},')
    rows+= [f'inline const std::array<Platform,{len(platforms)}> platforms{{{{',*platforms,'}};',
        'struct Ammo { std::array<std::uint8_t,16> base,boosted; bool fire_and_forget,anti_ship; };',
        f'inline const std::array<Ammo,{len(report["ammo_pairs"])}> ammunition{{{{']
    for p in report['ammo_pairs']:rows.append(f'    Ammo{{{guid(p["source"])},{guid(p["enhanced"])},{str(p["fire_and_forget"]).lower()},{str(p["anti_ship"]).lower()}}},')
    rows+=['}};',f'inline const std::array<std::uint8_t,16> radar_guid{guid(report["radar"])};','}']
    (STAGE/'awacs_data.h').write_text('\n'.join(rows)+'\n',encoding='utf8')

def main():
    STAGE.mkdir(parents=True,exist_ok=True)
    state=STAGE.parent/'deployment.json'
    if state.exists() and json.loads(state.read_text())['status']=='installed':
        raise RuntimeError('Restore AWACS before building against the lower layers')
    archive=Edat(SOURCE);raw=archive.get(MEMBER)
    imported,uid,mapping=import_unit(raw,Edat(ASSETS/'131544/NDF_Win.dat').get(MEMBER),'Unit_XJU9_KJ2000_CHI')
    e=Editor(imported);report=recipe(e,uid);packed,verified=e.finish()
    packed=export_units(packed,[report]);target=STAGE/'NDF_Win.dat';archive.write(target,{MEMBER:packed})
    assert Edat(target).get(MEMBER)==packed
    final=Editor(packed).db
    # Every existing object other than the two registration lists is untouched
    # by the import; existing custom units and their model references survive.
    original=Editor(raw).db
    changed=[i for i in range(len(original.o)) if final.o[i]!=original.o[i]]
    assert {original.cls(i) for i in changed}=={'TShowRoomDeckSerializer','TAllUnits'},changed
    header(final,report)
    loc_source=ACTIVE/'130278/131544/ZZ_Win.dat';loc=Edat(loc_source);changes={}
    for n in loc.entries:
        if not n.endswith(r'\localisation\unites.dic'):continue
        changes[n]=extend_dictionary(loc.get(n),{UNIT_TOKEN:'KJ-2000'.encode('utf-16le'),RADAR_TOKEN:'radar'.encode('utf-16le')},{})
    loc.write(STAGE/'ZZ_Win.dat',changes)
    report.update(source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        ndf_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),original_objects=len(original.o),
        modified_original_objects=changed,imported_objects=len(mapping),unit_guid=final.read(uid)['DescriptorId'],
        radar_guid=final.read(report['radar'])['DescriptorId'],status='offline-candidate')
    (STAGE/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='ammo_pairs'},indent=2))
if __name__=='__main__':main()
