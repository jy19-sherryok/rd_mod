"""Verify private datalink revision and all unchanged equipment identities."""
import json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datalink_revision.build_data import STAGE,CONFIG
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER
from awacs.build_data import body
from datalink.build_data import target_kind
def main():
    r=json.loads((STAGE/'report.json').read_text());c=json.loads(CONFIG.read_text())
    a=Edat(STAGE/'NDF_Win.dat');b=Edat(STAGE/'source-NDF_Win.dat');d=AircraftEditor(a.get(MEMBER)).db;old=AircraftEditor(b.get(MEMBER)).db
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    changed=[i for i in range(len(old.o)) if d.o[i]!=old.o[i]]
    assert changed==sorted([115032,r['unit'],r['ammunition'],r['projectile']]),changed
    assert all(a.get(n)==b.get(n) for n in b.entries if n!=MEMBER)
    for i in (r['unit'],r['ammunition'],r['projectile']):assert d.read(i)['DescriptorId']==old.read(i)['DescriptorId']
    mods=dict(d.read(r['unit'])['Modules']);prev=dict(old.read(r['unit'])['Modules'])
    assert all(mods[k]==prev[k] for k in prev if k not in ('MouvementHandler','Position','WeaponManager'))
    wm=d.read(body(d,mods['WeaponManager']));owm=old.read(body(old,prev['WeaponManager']))
    assert wm['TurretDescriptorList'][::2]==owm['TurretDescriptorList'][::2]
    turret=d.read(wm['TurretDescriptorList'][1]['ref']);ot=old.read(owm['TurretDescriptorList'][1]['ref'])
    assert turret['OwnerTurnHisChassisVerticallyToAttack'] is False
    assert math.isclose(turret['AngleRotationMinPitch'],-math.pi/2,abs_tol=1e-6) and math.isclose(turret['AngleRotationMaxPitch'],math.pi/2,abs_tol=1e-6)
    assert all(turret[k]==ot[k] for k in ot if k not in ('OwnerTurnHisChassisVerticallyToAttack','AngleRotationMinPitch','AngleRotationMaxPitch'))
    f14=dict(d.read(c['altitude_donor'])['Modules']);move=d.read(body(d,mods['MouvementHandler']));ref=d.read(body(d,f14['MouvementHandler']))
    assert move['FlyingAltitude']==ref['FlyingAltitude']==78000
    assert move['MinimalAltitude']==ref['MinimalAltitude']==15600
    assert d.read(body(d,mods['Position']))['LowAltitudeFlyingAltitude']==d.read(body(d,f14['Position']))['LowAltitudeFlyingAltitude']
    assert move['PhysicsConfiguration']==old.read(body(old,prev['MouvementHandler']))['PhysicsConfiguration']
    ammo=d.read(r['ammunition']);orig=old.read(r['ammunition'])
    assert ammo['PorteeMinimale']==ammo['PorteeMinimaleBateaux']==0
    assert math.isclose(ammo['PorteeMaximale']*7/520,4500,abs_tol=.001) and ammo['PorteeMaximaleBateaux']==ammo['PorteeMaximale']
    assert math.isclose(ammo['TempsEntreDeuxTirs'],.2,abs_tol=1e-6)
    assert all(ammo[k]==orig[k] for k in orig if k not in ('PorteeMinimale','PorteeMinimaleBateaux','PorteeMaximale','PorteeMaximaleBateaux','TempsEntreDeuxTirs','TempsEntreDeuxFx'))
    pm=dict(d.read(r['projectile'])['Modules']);op=dict(old.read(r['projectile'])['Modules'])
    assert all(pm[k]==op[k] for k in op if k not in ('ApparenceModel','Position'))
    position=d.read(body(d,pm['Position']));previous_position=old.read(body(old,op['Position']))
    assert position['InGeoDb'] is False and position['AddToHexagonMap'] is False
    assert all(position[k]==previous_position[k] for k in previous_position if k not in ('InGeoDb','AddToHexagonMap'))
    assert old.o[127439]==d.o[127439] and old.o[18632]==d.o[18632] and old.o[122358]==d.o[122358]
    header=(STAGE/'datalink_data.h').read_text();assert 'search_cosine=0.50000000f' in header and 'limits,true,search_cosine,true' in header
    assert target_kind(d,d.read(20484))==1 and target_kind(d,d.read(127439)) is None and target_kind(d,d.read(20678)) is None
    helicopter=','.join(str(x) for x in bytes.fromhex(d.read(20484)['DescriptorId']))
    assert 'TargetClass{{{'+helicopter+'}},1}' in header
    assert r['visuals']['scale']==5 and 'FPV_Link_Bomb_CHI' in r['mesh_resource']
    assert all(abs(x-5)<.005 for x in r['visuals']['scale_evidence']['compiled_dimension_ratios'])
    assert dict(d.read(115032)['PathDrawerBank'])['rd_datalink_drop']=={'ref':r['path']}
    print('PASS: carrier altitude, 4500m/zero minimum/0.2sec, private model, native trail, stable GUIDs and complete donor isolation')
if __name__=='__main__':main()
