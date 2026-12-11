"""Private NK strike drone and five-round operator inventories above LINK revision."""
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,digest,token
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
STAGE=ROOT/'development/build/fpv-variants'
CONFIG=ROOT/'development/mod/fpv_variants.json'
LOWER=STAGE.parent/'datalink-revision'

def private_module(e,mods,name,key,**fields):
    source=mods[name]['ref']
    if e.db.cls(source)=='TModuleSelector':copy=e.selector(source,key,**fields)[0]
    else:copy=e.clone(source,key);e.patch(copy,**fields)
    mods[name]=e.ref(copy)
    return copy

def recipe(e,c):
    d=e.db;ref=e.ref;key='fpv-variants/v1';name=token('NK/'+c['strike']['name'])
    old=json.loads((ROOT/'development/build/fpv/data/report.json').read_text());source=old['unit'];company_source=old['company']
    unit=e.clone(source,key+'/strike-unit');company=e.clone(company_source,key+'/strike-company')
    cm=dict(d.read(company_source)['Modules']);private_module(e,cm,'Label',key+'/label',CompanyName=name.hex())
    e.patch(company,Modules=list(cm.items()),ClassNameForDebug='Company_RD_Strike_Drone_NK',_ShortDatabaseName='Descriptor_Company_RD_Strike_Drone_NK')
    mods=dict(d.read(source)['Modules']);s=c['strike']
    private_module(e,mods,'CompanyUnit',key+'/company-link',CompanyDescriptor=ref(company))
    private_module(e,mods,'TypeUnit',key+'/type',NameInMenuToken=name.hex(),MotherCountry='NK')
    damage=d.read(body(d,mods['Damage']));common=e.clone(damage['CommonDamageDescriptor']['ref'],key+'/common-damage')
    protection=e.clone(d.read(damage['CommonDamageDescriptor']['ref'])['BlindageProperties']['ref'],key+'/armor')
    e.patch(protection,**{k:ref(s['armor_descriptor']) for k in d.read(e.sources[protection]) if k.startswith('ArmorDescriptor')})
    e.patch(common,BlindageProperties=ref(protection))
    private_module(e,mods,'Damage',key+'/health',MaxDamages=float(s['health']),MaxHPForHUD=s['health'],CommonDamageDescriptor=ref(common))
    private_module(e,mods,'MouvementHandler',key+'/movement',Maxspeed=s['speed_kmh']*52.)
    private_module(e,mods,'ScannerConfiguration',key+'/scanner',OpticalStrength=float(s['optical_strength']),OpticalStrengthAltitude=float(s['optical_strength']),SpecializedOpticalStrengths=[[6,float(s['optical_strength'])]])
    e.patch(unit,Modules=list(mods.items()),MotherCountry='NK',NameInMenuToken=name.hex(),
        TextureMotherCountryForInterface=d.read(s['operator'])['TextureMotherCountryForInterface'],
        ClassNameForDebug='Unit_RD_FPV_Strike_NK',_ShortDatabaseName='Descriptor_Unit_RD_FPV_Strike_NK')
    operators=[]
    for op in c['operators']:
        um=dict(d.read(op['unit'])['Modules']);wm=d.read(body(d,um['WeaponManager']));stocks=list(wm['Salves']);stocks[op['slot']]=c['carried']
        private_module(e,um,'WeaponManager',key+f'/operator-{op["unit"]}',Salves=stocks)
        e.patch(op['unit'],Modules=list(um.items()));operators.append(dict(op,drone=source,company=company_source))
    # Preserve both sniper weapons and every existing inventory. Add a fourth
    # stock just as NAVY SEALS does; never overwrite the sniper's third stock.
    nk=s['operator'];um=dict(d.read(nk)['Modules']);wm=d.read(body(d,um['WeaponManager']));stocks=list(wm['Salves'])
    slot=next(i for i in range(3,len(stocks)) if stocks[i]<0);stocks[slot]=c['carried']
    hunter=dict(d.read(18889)['Modules']);inventory=old['inventory_mount']
    mount=e.clone(inventory,key+'/nk-inventory');e.patch(mount,SalvoStockIndex=slot,SalvoStockIndex_ForInterface=slot)
    hw=d.read(body(d,hunter['WeaponManager']));donor=next(t['ref'] for t in hw['TurretDescriptorList'] if any(m['ref']==inventory for m in d.read(t['ref'])['MountedWeaponDescriptorList']))
    turret=e.clone(donor,key+'/nk-turret');e.patch(turret,MountedWeaponDescriptorList=[ref(mount)])
    private_module(e,um,'WeaponManager',key+'/nk-weapons',TurretDescriptorList=wm['TurretDescriptorList']+[ref(turret)],Salves=stocks)
    e.patch(nk,Modules=list(um.items()));operators.append(dict(unit=nk,slot=slot,drone=unit,company=company))
    return dict(unit=unit,company=company,operators=operators,name_token=name.hex(),source_drone=source,source_company=company_source)

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore fpv-variants first'
    lower=json.loads((LOWER/'deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    c=json.loads(CONFIG.read_text());source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat')
    a=Edat(source);e=AircraftEditor(a.get(MEMBER));r=recipe(e,c);packed,d=e.finish();a.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),{bytes.fromhex(r['name_token']):c['strike']['name'].encode('utf-16le')},{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    guid=lambda i:'{'+','.join(str(x) for x in bytes.fromhex(d.read(i)['DescriptorId']))+'}'
    h=['#pragma once','#include <array>','#include <cstdint>','namespace rd::fpv::variants {','using Guid=std::array<std::uint8_t,16>;','struct Operator {Guid guid,unit,company;unsigned stock;};',f'inline const std::array<Operator,{len(r["operators"])}> operators{{{{']
    h += [f'Operator{{{guid(o["unit"])},{guid(o["drone"])},{guid(o["company"])},{o["slot"]}}},' for o in r['operators']]+['}};','}']
    (STAGE/'fpv_variants_data.h').write_text('\n'.join(h)+'\n')
    for name in ('datalink_data.h','illumination_data.h','firefighter_data.h','air_ew_data.h','awacs_data.h','engineer_data.h'):shutil.copy2(LOWER/name,STAGE/name)
    r.update(source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),loc_sha256=digest(STAGE/'ZZ_Win.dat'),modified_original_objects=[i for i in range(len(e.db.o)) if d.o[i]!=e.db.o[i]],aliases=e.aliases)
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
