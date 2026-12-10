"""Audit every native attenuation tier and preserve all pre-existing objects."""
import json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import STAGE
from fpv.build_data import Editor,Edat,MEMBER
from awacs.build_data import body

def main():
    report=json.loads((STAGE/'report.json').read_text());d=Editor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    old=Editor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    assert [i for i in range(len(old.o)) if old.o[i]!=d.o[i]]==report['modified_original_objects']==[18632,122358]
    for unit in report['units']:
        u=d.read(unit['unit']);donor=old.read(unit['donor']);mods=dict(u['Modules'])
        assert u['Factory']==14 and u['MotherCountry']=='CHI' and u['MaxDeployableAmount'][1]>=4
        assert u['TextureMotherCountryForInterface']==d.read(20807)['TextureMotherCountryForInterface']
        assert all(u[k]==donor[k] for k in ('ProductionPrice','VitesseCombat','UnitMovingType','TextureForInterface','UnitTypeTokens'))
        assert {k for k,r in mods.items() if r!=dict(donor['Modules']).get(k)}=={'CompanyUnit','TypeUnit','ApparenceModel','WeaponManager'}
        children=d.read(unit['appearance_template'])['SubDepictions']
        assert not any(d.read(r['ref']).get('Anchor','').lower().startswith('pilot') for r in children)
        assert any(d.read(r['ref']).get('IdName')=='Landing Gear' for r in children)
        radar=d.read(unit['radar_ammo']);assert radar['SupplyCost']==1 and radar['PhysicalDamages']==radar['SuppressDamages']==0
        assert all(radar.get(k,0)==0 for k in ('PorteeMaximale','PorteeMaximaleHA','PorteeMaximaleTBA','PorteeMaximaleBateaux'))
        wm=d.read(body(d,mods['WeaponManager']));assert wm['Salves'][2]==1
        before=d.read(body(d,dict(donor['Modules'])['WeaponManager']))
        assert wm['Salves'][0]==before['Salves'][0] and wm['Salves'][3]==before['Salves'][3]
    awacs=json.loads((STAGE.parent/'awacs/data/report.json').read_text())
    for tier in report['tiers']:
        factor=1/(1+tier['coefficient'])
        for source,ammo_id in zip(awacs['ammo_pairs'],tier['ammunition'],strict=True):
            base=d.read(source['source']);full=d.read(source['enhanced']);actual=d.read(ammo_id)
            for key in ('PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux','PorteeMaximaleProjectile'):
                if key in full:assert math.isclose(actual[key],base.get(key,0)+(full[key]-base.get(key,0))*factor,rel_tol=2e-7,abs_tol=.01),(tier['coefficient'],key)
            b,f,a=(d.read(x['HitRollRule']['ref']) for x in (base,full,actual))
            for key in ('HitProbability','HitProbabilityWhileMoving'):
                if key in b:assert math.isclose(a[key],b[key]+(f[key]-b[key])*factor,abs_tol=1e-7)
    print('PASS: independent China SPECIAL aircraft/radars, removed pilots/native gear, original weapons/stats, all 23 native ammo tiers, unchanged older objects')
if __name__=='__main__':main()
