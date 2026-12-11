"""Read back the mortar, sensor, owned entity and unchanged LINK visual."""
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER
from awacs.build_data import body
from loitering.build_data import FX_MEMBER


def verify(source,candidate,r):
    assert digest(source)==r['source_sha256'] and digest(candidate)==r['ndf_sha256']
    a,b=Edat(source),Edat(candidate);old=AircraftEditor(a.get(MEMBER)).db;d=AircraftEditor(b.get(MEMBER)).db
    assert all(a.get(n)==b.get(n) for n in a.entries if n!=MEMBER)
    assert [i for i in range(len(old.o)) if old.o[i]!=d.o[i]]==r['modified_original_objects']==[r['unit']]
    ammo=d.read(r['ammo']);base=old.read(r['original_ammo'])
    ignore={'DescriptorId','Name','TypeName'}
    assert {k:v for k,v in ammo.items() if k not in ignore}=={k:v for k,v in base.items() if k not in ignore}
    assert ammo['ProjectileType']==1 and ammo['TirIndirect'] and ammo['NbTirParSalves']==4 and 'MissileDescriptor' not in ammo
    u=d.read(r['unit']);ou=old.read(r['unit']);mods=dict(u['Modules']);om=dict(ou['Modules'])
    assert {k:v for k,v in u.items() if k!='Modules'}=={k:v for k,v in ou.items() if k!='Modules'}
    assert {k:v for k,v in mods.items() if k not in ('WeaponManager','ApparenceModel')}=={k:v for k,v in om.items() if k not in ('WeaponManager','ApparenceModel')}
    wm=d.read(body(d,mods['WeaponManager']));ow=old.read(body(old,om['WeaponManager']))
    assert wm['Salves']==ow['Salves']
    mounted=lambda db,row:[db.read(m['ref']) for tr in row['TurretDescriptorList'] for m in db.read(tr['ref'])['MountedWeaponDescriptorList']]
    mounts,previous=mounted(d,wm),mounted(old,ow)
    assert len(mounts)==len(previous)
    for m,p in zip(mounts,previous):
        if p['Ammunition']['ref']==r['original_ammo']:
            assert m['Ammunition']=={'ref':r['ammo']} and m['EffectTag']=='weapon_effet_tag4'
            assert {k:v for k,v in m.items() if k not in ('Ammunition','EffectTag')}=={k:v for k,v in p.items() if k not in ('Ammunition','EffectTag')}
        else:assert m==p
    entity=d.read(r['entity']);mm=dict(entity['Modules'])
    assert entity['WorldIndex']==0 and not any(k in mm for k in ('CompanyUnit','Selection','GuidedMissile','MouvementHandler'))
    assert all(k in mm for k in ('Damage','Position','Scanner','ScannerConfiguration','Visibility','ApparenceModel','TypeUnit'))
    health=d.read(body(d,mm['Damage']))
    assert health['MaxDamages']==health['MaxHPForHUD']==r['config']['health']==3
    scanner=d.read(r['scanner']);assert scanner['OpticalStrength']==scanner['OpticalStrengthAltitude']==120
    assert scanner['SpecializedOpticalStrengths']==[[6,120]]
    assert d.read(body(d,mm['Position']))['InGeoDb']
    assert {10,57,109}.issubset(d.read(body(d,mm['Flags']))['InitialFlagSet'])
    template=d.read(r['appearance_template']);assert template['SubDepictions']==[]
    visual=dict(old.read(r['config']['visual_donor'])['Modules'])
    original_app=old.read(body(old,visual['ApparenceModel']))
    carrier=old.read(original_app['Depiction']['ref'])
    original_template=old.read(carrier['DepictionTemplate']['ref'])
    assert template==dict(original_template,SubDepictions=[])
    assert r['exhaust']['enabled'] is False
    before=AircraftEditor(a.get(FX_MEMBER)).db
    assert before.read(7083)['Gravity']=={'ref':4198} and before.read(4198)['Value']==r['native_launch']['gravity']==-2150
    assert r['native_launch']['initial_speed']==base['FX_vitesse_de_depart']
    assert r['native_launch']['friction']==base['FX_frottement'] and r['native_launch']['low_arc']==base.get('FX_tir_tendu',False)
    c=r['config'];assert c['launch_speed_factor']==.5 and c['native_elevation_factor']==1
    assert c['cruise_clearance_m']==500
    assert c['search_radius_m']==1000 and c['sensor_half_angle_deg']==30
    assert c['turn_radius_m']==100 and c['terminal_speed_factor']==1.5 and c['terminal_accel_seconds']==.5
    print('PASS: loitering mortar/sensors/target entity/LINK visual; exhaust removed; gamefx unchanged')
