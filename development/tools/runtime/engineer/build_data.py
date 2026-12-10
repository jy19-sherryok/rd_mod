"""Private SPECIAL Chinese engineers above datalink; no install or launch."""
import json,re,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,token,digest
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from special_category.build import export_units
from datalink.build_data import target_kind
STAGE=ROOT/'development/build/engineer'
CONFIG=ROOT/'development/mod/engineer.json'

def recipe(e,c):
    d=e.db;ref=e.ref;units=[];name=token(c['name']);toolname=token(c['tools_name'])
    donor=d.read(c['donor']);transport=body(d,dict(donor['Modules'])['Transportable'])
    sources=[c['donor']]+[x['ref'] for x in d.read(transport)['TransportListAvailableForSpawn']]
    for source in sources:
        key=f'engineer/v1/{source}';row=d.read(source);mods=dict(row['Modules']);unit=e.clone(source,key+'/unit')
        cid=d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']['ref'];company=e.clone(cid,key+'/company');cm=[]
        for k,r in d.read(cid)['Modules']:
            inner=body(d,r);fields={}
            if source==c['donor']:
                if 'CompanyName' in d.read(inner):fields['CompanyName']=name.hex()
                if k=='ModernWarfareOrderable':fields.update(CanShoot=False,CanAttack=False,CanMoveAndAttack=False)
            if fields:
                if d.cls(r['ref'])=='TModuleSelector':r=ref(e.selector(r['ref'],key+'/company-'+k,**fields)[0])
                else:copy=e.clone(inner,key+'/company-'+k);e.patch(copy,**fields);r=ref(copy)
            cm.append([k,r])
        e.patch(company,Modules=cm,ClassNameForDebug=f'Company_RD_ENGINEER_{source}',_ShortDatabaseName=f'Descriptor_Company_RD_ENGINEER_{source}')
        mods['CompanyUnit']=ref(e.selector(mods['CompanyUnit']['ref'],key+'/company-link',CompanyDescriptor=ref(company))[0])
        if source==c['donor']:
            mods['TypeUnit']=ref(e.selector(mods['TypeUnit']['ref'],key+'/type',NameInMenuToken=name.hex(),GenerateName=False)[0])
            radar=json.loads((STAGE.parent/'awacs/data/report.json').read_text())['radar']
            ammo=e.clone(radar,key+'/tools');e.patch(ammo,Name=toolname.hex(),TypeName=toolname.hex(),TypeArme=toolname.hex(),
                PorteeMaximale=c['contact_metres']*520/7,TempsDeVisee=c['aim_seconds'],
                TempsEntreDeuxSalves=c['interval_seconds'],TempsEntreDeuxTirs=c['interval_seconds'])
            old=d.read(body(d,mods['WeaponManager']));tr=old['TurretDescriptorList'][0]['ref']
            mr=d.read(tr)['MountedWeaponDescriptorList'][0]['ref'];mount=e.clone(mr,key+'/tools-mount')
            e.patch(mount,Ammunition=ref(ammo),SalvoStockIndex=0,SalvoStockIndex_ForInterface=0,TirContinu=False)
            turret=e.clone(tr,key+'/tools-turret');e.patch(turret,MountedWeaponDescriptorList=[ref(mount)])
            mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],key+'/tools-manager',TurretDescriptorList=[ref(turret)],Salves=[c['tools_stock']]+[-1]*28,SalvoIsMainSalvo=[False]*4)[0])
        e.patch(unit,Factory=14,Modules=list(mods.items()),ClassNameForDebug=f'Unit_RD_ENGINEER_{source}',_ShortDatabaseName=f'Descriptor_Unit_RD_ENGINEER_{source}',
                **({'NameInMenuToken':name.hex(),'AliasName':c['name']} if source==c['donor'] else {}))
        units.append({'unit':unit,'company':company,'source':f'ENGINEER_{source}','donor':source})
    # Infantry decks require their spawn transports in the same factory.
    links=e.clone(transport,'engineer/v1/transport-links');e.patch(links,TransportListAvailableForSpawn=[ref(u['unit']) for u in units[1:]])
    mods=dict(e.changes[units[0]['unit']]['Modules']);mods['Transportable']=ref(links);e.patch(units[0]['unit'],Modules=list(mods.items()))
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer');ids=d.read(serializer)['PactUnitIds'];used=set(dict(ids))
    for u in units:
        sid=next(i for i in range(1,2048) if i not in used);used.add(sid);u['serializer_id']=sid;ids=ids+[[sid,ref(u['unit'])]]
    e.patch(serializer,PactUnitIds=ids)
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits');e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(u['unit']) for u in units])
    return {'units':units,'unit':units[0]['unit'],'ammunition':ammo,'transports':links}, {name:c['name'].encode('utf-16le'),toolname:c['tools_name'].encode('utf-16le')}

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore engineer before build'
    lower=json.loads((STAGE.parent/'datalink/deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat');a=Edat(source)
    e=AircraftEditor(a.get(MEMBER));c=json.loads(CONFIG.read_text());r,labels=recipe(e,c);packed,_=e.finish();packed=export_units(packed,r['units'])
    a.write(STAGE/'NDF_Win.dat',{MEMBER:packed});d=AircraftEditor(packed).db
    changed=[i for i in range(len(e.db.o)) if e.db.o[i]!=d.o[i]];assert changed==[18632,122358],changed
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),labels,{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    for f in ('illumination_data.h','firefighter_data.h','air_ew_data.h','awacs_data.h','datalink_data.h'):shutil.copy2(STAGE.parent/'datalink'/f,STAGE/f)
    # Include new copies in the existing munition classifier as well.
    classes=sorted((bytes.fromhex(d.read(i)['DescriptorId']),target_kind(d,d.read(i))) for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor' and target_kind(d,d.read(i)) is not None)
    lines=[f'inline const std::array<TargetClass,{len(classes)}> classes{{{{']+['TargetClass{{{'+','.join(str(x) for x in g)+'}},'+str(k)+'},' for g,k in classes]+['}};']
    h=STAGE/'datalink_data.h';h.write_text(re.sub(r'inline const std::array<TargetClass,\d+> classes\{\{.*?\}\};','\n'.join(lines),h.read_text(),flags=re.S))
    naval=sorted(bytes.fromhex(d.read(i)['DescriptorId']) for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor' and d.read(i).get('UnitMovingType')==9)
    guid=lambda g:'{'+','.join(str(x) for x in g)+'}'
    header=['#pragma once','#include <array>','#include <cstdint>','namespace rd::engineer::data {','using Guid=std::array<std::uint8_t,16>;',
            'inline const Guid unit='+guid(bytes.fromhex(d.read(r['unit'])['DescriptorId']))+';',
            f'inline constexpr double radius={c["radius_metres"]*520/7:.8f};',f'inline constexpr unsigned interval={round(c["interval_seconds"]*5)};',
            f'inline constexpr double contact={c["contact_metres"]*520/7:.8f};',
            f'inline constexpr unsigned aim={round(c["aim_seconds"]*5)};',
            f'inline const std::array<Guid,{len(naval)}> naval{{{{',*['Guid'+guid(g)+',' for g in naval],'}};','}']
    (STAGE/'engineer_data.h').write_text('\n'.join(header)+'\n')
    r.update(source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),modified_original_objects=changed,naval_exclusions=len(naval))
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
