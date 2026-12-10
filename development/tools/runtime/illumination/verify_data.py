"""Verify isolated mortar ammo replacement and a non-obscuring red circle carrier."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from illumination.build_data import STAGE,CONFIG,AircraftEditor,Edat,MEMBER,body
def diff(a,b):return {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
def main():
    c=json.loads(CONFIG.read_text());r=json.loads((STAGE/'report.json').read_text())
    old=AircraftEditor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    d=AircraftEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    assert [i for i in range(len(old.o)) if old.o[i]!=d.o[i]]==[c['unit']]
    assert diff(old.read(c['unit']),d.read(c['unit']))=={'Modules'}
    om,nm=map(dict,(old.read(c['unit'])['Modules'],d.read(c['unit'])['Modules']))
    assert {k for k in om if om[k]!=nm[k]}=={'WeaponManager'}
    a,b=old.read(body(old,om['WeaponManager'])),d.read(body(d,nm['WeaponManager']))
    assert diff(a,b)=={'TurretDescriptorList'}
    changed=0
    for x,y in zip(a['TurretDescriptorList'],b['TurretDescriptorList']):
        x,y=old.read(x['ref']),d.read(y['ref']);assert diff(x,y)<={'MountedWeaponDescriptorList'}
        for m,n in zip(x['MountedWeaponDescriptorList'],y['MountedWeaponDescriptorList']):
            m,n=old.read(m['ref']),d.read(n['ref'])
            if m['Ammunition']['ref']==c['smoke_ammunition']:
                assert diff(m,n)=={'Ammunition'};assert n['Ammunition']['ref']==r['command_ammunition'];changed+=1
            else:assert m==n
    assert changed==1
    command=d.read(r['command_ammunition']);impact=d.read(r['impact_ammunition']);original=old.read(c['smoke_ammunition'])
    assert diff(original,command)=={'DescriptorId','Name','TypeName','Arme','PhysicalDamages','SuppressDamages','RadiusSplashPhysicalDamages','RadiusSplashSuppressDamages','RayonPinned','FireTriggeringProbability','IsSubAmmunition','InterfaceWeaponTexture'}
    assert command['PhysicalDamages']==impact['PhysicalDamages']==0 and command['SuppressDamages']==impact['SuppressDamages']==400
    assert command['IsSubAmmunition'] and command['Arme']==40
    assert diff(command,impact)=={'DescriptorId','SmokeDescriptor','FireDescriptor'}
    assert 'SmokeDescriptor' not in impact and 'FireDescriptor' not in impact
    marker=d.read(r['marker']);assert marker['WorldIndex']==0 and {k for k,v in marker['Modules']}=={'TypeUnit','Position','LinkTeam','Halo'}
    assert d.read(r['circle'])['Color']==c['fill_color_bgra']
    assert d.read(r['circle'])['MinWidth']==d.read(r['circle'])['MaxWidth']==r['radius_units']
    template=d.read(r['template']);assert 'Actions' not in template and template['Operators']==[{'ref':r['halo']}]
    assert d.read(r['halo'])['DefaultRadius']==750*52
    position=d.read(dict(marker['Modules'])['Position']['ref']);assert not position['InGeoDb'] and not position['AddToHexagonMap']
    for i in range(len(old.o)):
        if old.cls(i)=='TCosmeticHaloDesc':assert old.read(i).get('DefaultRadius')!=r['radius_units']
    print('PASS: only YW-381 weapon link changed; HE/gun/stocks intact; zero damage, 400 suppression, private no-smoke impact, 15s red-circle carrier')
if __name__=='__main__':main()
