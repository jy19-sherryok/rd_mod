"""Build electronic warfare above the exact installed AWACS layer; no install."""
import hashlib,json,sys,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Editor,Edat,MEMBER,ROOT,extend_dictionary
from fpv.deploy import ACTIVE
from special_category.build import export_units
from awacs.build_data import body

STAGE=ROOT/'development/build/electronic-warfare'
SOURCE=ACTIVE/'131544/NDF_Win.dat'
DONOR,SEALS=19831,20111
TOKEN=(int.from_bytes(hashlib.sha256(b'rd_mod/electronic-warfare/name').digest()[:8],'little')&((1<<60)-1)).to_bytes(8,'little')


def recipe(e,awacs):
    d=e.db;ref=e.ref
    unit=e.clone(DONOR,'ew/sx250');row=d.read(DONOR);modules=dict(row['Modules'])
    company_source=d.read(body(d,modules['CompanyUnit']))['CompanyDescriptor']['ref']
    company=e.clone(company_source,'ew/sx250-company');cm=[]
    for key,r in d.read(company_source)['Modules']:
        inner=body(d,r);data=d.read(inner)
        if 'CompanyName' in data:
            inner=e.clone(inner,'ew/company-name');e.patch(inner,CompanyName=TOKEN.hex());r=ref(inner)
        cm.append([key,r])
    e.patch(company,Modules=cm,ClassNameForDebug='Company_RD_EW_SX250',_ShortDatabaseName='Descriptor_Company_RD_EW_SX250')
    modules['CompanyUnit']=ref(e.selector(modules['CompanyUnit']['ref'],'ew/company-link',CompanyDescriptor=ref(company))[0])
    # A Category=6 / TypeUnitValue=10 transport is hidden from standalone deck
    # selection even if Factory points to SPECIAL. Register the EW copy as a
    # tank while retaining the truck's physical/combat data and specialisms.
    tank=d.read(body(d,dict(d.read(20067)['Modules'])['TypeUnit']))
    outer,inner=e.selector(modules['TypeUnit']['ref'],'ew/type-name',NameInMenuToken=TOKEN.hex(),
        TypeUnitValue=tank['TypeUnitValue'],TypeUnitHintToken=tank['TypeUnitHintToken'],
        Filters=[[key,dict(tank['Filters'])[key] if key in (1,2) else value]
                 for key,value in d.read(body(d,modules['TypeUnit']))['Filters']])
    modules['TypeUnit']=ref(outer)
    modules.pop('Transporter')
    # Same positive-cost, non-firing one-round radar as KJ-2000.
    provider=d.read(awacs['unit']);radar_wm=dict(provider['Modules'])['WeaponManager']
    modules['WeaponManager']=radar_wm
    # Clone the retail supply halo's geometry/material, independently purple.
    drawer=e.clone(4,'ew/purple-supply-circle')
    e.patch(drawer,Color=[220,65,190,255],MinRadiusExpander=0.0,MaxRadiusExpander=0.0)
    halo=e.clone(81203,'ew/continuous-halo')
    e.patch(halo,CircleDrawer=ref(drawer),Property='haloElectronicSuppression',DefaultRadius=104000.0)
    template=e.clone(59025,'ew/halo-template')
    e.patch(template,Operators=d.read(59025)['Operators'][:2]+[ref(halo)])
    carrier=e.clone(47332,'ew/halo-carrier');e.patch(carrier,DepictionTemplate=ref(template))
    modules['Halo']=ref(e.selector(modules['Halo']['ref'],'ew/halo-module',Depiction=ref(carrier))[0])
    e.patch(unit,Factory=14,Category=3,Modules=list(modules.items()),NameInMenuToken=TOKEN.hex(),
        ClassNameForDebug='Unit_RD_EW_SX250',_ShortDatabaseName='Descriptor_Unit_RD_EW_SX250')
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=d.read(serializer)['PactUnitIds'];used=set(dict(ids));sid=next(i for i in range(1,2048) if i not in used)
    e.patch(serializer,PactUnitIds=ids+[[sid,ref(unit)]])
    allunits=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    e.patch(allunits,PlayableUnits=d.read(allunits)['PlayableUnits']+[ref(unit)])
    # Preserve all SEAL weapons. Append the FPV stock at a private fourth slot.
    hunter=dict(d.read(18889)['Modules']);hwm=d.read(body(d,hunter['WeaponManager']))
    inventory=None;donor_turret=None
    for tr in hwm['TurretDescriptorList']:
        for mount in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            m=d.read(mount['ref'])
            if m.get('SalvoStockIndex')==2:inventory=mount['ref'];donor_turret=tr['ref']
    assert inventory is not None
    sealmods=dict(d.read(SEALS)['Modules']);swm=d.read(body(d,sealmods['WeaponManager']))
    stocks=list(swm['Salves']);slot=next(i for i in range(3,len(stocks)) if stocks[i]<0);stocks[slot]=2
    mount=e.clone(inventory,'ew/seals-fpv-mount')
    e.patch(mount,SalvoStockIndex=slot,SalvoStockIndex_ForInterface=slot)
    turret=e.clone(donor_turret,'ew/seals-fpv-turret');e.patch(turret,MountedWeaponDescriptorList=[ref(mount)])
    swm_new,_=e.selector(sealmods['WeaponManager']['ref'],'ew/seals-weapon-manager',
        TurretDescriptorList=swm['TurretDescriptorList']+[ref(turret)],Salves=stocks)
    sealmods['WeaponManager']=ref(swm_new);e.patch(SEALS,Modules=list(sealmods.items()))
    return {'unit':unit,'company':company,'source':'EW_SX250','serializer_id':sid,'donor':DONOR,
        'seals':SEALS,'seals_inventory_slot':slot,'radar':awacs['radar'],'circle':drawer,'halo':halo,
        'operators':[{'unit':18889,'slot':2},{'unit':127509,'slot':2},{'unit':SEALS,'slot':slot}]}


def main():
    STAGE.mkdir(parents=True,exist_ok=True)
    state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore EW before build'
    lower=ROOT/'development/build/awacs/deployment.json';ledger=json.loads(lower.read_text())
    assert ledger['status']=='installed','Expected installed AWACS layer'
    for name,r in ledger['files'].items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==r['installed'],f'Stale AWACS: {name}'
    shutil.copy2(SOURCE,STAGE/'source-NDF_Win.dat')
    archive=Edat(SOURCE);raw=archive.get(MEMBER);e=Editor(raw)
    awacs=json.loads((ROOT/'development/build/awacs/data/report.json').read_text())
    report=recipe(e,awacs);packed,after=e.finish();packed=export_units(packed,[report])
    archive.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    report.update(source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        ndf_sha256=hashlib.sha256((STAGE/'NDF_Win.dat').read_bytes()).hexdigest(),
        original_objects=len(e.db.o),modified_original_objects=[i for i in range(len(e.db.o)) if after.o[i]!=e.db.o[i]])
    assert set(report['modified_original_objects'])=={SEALS,18632,122358}
    (STAGE/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');changes={}
    for n in loc.entries:
        if n.endswith(r'\localisation\unites.dic'):
            changes[n]=extend_dictionary(loc.get(n),{TOKEN:'SX250 EW'.encode('utf-16le')},{})
    loc.write(STAGE/'ZZ_Win.dat',changes)
    guid=lambda i:'{'+','.join(str(x) for x in bytes.fromhex(after.read(i)['DescriptorId']))+'}'
    header=['#pragma once','#include <array>','#include <cstdint>','namespace rd::ew::data {',
        f'inline const std::array<std::uint8_t,16> jammer_guid{guid(report["unit"])};',
        'struct Operator {std::array<std::uint8_t,16> guid;unsigned stock;};',
        'inline const std::array<Operator,3> operators{{']
    header += [f'Operator{{{guid(r["unit"])},{r["slot"]}}},' for r in report['operators']]
    header += ['}};','inline constexpr float radius_units=104000.0f;','}']
    (STAGE/'ew_data.h').write_text('\n'.join(header),encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
