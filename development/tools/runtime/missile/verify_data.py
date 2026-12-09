"""Read back HJ-9 isolation and validate every new native hook against the supported PE."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from build_data import Editor, fpv, ROOT, WZ550, AMMO, MISSILE, MOVEMENT, PREFIX, HJ8_PREFIX, Z9, HJ8_AMMO, HJ8_MISSILE, HJ8_MOVEMENT
from build_data import infantry_guids, RETARGET

EXE_HASH = '5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
CALLS = {0xCE199E: 0xCEDD10, 0xCEE19F: 0xCEDD10, 0xCF400E: 0xCED210, 0xCF2C96: 0xCEE580}
CALLS.update({0xCED5B8: 0xCDE770})


def verify(folder, source_override=None):
    report = json.loads((folder/'report.json').read_text(encoding='utf8'))
    source = source_override or Path(report['source_path'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == report['source_sha256']
    path = folder/'NDF_Win.dat'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == report['ndf_sha256']
    old_archive, archive = fpv.Edat(source), fpv.Edat(path)
    before, after = Editor(old_archive.get(fpv.MEMBER)), Editor(archive.get(fpv.MEMBER))
    d, old = after.db, before.db
    assert len(d.o)-len(old.o) == report['added_objects'] == 16
    assert report['modified_original_objects']==[WZ550,Z9]
    assert all(d.o[i] == old.o[i] for i in range(len(old.o)) if i not in (WZ550,Z9))
    original_unit, unit = old.read(WZ550), d.read(WZ550)
    assert {k:v for k,v in original_unit.items() if k != 'Modules'} == {
        k:v for k,v in unit.items() if k != 'Modules'}
    modules = dict(unit['Modules']); original_modules = dict(original_unit['Modules'])
    assert {k:v for k,v in modules.items() if k != 'WeaponManager'} == {
        k:v for k,v in original_modules.items() if k != 'WeaponManager'}
    alias = lambda key: report['aliases'][PREFIX+key]
    row = lambda key: d.read(alias(key))
    assert modules['WeaponManager'] == {'ref': alias('weapon-selector')}
    original_selector = old.read(original_modules['WeaponManager']['ref'])
    assert row('weapon-selector')['Selection'] == original_selector['Selection']
    assert row('weapon-selector')['Default'] == {'ref': alias('weapon-manager')}
    wm = row('weapon-manager')
    assert wm['Salves'] == old.read(original_selector['Default']['ref'])['Salves']
    turret = d.read(wm['TurretDescriptorList'][0]['ref'])
    mount = d.read(turret['MountedWeaponDescriptorList'][0]['ref'])
    assert mount['Ammunition'] == {'ref': alias('ammo')}
    assert row('ammo')['IsFireAndForget'] is True
    assert row('ammo')['MissileDescriptor'] == {'ref': alias('missile')}
    assert {k:v for k,v in row('ammo').items() if k not in ('DescriptorId','IsFireAndForget','MissileDescriptor')} == {
        k:v for k,v in old.read(AMMO).items() if k not in ('DescriptorId','IsFireAndForget','MissileDescriptor')}
    assert row('ammo').get('Guidance', 0) == old.read(AMMO).get('Guidance', 0)
    assert not row('ammo').get('IsSubAmmunition', False)
    assert {k:v for k,v in row('top-ammo').items() if k != 'DescriptorId'} == {
        k:v for k,v in row('ammo').items() if k != 'DescriptorId'}
    assert alias('top-ammo') in after.topo
    missile_modules = dict(row('missile')['Modules'])
    original_missile_modules = dict(old.read(MISSILE)['Modules'])
    assert missile_modules['MouvementHandler'] == {'ref': alias('movement')}
    assert {k:v for k,v in missile_modules.items() if k != 'MouvementHandler'} == {
        k:v for k,v in original_missile_modules.items() if k != 'MouvementHandler'}
    assert row('movement') == old.read(MOVEMENT)
    assert row('missile')['DescriptorId'] != old.read(MISSILE)['DescriptorId']
    assert alias('missile') in after.topo
    assert all(old_archive.get(n) == archive.get(n) for n in old_archive.entries if n != fpv.MEMBER)
    header = (folder/'missile_data.h').read_text(encoding='ascii')
    excluded = infantry_guids(old)
    assert report['retarget'] == RETARGET | {'excluded_infantry_count':len(excluded)}
    assert excluded == infantry_guids(d)
    expected = 'infantry_guids{{\n'+''.join('    {'+','.join(str(v) for v in guid)+'},\n' for guid in excluded)+'}};'
    assert expected in header
    for key, alias_key in (('ammo','ammo'),('missile','missile'),('top_ammo','top-ammo')):
        guid = bytes.fromhex(row(alias_key)['DescriptorId'])
        assert report[key+'_guid'] == guid.hex()
        assert key+'_guid{'+','.join(str(v) for v in guid)+'}' in header
    assert report['climb_seconds'] == 2.5 and report['terminal_preempts_climb']
    assert report['direct_launch_range_m'] == 500 and report['height_agl_m'] == 250
    assert report['dive_range_m'] == 300 and report['climb_immediately']
    assert report['top_armor_after_full_climb']
    h=report['hj8']; ha=lambda key:report['aliases'][HJ8_PREFIX+key]
    hr=lambda key:d.read(ha(key))
    assert {k:v for k,v in d.read(Z9).items() if k!='Modules'}=={k:v for k,v in old.read(Z9).items() if k!='Modules'}
    hm,om=dict(d.read(Z9)['Modules']),dict(old.read(Z9)['Modules'])
    assert {k:v for k,v in hm.items() if k!='WeaponManager'}=={k:v for k,v in om.items() if k!='WeaponManager'}
    assert hm['WeaponManager']=={'ref':ha('weapon-selector')}
    os=old.read(om['WeaponManager']['ref'])
    assert hr('weapon-selector')['Selection']==os['Selection']
    assert hr('weapon-selector')['Default']=={'ref':ha('weapon-manager')}
    assert hr('weapon-manager')['Salves']==old.read(os['Default']['ref'])['Salves']
    mount=d.read(d.read(hr('weapon-manager')['TurretDescriptorList'][0]['ref'])['MountedWeaponDescriptorList'][0]['ref'])
    assert mount['Ammunition']=={'ref':ha('ammo')}
    assert hr('ammo')['IsFireAndForget'] and hr('ammo')['MissileDescriptor']=={'ref':ha('missile')}
    skip=('DescriptorId','IsFireAndForget','MissileDescriptor')
    assert {k:v for k,v in hr('ammo').items() if k not in skip}=={k:v for k,v in old.read(HJ8_AMMO).items() if k not in skip}
    assert {k:v for k,v in hr('top-ammo').items() if k!='DescriptorId'}=={k:v for k,v in hr('ammo').items() if k!='DescriptorId'}
    assert hr('movement')==old.read(HJ8_MOVEMENT)
    assert dict(hr('missile')['Modules'])==dict(old.read(HJ8_MISSILE)['Modules'])|{'MouvementHandler':{'ref':ha('movement')}}
    assert ha('missile') in after.topo and ha('top-ammo') in after.topo
    for key,alias_key in (('ammo','ammo'),('missile','missile'),('top_ammo','top-ammo')):
        guid=hr(alias_key)['DescriptorId']; assert h[key+'_guid']==guid
        assert 'hj8_'+key+'_guid{'+','.join(str(v) for v in bytes.fromhex(guid))+'}' in header
    assert h['climb_seconds']==4 and h['height_agl_m']==450 and h['direct_launch_range_m']==0
    assert h['dive_range']=='current_agl_height' and h['top_armor_after_full_climb']
    print('Missile data passed: 16 clones; WZ-550 and Z-9 HJ-8 only; separate top-armor provenance; other objects/members unchanged')


def verify_hooks(executable):
    import capstone
    import pefile
    assert hashlib.sha256(executable.read_bytes()).hexdigest() == EXE_HASH
    pe = pefile.PE(str(executable))
    image, base = pe.get_memory_mapped_image(), pe.OPTIONAL_HEADER.ImageBase
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    for site, target in CALLS.items():
        data = image[site-base:site-base+5]
        assert data == b'\xe8'+struct.pack('<I', (target-site-5)&0xffffffff)
        ins = next(decoder.disasm(data, site))
        assert ins.size == 5 and ins.mnemonic == 'call' and int(ins.op_str, 16) == target
    assert struct.unpack_from('<I', image, 0x19b9e44-base)[0] == 0xCD0A10
    assert image[0xCDE93A-base:0xCDE93A-base+3] == b'\xc2\x1c\x00', 'Contact ABI must pop seven stack arguments'
    assert image[0xB4D0B0-base:0xB4D0B0-base+3] == b'\xc2\x04\x00', 'Target snapshot constructor is thiscall with one argument'
    assert image[0xDA2F6C-base] == 0xc3, 'Native weapon eligibility uses caller stack cleanup'
    print('HJ-9 ABI sites passed: executable SHA-256, 5 call instructions, contact ABI, destructor vtable; extension ground-impact site excluded')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'development/build/missile/data')
    parser.add_argument('--exe', type=Path, default=GAME/'WarGame3.exe')
    parser.add_argument('--source', type=Path, help='Hash-matching input checkpoint for verification after installation')
    args = parser.parse_args()
    verify(args.out, args.source)
    verify_hooks(args.exe)
