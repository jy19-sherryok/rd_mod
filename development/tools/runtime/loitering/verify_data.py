"""Read back the mortar, dual payloads, sensor and retail Hellfire visual."""
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER
from awacs.build_data import body
from loitering.build_data import FX_MEMBER


def verify_native(exe):
    """Check borrowed motion/action ABIs against the supported retail binary."""
    import pefile
    import struct
    assert digest(exe)=='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
    pe=pefile.PE(str(exe));image=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    for site,target in ((0xcf3057,0x540620),(0xcf3075,0x98db10),(0xcf3086,0x98dc80),(0xcea755,0xa73970),
                        (0xb545bd,0xb53e90),(0xb54632,0x9782e0)):
        assert image[site-base:site-base+5]==b'\xe8'+struct.pack('<i',target-site-5),hex(site)
    assert image[0xcf307b-base:0xcf307f-base]==bytes.fromhex('6a076a03') # motion type 3 / mask 7
    assert image[0x98db7e-base:0x98db81-base]==bytes.fromhex('c21400') # state: 5 args
    assert image[0x98dcfe-base:0x98dd01-base]==bytes.fromhex('c20c00') # event: 3 args
    assert image[0x1496d10-base:0x1496d25-base]==bytes.fromhex('8b4424048b4c2408c74010000000008908ff4010c3')
    # Action names use the registry index stored by 4E8800, unlike the raw
    # shared-string pointer constructor 4E6B00 used by map path styles.
    assert image[0x4e88e2-base:0x4e88ea-base]==bytes.fromhex('8b45f08b40048907')
    assert image[0x4e890f-base:0x4e8912-base]==bytes.fromhex('c20400')
    assert image[0xcf887a-base:0xcf887d-base]==bytes.fromhex('f6c101') # damage requires bit 1
    assert image[0x540272-base:0x540279-base]==bytes.fromhex('f30f10cb0f1109') # W=cos, XYZ=axis*sin
    print('PASS: retail LINK motion type-3/mask-7 and Hellfire action-dispatch ABI')


def verify(source,candidate,r):
    from fpv.deploy import GAME
    verify_native(GAME/'WarGame3.exe')
    assert digest(source)==r['source_sha256'] and digest(candidate)==r['ndf_sha256']
    a,b=Edat(source),Edat(candidate);old=AircraftEditor(a.get(MEMBER)).db;d=AircraftEditor(b.get(MEMBER)).db
    assert all(a.get(n)==b.get(n) for n in a.entries if n!=MEMBER)
    assert [i for i in range(len(old.o)) if old.o[i]!=d.o[i]]==r['modified_original_objects']==[r['unit']]
    ammo=d.read(r['ammo']);base=old.read(r['original_ammo'])
    ignore={'DescriptorId','Name','TypeName','Arme','PhysicalDamages','Level'}
    assert {k:v for k,v in ammo.items() if k not in ignore}=={k:v for k,v in base.items() if k not in ignore}
    assert ammo['ProjectileType']==1 and ammo['TirIndirect'] and ammo['NbTirParSalves']==4 and 'MissileDescriptor' not in ammo
    assert (ammo['Arme'],ammo['PhysicalDamages'],ammo['Level'])==(3,5.,3)
    heat=d.read(r['heat_ammo']);assert (heat['Arme'],heat['PhysicalDamages'],heat['Level'])==(54,1.,2)
    assert not heat['EfficaciteSelonPortee'] and heat['RadiusSplashPhysicalDamages']==old.read(88703)['RadiusSplashPhysicalDamages']
    changed={'DescriptorId','Arme','PhysicalDamages','Level','EfficaciteSelonPortee','RadiusSplashPhysicalDamages'}
    assert {k:v for k,v in heat.items() if k not in changed}=={k:v for k,v in ammo.items() if k not in changed}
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
    template=d.read(r['appearance_template'])
    original_missile=old.read(r['config']['visual_ammunition_donor'])['MissileDescriptor']['ref']
    assert original_missile==r['visual_missile'] and old.read(original_missile)['ClassNameForDebug']=='Missile_AGM114A'
    visual=dict(old.read(original_missile)['Modules'])
    original_app=old.read(body(old,visual['ApparenceModel']))
    carrier=old.read(original_app['Depiction']['ref'])
    original_template=old.read(carrier['DepictionTemplate']['ref'])
    assert template==original_template and not template.get('SubDepictions') and not template.get('Operators')
    assert {tuple(k) for k,v in template['Actions']}=={('fx_propulsion_on',),('fx_propulsion_off',),('fx_fire',)}
    mesh=d.read(d.read(template['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref'])
    assert mesh['FileName']=='GameData:/Assets/3D/Units/Ammo/Missiles/Hellfire.Ase2NdfBin'
    assert r['exhaust']['enabled'] is True
    before=AircraftEditor(a.get(FX_MEMBER)).db
    assert before.read(7083)['Gravity']=={'ref':4198} and before.read(4198)['Value']==r['native_launch']['gravity']==-2150
    assert r['native_launch']['initial_speed']==base['FX_vitesse_de_depart']
    assert r['native_launch']['friction']==base['FX_frottement'] and r['native_launch']['low_arc']==base.get('FX_tir_tendu',False)
    c=r['config'];assert c['launch_speed_factor']==1 and c['native_elevation_factor']==2
    assert c['cruise_clearance_m']==500
    assert c['search_radius_m']==1000 and c['sensor_half_angle_deg']==30
    assert c['sensor_delay_seconds']==1
    assert c['cruise_speed_mps']==160 and c['vertical_speed_mps']==56
    assert c['turn_radius_m']==200 and c['terminal_speed_factor']==1.5 and c['terminal_accel_seconds']==.5
    print('PASS: loitering mortar/sensors/3HP; native 5HE/20HEAT; retail Hellfire mesh/propulsion; gamefx unchanged')
