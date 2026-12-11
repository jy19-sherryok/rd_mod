"""Read back isolation, native sensors, registration, warhead and donor physics."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datalink.build_data import STAGE,CONFIG,target_kind
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER
from awacs.build_data import body
def main():
    r=json.loads((STAGE/'report.json').read_text());c=json.loads(CONFIG.read_text())
    d=AircraftEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db;b=AircraftEditor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    changed=[i for i in range(len(b.o)) if d.o[i]!=b.o[i]];assert changed==[18632,115032,122358],changed
    u=d.read(r['unit']);assert u['Factory']==14 and u['MotherCountry']=='CHI' and u['Nationalite']==1
    assert u['ProductionPrice']==b.read(c['donor'])['ProductionPrice']
    assert u['TextureMotherCountryForInterface']==d.read(20807)['TextureMotherCountryForInterface']
    mods=dict(u['Modules']);wm=d.read(body(d,mods['WeaponManager']));old=d.read(body(b,dict(b.read(c['donor'])['Modules'])['WeaponManager']))
    assert wm['Salves']==old['Salves'] and wm['TurretDescriptorList'][0]==old['TurretDescriptorList'][0]
    ammo=d.read(r['ammunition']);assert ammo['PhysicalDamages']==10 and ammo['Arme']==3 and ammo['ProjectileType']==5
    assert ammo['IsFireAndForget'] and ammo['MissileDescriptor']=={'ref':r['projectile']} and ammo['MissileTimeBetweenCorrections']>.19
    for field in ('NbTirParSalves','AffichageMunitionParSalve'):
        assert ammo[field]==b.read(92584)[field],field
    assert ammo['NbrProjectilesSimultanes']==1 and abs(ammo['TempsEntreDeuxTirs']-c['release_interval_seconds'])<1e-6
    assert ammo['PorteeMinimale']==0 and abs(ammo['PorteeMaximale']-c['release_range_metres']*520/7)<.1
    assert ammo['PorteeMaximaleBateaux']==ammo['PorteeMaximale'] and ammo['PorteeMinimaleBateaux']==0
    assert d.cls(wm['TurretDescriptorList'][1]['ref'])=='TTurretUnitDescriptor'
    turret=d.read(wm['TurretDescriptorList'][1]['ref'])
    assert turret['AngleRotationMinPitch']<-1.57 and turret['AngleRotationMaxPitch']>1.57
    assert turret['OwnerTurnHisChassisVerticallyToAttack'] is False
    pm=dict(d.read(r['projectile'])['Modules']);assert all(k not in pm for k in ('CompanyUnit','Selection','StateEngine','WeaponManager','Damage'))
    assert all(k in pm for k in ('GuidedMissile','Scanner','ScannerConfiguration','Visibility'))
    position=d.read(body(d,pm['Position']))
    assert position['InGeoDb'] is False and position['AddToHexagonMap'] is False
    assert d.read(r['scanner'])['OpticalStrength']==c['optical_strength']
    app=d.read(body(d,pm['ApparenceModel']));tp=d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
    assert all(d.read(d.read(x['ref'])['MeshDescriptor']['ref'])['FileName']==c['model_resource'] for x in tp['DepictionAlternatives'])
    assert not d.read(body(d,pm['ApparenceModel']))['PickableObject']
    base=b.read(106862);new=d.read(r['movement'])
    for field in ('Maxspeed','MaxAcceleration','AutoGyr'):assert abs(new[field]-base[field]*3)<1e-4,field
    assert r['initial_speed']==39000
    for unit,kind in ((20028,0),(20034,0),(18891,2),(18889,2),(18898,1),(19831,1),(20484,1),(127439,None),(20678,None)):
        assert target_kind(d,d.read(unit))==kind,unit
    if r.get('isolated_carrier_vision'):
        sensor=d.read(body(d,mods['ScannerConfiguration']))
        assert all(v==0 for k,v in sensor.items() if k.startswith(('PorteeVision','Detection','OpticalStrength')))
    else:
        donor_mods=dict(b.read(c['donor'])['Modules'])
        assert d.read(body(d,mods['ScannerConfiguration']))==b.read(body(b,donor_mods['ScannerConfiguration']))
    children=d.read(r['appearance_template'])['SubDepictions']
    assert not any(d.read(x['ref']).get('Anchor','').casefold().startswith(('pilot','pilote')) for x in children)
    assert any(d.read(x['ref']).get('IdName')=='Landing Gear' for x in children)
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    assert d.read(serializer)['PactUnitIds'][-1]==[r['serializer_id'],{'ref':r['unit']}]
    assert d.read(body(d,mods['MouvementHandler']))['FlyingAltitude']==78000
    assert d.read(body(d,mods['MouvementHandler']))['MinimalAltitude']==15600
    print('PASS: private Chinese SPECIAL aircraft, native guided munition, private FPV mesh, 10 HE, carrier velocity profile, triple agility, stock/pilot/gear/isolation checks')
if __name__=='__main__':main()
