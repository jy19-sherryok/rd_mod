"""Read back private bomb, smoke, appearance and donor isolation invariants."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from firefighter.build_data import STAGE,CONFIG,AircraftEditor,Edat,MEMBER,body

def differences(a,b):return {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
def main():
    c=json.loads(CONFIG.read_text());r=json.loads((STAGE/'report.json').read_text());u=r['unit']
    before=AircraftEditor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    d=AircraftEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    changed=[i for i in range(len(before.o)) if before.o[i]!=d.o[i]]
    assert changed==[18632,122358],changed
    donor=d.read(u['donor']);clone=d.read(u['unit'])
    expected={'DescriptorId','Factory','MotherCountry','Nationalite','NameInMenuToken','TextureMotherCountryForInterface','Modules','ClassNameForDebug','_ShortDatabaseName'}
    assert differences(donor,clone)<=expected,differences(donor,clone)
    dm,cm=dict(donor['Modules']),dict(clone['Modules'])
    assert {k for k in dm if dm[k]!=cm[k]}=={'TypeUnit','CompanyUnit','WeaponManager','ApparenceModel'}
    assert clone['Factory']==14 and clone['MotherCountry']=='CHI' and clone['Nationalite']==1
    assert clone['TextureMotherCountryForInterface']==d.read(20807)['TextureMotherCountryForInterface']
    for b in u['bombs']:
        old,new=d.read(b['source']),d.read(b['ammunition'])
        assert differences(old,new)=={'DescriptorId','PhysicalDamages','SuppressDamages'}
        assert new['PhysicalDamages']==c['bomb_damage']==1 and new['SuppressDamages']==c['bomb_suppression']==1
        assert b['radius']==new['RadiusSplashPhysicalDamages']
    wm0=d.read(body(d,dm['WeaponManager']));wm1=d.read(body(d,cm['WeaponManager']))
    assert differences(wm0,wm1)=={'TurretDescriptorList'}
    for a,b in zip(wm0['TurretDescriptorList'],wm1['TurretDescriptorList']):
        old,new=d.read(a['ref']),d.read(b['ref'])
        assert differences(old,new)<={'MountedWeaponDescriptorList'}
        for x,y in zip(old['MountedWeaponDescriptorList'],new['MountedWeaponDescriptorList']):
            p,q=d.read(x['ref']),d.read(y['ref'])
            if d.read(p['Ammunition']['ref']).get('ProjectileType')!=4:assert x==y
            else:assert differences(p,q)=={'Ammunition'}
    old,new=d.read(c['smoke_donor']),d.read(u['smoke'])
    assert differences(old,new)=={'DescriptorId','Modules','ClassNameForDebug','_ShortDatabaseName'}
    om,nm=dict(old['Modules']),dict(new['Modules']);assert {k for k in om if om[k]!=nm[k]}=={'SmokeModule'}
    assert differences(d.read(body(d,om['SmokeModule'])),d.read(u['smoke_module']))=={'TimeToLive'}
    assert d.read(u['smoke_module'])['TimeToLive']==10
    children=[d.read(x['ref']) for x in d.read(u['appearance_template'])['SubDepictions']]
    assert not any(x.get('Anchor','').casefold().startswith(('pilot','pilote')) for x in children)
    assert any(x.get('IdName')=='Landing Gear' for x in children)
    print('PASS: donor isolation, China SPECIAL, bomb-only 1/1 changes, native smoke TTL10, no pilots and retained landing gear')
if __name__=='__main__':main()
