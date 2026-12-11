"""Read back every new category, its interception graph, FPV isolation and PE calls."""
import json
from pathlib import Path
import struct
import sys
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
    expected=set(config['fpv_units'])
    for i in range(len(old.o)):
        if old.cls(i)!='TAmmunition':continue
        a=old.read(i);kind=classify_in_db(old,a)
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
    exe=GAME/'WarGame3.exe';assert digest(exe)=='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
    pe=pefile.PE(str(exe));im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    checks=[]
    for target,sites in ((0xcf7fe0,(0xcde829,0xcdf2e3,0xce1b50)),(0xcf81f0,(0xc71ad5,0xc821d8,0xcde8b4)),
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


if __name__=='__main__': verify()
