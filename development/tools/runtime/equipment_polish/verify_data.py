"""Verify the candidate, donor isolation, stable deck identities and artwork."""
import json,sys,math,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from equipment_polish.build_data import STAGE,CONFIG,ART,ART_REL,texture_entry
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER,dictionary
from awacs.build_data import body

def main():
    r=json.loads((STAGE/'report.json').read_text());c=json.loads(CONFIG.read_text());a=Edat(STAGE/'NDF_Win.dat');b=Edat(STAGE/'source-NDF_Win.dat')
    d=AircraftEditor(a.get(MEMBER)).db;old=AircraftEditor(b.get(MEMBER)).db
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    assert all(a.get(n)==b.get(n) for n in b.entries if n!=MEMBER)
    loc=Edat(STAGE/'ZZ_Win.dat');names=dictionary(loc.get(next(n for n in loc.entries if n.endswith(r'\localisation\unites.dic'))))
    expected=set(r['price_only'])|set(r['missile_edits']);portraits=set();report={u['unit']:u for u in r['units']}
    for spec in c['units']:
        uid=spec['id'];u=d.read(uid);prev=old.read(uid);mods=dict(u['Modules']);pm=dict(prev['Modules'])
        cid=old.read(body(old,pm['CompanyUnit']))['CompanyDescriptor']['ref'];expected.update((uid,cid))
        assert u['DescriptorId']==prev['DescriptorId'] and mods['CompanyUnit']==pm['CompanyUnit']
        assert d.read(cid)['DescriptorId']==old.read(cid)['DescriptorId']
        assert all(u[k]==prev[k] for k in ('Factory','MaxPacks','MaxDeployableAmount','UnitMovingType'))
        assert u['ProductionPrice']==[spec['price']]*5
        assert names[bytes.fromhex(u['NameInMenuToken'])].decode('utf-16le')==spec['name']
        typ=d.read(mods['TypeUnit']['ref'])
        for tid in [typ['Default']['ref']]+[d.read(x['ref'])['Descriptor']['ref'] for x in typ.get('Selection',[]) if 'Descriptor' in d.read(x['ref'])]:
            assert d.read(tid)['NameInMenuToken']==u['NameInMenuToken']
        # Mechanics and visuals stay byte-for-byte linked to the engineer layer.
        for key in pm:
            if key not in ('TypeUnit','MouvementHandler','Fuel','Visibility','WeaponManager','Damage','ScannerConfiguration'):assert mods[key]==pm[key],(uid,key)
        if 'gun' not in spec and 'stocks' not in spec:assert mods['WeaponManager']==pm['WeaponManager']
        allowed={'TypeUnit'}|({'WeaponManager'} if 'gun' in spec or 'stocks' in spec else set())|({'MouvementHandler'} if 'speed' in spec else set())|({'Fuel'} if 'endurance_seconds' in spec else set())|({'Damage'} if 'armor' in spec else set())|({'Visibility'} if 'stealth' in spec else set())|({'ScannerConfiguration'} if 'air_optics' in spec else set())
        assert {k for k in pm if mods[k]!=pm[k]}==allowed
        if spec.get('independent'):assert 'UpgradeRequire' not in u
        if spec.get('operational'):assert u['IsPrototype'] is False and '23b8605ed9380000' not in u['UnitTypeTokens']
        if 'air_optics' in spec:
            scan=d.read(body(d,mods['ScannerConfiguration']));assert scan['OpticalStrengthAltitude']==spec['air_optics'] and dict(scan['SpecializedOpticalStrengths'])[6]==spec['sea_optics']
        if 'speed' in spec:
            move=d.read(body(d,mods['MouvementHandler']));assert math.isclose(move['Maxspeed']/52,spec['speed'])
            if 'road_speed' in spec:assert math.isclose(move['Maxspeed']/52*(1+move['SpeedBonusOnRoad']),spec['road_speed'],abs_tol=1e-4)
        if 'ecm' in spec:assert math.isclose(u['HitRollECMModifier'],-spec['ecm']/100,abs_tol=1e-6)
        if 'year' in spec:assert u['ProductionYear']==spec['year']
        if 'endurance_seconds' in spec:assert d.read(body(d,mods['Fuel']))['FuelMoveDuration']==spec['endurance_seconds']
        if 'fuel_litres' in spec:assert d.read(body(d,mods['Fuel']))['FuelCapacity']==spec['fuel_litres']
        if 'stealth' in spec:assert d.read(body(d,mods['Visibility']))['UnitStealthBonus']==spec['stealth']
        if 'armor' in spec:
            arm=d.read(d.read(d.read(body(d,mods['Damage']))['CommonDamageDescriptor']['ref'])['BlindageProperties']['ref'])
            assert [d.read(arm['ArmorDescriptor'+side]['ref'])['BaseBlindage']-4 for side in ('Front','Sides','Rear','Top')]==spec['armor']
        if 'gun' in spec:
            wm=d.read(body(d,mods['WeaponManager']));shots=[]
            for tr in wm['TurretDescriptorList']:
                for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
                    ammo=d.read(d.read(mr['ref'])['Ammunition']['ref'])
                    if ammo.get('PorteeMaximale',0)>150000:shots.append(ammo)
            assert len(shots)==2 and {x['Arme'] for x in shots}=={3,spec['gun']['ap']+4}
            for x in shots:
                assert math.isclose(x['PorteeMaximale']*7/520,spec['gun']['range'],abs_tol=.001)
                assert x['NbTirParSalves']==spec['gun']['rounds'] and x['TempsEntreDeuxSalves']==spec['gun']['reload']
                assert math.isclose(d.read(x['HitRollRule']['ref'])['HitProbability'],spec['gun']['accuracy'],abs_tol=1e-6)
        if 'stocks' in spec:
            wm=d.read(body(d,mods['WeaponManager']));assert {str(i):v for i,v in enumerate(wm['Salves']) if v>0}==spec['stocks']
            assert wm['SalvoIsMainSalvo']==[False,False,True,True]
            mounted=[d.read(m['ref']) for t in wm['TurretDescriptorList'] for m in d.read(t['ref'])['MountedWeaponDescriptorList']]
            assert {m['SalvoStockIndex'] for m in mounted}=={2,3} and all(m['Ammunition']['ref'] in [x['ammo'] for x in spec['missiles']] for m in mounted)
        for missile in spec.get('missiles',[]):
            aid=missile['ammo'];ammo=d.read(aid);assert ammo['DescriptorId']==old.read(aid)['DescriptorId']
            assert names[bytes.fromhex(ammo['Name'])].decode('utf-16le')==missile['name']
            assert math.isclose(ammo['PorteeMaximaleHA']*7/520,missile['range_air'],abs_tol=.001)
            assert ammo['HitRollRule']['ref']>=len(old.o) and math.isclose(d.read(ammo['HitRollRule']['ref'])['HitProbability'],missile['accuracy'],abs_tol=1e-6)
            assert ammo.get('Guidance')==old.read(aid).get('Guidance') and ammo['MissileDescriptor']==old.read(aid)['MissileDescriptor']
        icon=u['TextureForInterface']['ref'];assert icon>=len(old.o)
        entry=texture_entry(d.read(icon)['FileName']);assert entry==report[uid]['portrait'] and entry not in portraits;portraits.add(entry)
    changed={i for i in range(len(old.o)) if d.o[i]!=old.o[i]};assert changed<=expected,(changed-expected)
    for uid in r['price_only']:
        before=old.read(uid);after=d.read(uid);assert after['ProductionPrice']==[before['ProductionPrice'][0]]*5
        assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}<={'ProductionPrice'}
    # Every previously registered unit/company GUID remains identical. PL-15
    # keeps its identity in every tier; the other mechanism graphs are intact.
    assert d.o[122358]==old.o[122358] and d.o[18632]==old.o[18632]
    awacs=json.loads((STAGE.parent/'awacs/data/report.json').read_text());ew=json.loads((STAGE.parent/'airborne-ew/report.json').read_text())
    for pair in awacs['ammo_pairs']:
        base=d.read(pair['source']);full=d.read(pair['enhanced'])
        for tier in ew['tiers']:
            index=awacs['ammo_pairs'].index(pair);actual=d.read(tier['ammunition'][index]);scale=1/(1+tier['coefficient'])
            for key in ('PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux','PorteeMaximaleProjectile'):
                if key in full:assert math.isclose(actual[key],base.get(key,0)+(full[key]-base.get(key,0))*scale,rel_tol=2e-7,abs_tol=.05)
            bh,fh,ah=(d.read(x['HitRollRule']['ref']) for x in (base,full,actual))
            for key in ('HitProbability','HitProbabilityWhileMoving'):
                if key in bh:assert math.isclose(ah[key],bh[key]+(fh[key]-bh[key])*scale,abs_tol=2e-7)
        if pair['source']==127438:
            assert math.isclose(full['PorteeMaximaleHA']*7/520,10500,abs_tol=.001)
            assert math.isclose(d.read(full['HitRollRule']['ref'])['HitProbability'],.9,abs_tol=1e-6)
    outer=Edat(STAGE/'ZZ_4.dat');path=STAGE/'verify.ppk';path.write_bytes(outer.get(ART));art=Edat(path)
    original=Edat(STAGE/'original.ppk');source=Edat(STAGE/'source-art.ppk')
    for uid,row in report.items():assert hashlib.sha256(art.get(row['portrait'])).hexdigest()==row['portrait_sha256']
    assert art.get(r['restored_donor_texture'])==original.get(r['restored_donor_texture'])
    assert set(art.entries)-set(source.entries)==portraits
    assert all(art.get(n)==source.get(n) for n in source.entries if n!=r['restored_donor_texture'])
    result={'result':'PASS','equipment_audited':len(c['units'])+len(r['price_only']),'private_cards':len(portraits),'changed_existing_objects':sorted(changed),'new_objects':len(d.o)-len(old.o),'stable_deck_ids':True,'aura_tiers_verified':len(ew['tiers']),'unrelated_mechanism_objects_unchanged':True}
    (STAGE/'verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
