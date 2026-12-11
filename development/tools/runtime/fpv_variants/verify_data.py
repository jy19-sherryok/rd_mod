"""Read back operator isolation and the private strike drone graph."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv_variants.build_data import STAGE,CONFIG
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER,dictionary
from awacs.build_data import body

def main():
    r=json.loads((STAGE/'report.json').read_text());c=json.loads(CONFIG.read_text())
    a=Edat(STAGE/'NDF_Win.dat');b=Edat(STAGE/'source-NDF_Win.dat');d=AircraftEditor(a.get(MEMBER)).db;old=AircraftEditor(b.get(MEMBER)).db
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256'] and digest(STAGE/'ZZ_Win.dat')==r['loc_sha256']
    changed=[i for i in range(len(old.o)) if d.o[i]!=old.o[i]]
    assert changed==sorted(o['unit'] for o in r['operators']),changed
    for op in r['operators']:
        u=d.read(op['unit']);previous=old.read(op['unit']);mods=dict(u['Modules']);om=dict(previous['Modules'])
        assert all(u[k]==previous[k] for k in previous if k!='Modules')
        assert all(mods[k]==om[k] for k in om if k!='WeaponManager')
        wm=d.read(body(d,mods['WeaponManager']));ow=old.read(body(old,om['WeaponManager']));stocks=wm['Salves']
        assert stocks[op['slot']]==5 and all(v==ow['Salves'][i] for i,v in enumerate(stocks) if i!=op['slot'])
        if op['unit']==c['strike']['operator']:
            assert wm['TurretDescriptorList'][:-1]==ow['TurretDescriptorList']
            mount=d.read(d.read(wm['TurretDescriptorList'][-1]['ref'])['MountedWeaponDescriptorList'][0]['ref'])
            assert mount['SalvoStockIndex']==op['slot']==3
        else:assert wm['TurretDescriptorList']==ow['TurretDescriptorList']
    u=d.read(r['unit']);mods=dict(u['Modules']);base=dict(old.read(r['source_drone'])['Modules'])
    assert u['MotherCountry']=='NK' and u['TextureMotherCountryForInterface']==old.read(19563)['TextureMotherCountryForInterface']
    assert all(mods[k]==base[k] for k in base if k not in ('TypeUnit','CompanyUnit','Damage','MouvementHandler','ScannerConfiguration'))
    damage=d.read(body(d,mods['Damage']));assert damage['MaxDamages']==5 and damage['MaxHPForHUD']==5
    armor=d.read(d.read(damage['CommonDamageDescriptor']['ref'])['BlindageProperties']['ref'])
    assert all(v=={'ref':81199} for k,v in armor.items() if k.startswith('ArmorDescriptor'))
    assert d.read(81199)['BaseBlindage']==5 # Native one-armor column, as on the Apache front/sides.
    move=d.read(body(d,mods['MouvementHandler']));previous=old.read(body(old,base['MouvementHandler']))
    assert move['Maxspeed']==200*52 and all(move[k]==previous[k] for k in previous if k!='Maxspeed')
    scanner=d.read(body(d,mods['ScannerConfiguration']));assert scanner['OpticalStrength']==scanner['OpticalStrengthAltitude']==170
    assert d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']=={'ref':r['company']}
    assert d.o[r['source_drone']]==old.o[r['source_drone']] and d.o[r['source_company']]==old.o[r['source_company']]
    loc=Edat(STAGE/'ZZ_Win.dat')
    for name in loc.entries:
        if name.endswith(r'\localisation\unites.dic'):assert dictionary(loc.get(name))[bytes.fromhex(r['name_token'])].decode('utf-16le')=='STRIKE DRONE'
    header=(STAGE/'fpv_variants_data.h').read_text();assert 'std::array<Operator,4>' in header
    print('PASS: four operator identities, five rounds, preserved sniper weapons, private 5 HP/one armor/200 kmh/170 optics drone; existing mechanics unchanged')
if __name__=='__main__':main()
