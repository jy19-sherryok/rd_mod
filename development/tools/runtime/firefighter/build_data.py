"""Private Chinese IL-102 firefighter overlay above the installed air EW layer."""
import hashlib,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,token,digest
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from special_category.build import export_units

STAGE=ROOT/'development/build/firefighter'
CONFIG=ROOT/'development/mod/firefighter.json'

def recipe(e,c):
    d=e.db;ref=e.ref;donor=c['donor'];u=d.read(donor);mods=dict(u['Modules'])
    key='firefighter/IL102';unit=e.clone(donor,key+'/unit');name=token(c['name'])
    company=d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']['ref']
    private_company=e.clone(company,key+'/company');cm=[]
    for k,r in d.read(company)['Modules']:
        inner=body(d,r);row=d.read(inner);fields={}
        if 'CompanyName' in row:fields['CompanyName']=name.hex()
        if 'NbUniteInCompagnieMax' in row:fields.update(NbUniteInCompagnieMax=1,NbUniteInCompagnieToSpawn=1)
        if fields:
            if d.cls(r['ref'])=='TModuleSelector':r=ref(e.selector(r['ref'],key+'/company-'+k,**fields)[0])
            else:copy=e.clone(inner,key+'/company-'+k);e.patch(copy,**fields);r=ref(copy)
        cm.append([k,r])
    e.patch(private_company,Modules=cm,ClassNameForDebug='Company_RD_IL102_FIRE',_ShortDatabaseName='Descriptor_Company_RD_IL102_FIRE')
    mods['CompanyUnit']=ref(e.selector(mods['CompanyUnit']['ref'],key+'/company-link',CompanyDescriptor=ref(private_company))[0])
    mods['TypeUnit']=ref(e.selector(mods['TypeUnit']['ref'],key+'/type',NameInMenuToken=name.hex(),MotherCountry='CHI')[0])
    wm=d.read(body(d,mods['WeaponManager']));turrets=[];bombs=[]
    for tr in wm['TurretDescriptorList']:
        mounts=[];changed=False
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            a=d.read(mr['ref'])['Ammunition']['ref'];ammo=d.read(a)
            if ammo.get('ProjectileType')==4:
                copy=e.clone(a,key+f'/bomb-{a}')
                e.patch(copy,PhysicalDamages=c['bomb_damage'],SuppressDamages=c['bomb_suppression'])
                mount=e.clone(mr['ref'],key+f'/mount-{mr["ref"]}');e.patch(mount,Ammunition=ref(copy));mounts.append(ref(mount));changed=True
                bombs.append({'source':a,'ammunition':copy,'radius':ammo['RadiusSplashPhysicalDamages']})
            else:mounts.append(mr)
        if changed:
            copy=e.clone(tr['ref'],key+f'/turret-{tr["ref"]}');e.patch(copy,MountedWeaponDescriptorList=mounts);turrets.append(ref(copy))
        else:turrets.append(tr)
    assert bombs
    mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],key+'/weapons',TurretDescriptorList=turrets)[0])
    app=d.read(body(d,mods['ApparenceModel']));carrier=app['Depiction']['ref'];template=d.read(carrier)['DepictionTemplate']['ref']
    children=d.read(template)['SubDepictions'];retained=[r for r in children if not d.read(r['ref']).get('Anchor','').casefold().startswith(('pilot','pilote'))]
    assert any(d.read(r['ref']).get('IdName')=='Landing Gear' for r in retained)
    appearance=e.clone(template,key+'/appearance-template');e.patch(appearance,SubDepictions=retained)
    copy=e.clone(carrier,key+'/appearance-carrier');e.patch(copy,DepictionTemplate=ref(appearance))
    original=mods['ApparenceModel']['ref']
    if d.cls(original)=='TModuleSelector':private=e.selector(original,key+'/appearance',Depiction=ref(copy))[0]
    else:private=e.clone(original,key+'/appearance');e.patch(private,Depiction=ref(copy))
    mods['ApparenceModel']=ref(private)
    e.patch(unit,Factory=14,MotherCountry='CHI',Nationalite=1,NameInMenuToken=name.hex(),
        TextureMotherCountryForInterface=d.read(20807)['TextureMotherCountryForInterface'],
        Modules=list(mods.items()),ClassNameForDebug='Unit_RD_IL102_FIRE',_ShortDatabaseName='Descriptor_Unit_RD_IL102_FIRE')
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=d.read(serializer)['PactUnitIds'];sid=next(i for i in range(1,2048) if i not in dict(ids))
    e.patch(serializer,PactUnitIds=ids+[[sid,ref(unit)]])
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(unit)])
    smoke=e.clone(c['smoke_donor'],key+'/smoke');smoke_mods=dict(d.read(c['smoke_donor'])['Modules'])
    source=body(d,smoke_mods['SmokeModule']);private=e.clone(source,key+'/smoke-module');e.patch(private,TimeToLive=c['smoke_seconds'])
    smoke_mods['SmokeModule']=ref(private);e.patch(smoke,Modules=list(smoke_mods.items()),ClassNameForDebug='Smoke_RD_Firefighter_60mm_10s',_ShortDatabaseName='Descriptor_Smoke_RD_Firefighter_60mm_10s')
    return {'name':c['name'],'unit':unit,'company':private_company,'donor':donor,'serializer_id':sid,'source':'IL102_FIRE','smoke':smoke,'smoke_module':private,'bombs':bombs,'appearance_template':appearance,'removed_pilots':len(children)-len(retained)}, {name:c['name'].encode('utf-16le')}

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore firefighter before build'
    lower=json.loads((STAGE.parent/'airborne-ew/deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat')
    archive=Edat(source);e=AircraftEditor(archive.get(MEMBER));config=json.loads(CONFIG.read_text())
    unit,labels=recipe(e,config);packed,after=e.finish();packed=export_units(packed,[unit]);archive.write(STAGE/'NDF_Win.dat',{MEMBER:packed});final=AircraftEditor(packed).db
    changes=[i for i in range(len(e.db.o)) if after.o[i]!=e.db.o[i]];assert changes==[18632,122358]
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),labels,{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    guid=lambda i:'{{'+','.join(str(x) for x in bytes.fromhex(final.read(i)['DescriptorId']))+'}}'
    lines=['#pragma once','#include <array>','#include <cstdint>','namespace rd::firefighter::data {','using Guid=std::array<std::uint8_t,16>;',f'inline const Guid smoke={guid(unit["smoke"])};', 'struct Bomb {Guid guid;float radius;};',f'inline const std::array<Bomb,{len(unit["bombs"])}> bombs{{{{']
    lines += [f'Bomb{{{guid(b["ammunition"])},{b["radius"]:.9f}f}},' for b in unit['bombs']];lines+=['}};','}'];(STAGE/'firefighter_data.h').write_text('\n'.join(lines)+'\n')
    shutil.copy2(STAGE.parent/'airborne-ew/air_ew_data.h',STAGE/'air_ew_data.h')
    import awacs.build_data as awacs_builder
    old=awacs_builder.STAGE;awacs_builder.STAGE=STAGE
    try:awacs_builder.header(final,json.loads((STAGE.parent/'awacs/data/report.json').read_text()))
    finally:awacs_builder.STAGE=old
    report={'source_sha256':digest(source),'ndf_sha256':digest(STAGE/'NDF_Win.dat'),'config_sha256':digest(CONFIG),'unit':unit,'modified_original_objects':changes,'original_objects':len(e.db.o)}
    (STAGE/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
