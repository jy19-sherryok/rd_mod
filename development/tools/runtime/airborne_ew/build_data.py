"""Private retail aircraft copies and native AWACS attenuation ammunition tiers."""
import hashlib,json,shutil,sys,struct
from fractions import Fraction
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import ROOT,Editor,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from special_category.build import export_units

STAGE=ROOT/'development/build/airborne-ew'
CONFIG=ROOT/'development/mod/airborne_ew.json'

class AircraftEditor(Editor):
    def encode(self,template,value):
        if struct.unpack_from('<I',template)[0]==9 and isinstance(value,dict) and 'import' in value:
            return struct.pack('<III',9,0xaaaaaaaa,value['import'])
        return super().encode(template,value)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def token(name):return (int.from_bytes(hashlib.sha256(('rd_mod/air_ew/'+name).encode()).digest()[:8],'little')&((1<<60)-1)).to_bytes(8,'little')

def recipe(e,config,awacs):
    d=e.db;ref=e.ref;units=[];labels={}
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=list(d.read(serializer)['PactUnitIds']);unused=iter(i for i in range(1,2048) if i not in dict(ids))
    radar_name=token('radar');labels[radar_name]='radar'.encode('utf-16le')
    for spec in config['aircraft']:
        key='air-ew/'+spec['model'];donor=spec['donor'];u=d.read(donor);modules=dict(u['Modules'])
        unit=e.clone(donor,key+'/unit');name=token(spec['name']);labels[name]=spec['name'].encode('utf-16le')
        cid=d.read(body(d,modules['CompanyUnit']))['CompanyDescriptor']['ref'];company=e.clone(cid,key+'/company');cm=[]
        for k,r in d.read(cid)['Modules']:
            inner=body(d,r);row=d.read(inner);fields={}
            if 'CompanyName' in row:fields['CompanyName']=name.hex()
            if 'NbUniteInCompagnieMax' in row:fields.update(NbUniteInCompagnieMax=1,NbUniteInCompagnieToSpawn=1)
            if fields:
                if d.cls(r['ref'])=='TModuleSelector':outer,_=e.selector(r['ref'],key+'/company-'+k,**fields);r=ref(outer)
                else:inner=e.clone(inner,key+'/company-'+k);e.patch(inner,**fields);r=ref(inner)
            cm.append([k,r])
        e.patch(company,Modules=cm,ClassNameForDebug='Company_RD_'+spec['model'],_ShortDatabaseName='Descriptor_Company_RD_'+spec['model'])
        modules['CompanyUnit']=ref(e.selector(modules['CompanyUnit']['ref'],key+'/company-link',CompanyDescriptor=ref(company))[0])
        modules['TypeUnit']=ref(e.selector(modules['TypeUnit']['ref'],key+'/type',NameInMenuToken=name.hex(),MotherCountry='CHI')[0])
        # Independent ammo identity and per-unit config; never a real projectile.
        radar=e.clone(awacs['radar'],key+'/radar');e.patch(radar,Name=radar_name.hex(),TypeArme=radar_name.hex(),TypeName=radar_name.hex())
        wm=d.read(body(d,modules['WeaponManager']));turrets=[];replaced=0;stocks=list(wm['Salves'])
        for tr in wm['TurretDescriptorList']:
            mounts=[];changed=False
            for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
                mount=d.read(mr['ref']);ammo=d.read(mount['Ammunition']['ref'])
                if ammo.get('IsFireAndForget') and ammo.get('Guidance',0)!=1 and 0<ammo.get('PorteeMaximaleHA',0)<=400000:
                    copy=e.clone(mr['ref'],key+'/radar-mount');e.patch(copy,Ammunition=ref(radar));mounts.append(ref(copy))
                    stocks[mount['SalvoStockIndex']]=1;changed=True;replaced+=1
                else:mounts.append(mr)
            if changed:
                copy=e.clone(tr['ref'],key+'/radar-turret');e.patch(copy,MountedWeaponDescriptorList=mounts);turrets.append(ref(copy))
            else:turrets.append(tr)
        assert replaced==1
        modules['WeaponManager']=ref(e.selector(modules['WeaponManager']['ref'],key+'/weapons',TurretDescriptorList=turrets,Salves=stocks)[0])
        app=d.read(body(d,modules['ApparenceModel']));carrier=d.read(app['Depiction']['ref']);template=carrier['DepictionTemplate']['ref']
        children=d.read(template)['SubDepictions'];retained=[r for r in children if not d.read(r['ref']).get('Anchor','').casefold().startswith(('pilot','pilote'))]
        assert any(d.read(r['ref']).get('IdName')=='Landing Gear' for r in retained)
        template_copy=e.clone(template,key+'/appearance-template');e.patch(template_copy,SubDepictions=retained)
        depiction=e.clone(app['Depiction']['ref'],key+'/appearance-carrier');e.patch(depiction,DepictionTemplate=ref(template_copy))
        original=modules['ApparenceModel']['ref']
        if d.cls(original)=='TModuleSelector':private=e.selector(original,key+'/appearance',Depiction=ref(depiction))[0]
        else:private=e.clone(original,key+'/appearance');e.patch(private,Depiction=ref(depiction))
        modules['ApparenceModel']=ref(private)
        # Four aircraft of a model can be tested in a single offline deck.
        e.patch(unit,Factory=14,MotherCountry='CHI',Nationalite=1,
            TextureMotherCountryForInterface=d.read(20807)['TextureMotherCountryForInterface'],
            NameInMenuToken=name.hex(),Modules=list(modules.items()),
            MaxPacks=2,MaxDeployableAmount=[0,4,0,2,0],ClassNameForDebug='Unit_RD_'+spec['model'],_ShortDatabaseName='Descriptor_Unit_RD_'+spec['model'])
        sid=next(unused);ids.append([sid,ref(unit)])
        units.append(dict(spec,unit=unit,company=company,radar_ammo=radar,serializer_id=sid,source=spec['model'],appearance_template=template_copy,removed_pilots=len(children)-len(retained)))
    e.patch(serializer,PactUnitIds=ids)
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(u['unit']) for u in units])
    # Exact finite reachable strengths from configured model maxima and their
    # bilateral differences. Each tier is NDF-owned, avoiding fake ammo objects.
    strengths={Fraction(0)}
    for spec in config['aircraft']:
        x=Fraction(str(spec['radar']['X']));assert x>0
        strengths.update(x*(Fraction(1)+Fraction(n-1,3)) for n in range(1,5))
    coefficients=sorted({a-b for a in strengths for b in strengths if a>=b});tiers=[]
    for coefficient in coefficients:
        pairs=[];scale=float(1/(1+coefficient))
        for pair in awacs['ammo_pairs']:
            if coefficient==0:ammo=pair['enhanced']
            else:
                base=d.read(pair['source']);boost=d.read(pair['enhanced']);ammo=e.clone(pair['enhanced'],f'air-ew/ammo/{coefficient}/{pair["source"]}')
                old_rule=d.read(base['HitRollRule']['ref']);full_rule=d.read(boost['HitRollRule']['ref'])
                rule=e.clone(boost['HitRollRule']['ref'],f'air-ew/hit/{coefficient}/{pair["source"]}')
                e.patch(rule,**{k:old_rule[k]+(full_rule[k]-old_rule[k])*scale for k in ('HitProbability','HitProbabilityWhileMoving') if k in old_rule})
                fields={k:base[k]+(boost[k]-base[k])*scale for k in ('PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux','PorteeMaximaleProjectile') if k in boost and boost[k]!=base.get(k)}
                e.patch(ammo,HitRollRule=ref(rule),**fields)
            pairs.append(ammo)
        tiers.append({'coefficient':float(coefficient),'fraction':str(coefficient),'ammunition':pairs})
    return units,labels,tiers

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore air EW before build'
    lower=json.loads((ROOT/'development/build/electronic-warfare/deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat')
    archive=Edat(source);e=AircraftEditor(archive.get(MEMBER));config=json.loads(CONFIG.read_text());awacs=json.loads((ROOT/'development/build/awacs/data/report.json').read_text())
    units,labels,tiers=recipe(e,config,awacs);packed,after=e.finish();packed=export_units(packed,units)
    archive.write(STAGE/'NDF_Win.dat',{MEMBER:packed});final=Editor(packed).db
    changes=[i for i in range(len(e.db.o)) if after.o[i]!=e.db.o[i]];assert set(changes)=={18632,122358}
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat')
    loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),labels,{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    guid=lambda i:'{{'+','.join(str(x) for x in bytes.fromhex(final.read(i)['DescriptorId']))+'}}'
    lines=['#pragma once','#include <array>','#include <cstdint>','namespace rd::air_ew::data {','using Guid=std::array<std::uint8_t,16>;','struct Aircraft {Guid guid,radar;unsigned model;float x;};',f'inline const std::array<Aircraft,{len(units)}> aircraft{{{{']
    lines += [f'Aircraft{{{guid(u["unit"])},{guid(u["radar_ammo"])},{i},{u["radar"]["X"]:.9f}f}},' for i,u in enumerate(units)]
    lines += ['}};',f'inline constexpr unsigned ammo_count={len(awacs["ammo_pairs"])};','struct Tier {float coefficient;std::array<Guid,ammo_count> ammunition;};',f'inline const std::array<Tier,{len(tiers)}> tiers{{{{']
    for tier in tiers:lines.append(f'Tier{{{tier["coefficient"]:.9f}f,{{{{'+','.join(guid(i) for i in tier['ammunition'])+'}}},')
    lines+=['}};','}'];(STAGE/'air_ew_data.h').write_text('\n'.join(lines)+'\n')
    # Rebuild AWACS's platform catalog to include both new fixed wings.
    import awacs.build_data as awacs_builder
    old=awacs_builder.STAGE;awacs_builder.STAGE=STAGE
    try:awacs_builder.header(final,awacs)
    finally:awacs_builder.STAGE=old
    report={'source_sha256':digest(source),'ndf_sha256':digest(STAGE/'NDF_Win.dat'),'units':units,'tiers':tiers,'modified_original_objects':changes,'original_objects':len(e.db.o),'config_sha256':digest(CONFIG)}
    (STAGE/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps({'units':[{k:u[k] for k in ('name','unit','serializer_id','radar_ammo','removed_pilots')} for u in units],'tiers':len(tiers),'ndf_sha256':report['ndf_sha256']},indent=2))
if __name__=='__main__':main()
