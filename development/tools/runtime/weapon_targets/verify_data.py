"""Read back every new category, its interception graph, FPV isolation and PE calls."""
import json
from pathlib import Path
import struct
import sys
import math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import STAGE, CONFIG
from weapon_targets.classification import Kind, ROLE_BASE, ROLE_FPV, classify_in_db
from airborne_ew.build_data import AircraftEditor, digest
from fpv.build_data import Edat, MEMBER
from fpv.deploy import GAME
from awacs.build_data import body


def verify():
    import pefile
    r=json.loads((STAGE/'report.json').read_text());config=json.loads(CONFIG.read_text())
    assert digest(STAGE/'source-NDF_Win.dat')==r['source_sha256']
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    assert digest(STAGE/'ZZ_Win.dat')==r['loc_sha256']
    original=Edat(STAGE/'source-NDF_Win.dat');candidate=Edat(STAGE/'NDF_Win.dat')
    old=AircraftEditor(original.get(MEMBER)).db;d=AircraftEditor(candidate.get(MEMBER)).db
    assert all(candidate.get(n)==original.get(n) for n in original.entries if n!=MEMBER)
    index={a['ammo']:a for a in r['ammunition']}
    expected=set(config['fpv_units'])|{config['ztz99a_aps']['unit']}
    for i in range(len(old.o)):
        if old.cls(i)!='TAmmunition':continue
        a=old.read(i);kind=Kind.LOITERING if i in config['loitering_ammunition'] else classify_in_db(old,a)
        if kind==Kind.OTHER:
            assert d.o[i]==old.o[i],i
            continue
        entry=index[i];assert entry['kind']==int(kind)
        after=d.read(i)
        assert {k:v for k,v in after.items() if k!='MissileDescriptor'}=={k:v for k,v in a.items() if k!='MissileDescriptor'},i
        missile=entry['missile'];m=d.read(missile);mods=dict(m['Modules'])
        assert d.cls(missile)=='TUniteDescriptor'
        assert d.read(body(d,mods['TypeUnit']))['TypeUnitValue']==ROLE_BASE+int(kind)
        flags=d.read(body(d,mods['Flags']))['InitialFlagSet']
        assert {10,57,109}.issubset(flags) and 78 not in flags
        assert d.read(body(d,mods['Position']))['InGeoDb'] is True
        assert d.read(body(d,mods['Damage']))['MaxDamages']>0
        if entry['native_missile'] is not None:
            assert after['MissileDescriptor']=={'ref':missile};expected.add(i)
            previous=dict(old.read(entry['native_missile'])['Modules'])
            assert mods['MouvementHandler']==previous['MouvementHandler']
            assert mods['GuidedMissile']==previous['GuidedMissile']
        else:
            assert d.o[i]==old.o[i],i
            assert not any(k in mods for k in ('GuidedMissile','MouvementHandler','ApparenceModel'))
    for uid in config['fpv_units']:
        u=d.read(uid);ou=old.read(uid);mods=dict(u['Modules']);om=dict(ou['Modules'])
        assert {k:v for k,v in u.items() if k!='Modules'}=={k:v for k,v in ou.items() if k!='Modules'}
        assert {k:v for k,v in mods.items() if k!='TypeUnit'}=={k:v for k,v in om.items() if k!='TypeUnit'}
        assert d.read(body(d,mods['TypeUnit']))['TypeUnitValue']==ROLE_FPV
        assert d.cls(body(d,mods['MouvementHandler']))=='TMouvementHandlerHelicopterDescriptor'
    changed={i for i in range(len(old.o)) if old.o[i]!=d.o[i]}
    assert changed==expected and sorted(changed)==r['modified_original_objects']
    assert set(r['categories'])=={k.name for k in Kind if k!=Kind.OTHER}
    verify_aps(old,d,r['aps'],config['ztz99a_aps'])
    exe=GAME/'WarGame3.exe';assert digest(exe)=='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
    pe=pefile.PE(str(exe));im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    checks=[]
    for target,sites in ((0xcf7fe0,(0xcdf2e3,0xce1b50)),(0xcf81f0,(0xc71ad5,0xc821d8)),
                         (0xda2c70,(0xc44143,0xd87e24,0xd8bb6d,0xd8d8e4,0xdaee0b))):
        for site in sites:
            expected_bytes=b'\xe8'+struct.pack('<i',target-site-5)
            assert im[site-base:site-base+5]==expected_bytes,hex(site)
            checks.append({'site':hex(site),'target':hex(target),'bytes':expected_bytes.hex()})
    assert im[0xcf81e4-base:0xcf81e7-base]==bytes.fromhex('c22c00')
    assert im[0xcf83dd-base:0xcf83e0-base]==bytes.fromhex('c23000')
    result=dict(status='passed',ndf_sha256=r['ndf_sha256'],loc_sha256=r['loc_sha256'],
                categories=r['categories'],fpv_role=ROLE_FPV,original_changes=len(changed),
                native_calls=checks,installed=False,combat_tested=False)
    (STAGE/'verification.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))


def verify_aps(old,d,r,c):
    uid=c['unit'];u=d.read(uid);before=old.read(uid);mods=dict(u['Modules']);om=dict(before['Modules'])
    assert {k:v for k,v in u.items() if k!='Modules'}=={k:v for k,v in before.items() if k!='Modules'}
    assert {k:v for k,v in mods.items() if k not in ('WeaponManager','ApparenceModel')}=={
        k:v for k,v in om.items() if k not in ('WeaponManager','ApparenceModel')}
    wm=d.read(body(d,mods['WeaponManager']));ow=old.read(body(old,om['WeaponManager']))
    stock=c['stock'];assert wm['Salves'][stock]==c['rounds']==4
    assert wm['Salves'][:stock]+wm['Salves'][stock+1:]==ow['Salves'][:stock]+ow['Salves'][stock+1:]
    assert {k:v for k,v in wm.items() if k not in ('TurretDescriptorList','Salves')}=={
        k:v for k,v in ow.items() if k not in ('TurretDescriptorList','Salves')}
    assert wm['TurretDescriptorList'][:-1]==ow['TurretDescriptorList']
    assert wm['TurretDescriptorList'][-1]=={'ref':r['turret']}
    turret=d.read(r['turret'])
    assert turret['TagIndex']==c['turret_index'] and turret['Tag']==f"tourelle{c['turret_index']}"
    for key,value in (('VitesseRotation',math.radians(c['rotation_deg_per_second'])),
        ('AngleRotationMax',2*math.pi),('AngleRotationMinPitch',math.radians(c['pitch_min_deg'])),
        ('AngleRotationMaxPitch',math.radians(c['pitch_max_deg']))):
        assert math.isclose(turret[key],value,rel_tol=1e-6)
    assert len(turret['MountedWeaponDescriptorList'])==1
    mount=d.read(r['mount']);assert turret['MountedWeaponDescriptorList'][-1]=={'ref':r['mount']}
    assert mount['SalvoStockIndex']==stock and mount['SalvoStockIndex_ForInterface']==-1
    assert mount['EffectTag']==c['effect_tag']
    a=d.read(r['ammo']);q=old.read(c['supply_donor_ammo'])
    for key in ('SupplyCost','NbTirParSalves','AffichageMunitionParSalve','HitRollRule',
                'TempsEntreDeuxTirs','TempsEntreDeuxFx','TempsEntreDeuxSalves',
                'IsFireAndForget','Arme','PhysicalDamages','MissileTimeBetweenCorrections'):
        assert a.get(key)==q.get(key),(key,a.get(key),q.get(key))
    assert a.get('Guidance',0)==0 and a['ProjectileType']==5 and not a['AffichageMenu']
    assert math.isclose(a['TempsDeVisee'],c['aim_seconds'],rel_tol=1e-6)
    assert r['range_m']==c['range_m']
    for key in ('PorteeMaximaleTBA','PorteeMaximaleProjectile'):
        assert math.isclose(a[key],c['range_m']*520./7.,rel_tol=1e-6)
    assert not any(a.get(k,0) for k in ('PorteeMaximale','PorteeMaximaleHA','PorteeMaximaleBateaux',
        'PorteeMinimale','PorteeMinimaleTBA','PorteeMinimaleHA','PorteeMinimaleProjectile','PorteeMinimaleBateaux'))
    mm=dict(d.read(r['missile'])['Modules']);qm=dict(old.read(q['MissileDescriptor']['ref'])['Modules'])
    assert not any(k in mm for k in ('ApparenceModel','GroupeCombat'))
    assert all(mm[k]==qm[k] for k in ('GuidedMissile','MouvementHandler'))
    assert d.read(body(d,mm['TypeUnit']))['TypeUnitValue']==ROLE_BASE+int(Kind.IR_AA)
    assert {10,57,109}.issubset(d.read(body(d,mm['Flags']))['InitialFlagSet'])
    assert d.read(body(d,mm['Position']))['InGeoDb'] is True
    assert d.read(body(d,mm['Damage']))['MaxDamages']>0
    source_app=old.read(body(old,om['ApparenceModel']));oc=old.read(source_app['Depiction']['ref'])
    old_template=old.read(oc['DepictionTemplate']['ref']);new_template=d.read(r['appearance_template'])
    assert {k:v for k,v in new_template.items() if k!='Actions'}=={k:v for k,v in old_template.items() if k!='Actions'}
    assert new_template['Actions'][:-1]==old_template['Actions']
    assert new_template['Actions'][-1]==[[c['effect_tag'],'tir','1'],{'ref':r['effect']}]
    parts=d.read(r['effect'])['SubHappenings'];assert parts[1]=={'ref':59045}
    firing=d.read(parts[0]['ref']);assert d.cls(parts[0]['ref'])=='TFiringHappening'
    for key in ('TargetPositionPhysicalPropertyName','FlyingTimeAndHitPhysicalPropertyName'):
        assert firing[key]==turret[key]
    assert firing['ActionDescriptor']=={'ref':r['launch']}
    assert d.read(r['launch'])['SousMobile']==c['anchor']=='Axe_Canon_01'
    old_fx=next(v['ref'] for k,v in old_template['Actions'] if k==['weapon_effet_tag1','tir','1'])
    old_seq=old.read(old_fx)['SubHappenings'][0]['ref']
    old_launch=old.read(old.read(old_seq)['ActionDescriptor']['ref'])
    assert d.read(r['fxcall'])['Action']==old.read(old_launch['EffetToLaunch']['ref'])['Action']
    assert r['target_kinds']==['RPG','FPV','LOITERING','SEAD','ATGM']


if __name__=='__main__': verify()
