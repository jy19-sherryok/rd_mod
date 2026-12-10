"""Bounded read-only AWACS snapshot; no injection, writes, calls, or UI input."""
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from awacs.build_data import STAGE
from fpv.build_data import Editor,Edat,MEMBER


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--ndf',type=Path,default=STAGE/'NDF_Win.dat')
    parser.add_argument('--air-ew-report',type=Path)
    opt=parser.parse_args()
    report=json.loads((STAGE/'report.json').read_text())
    db=Editor(Edat(opt.ndf).get(MEMBER)).db
    platforms={}
    for i in range(len(db.o)):
        if db.cls(i)!='TUniteAuSolDescriptor':continue
        row=db.read(i)
        platforms[row['DescriptorId']]=(i,row)
    ammo={}
    for pair in report['ammo_pairs']:
        for key in ('source','enhanced'):
            row=db.read(pair[key]);rule=db.read(row['HitRollRule']['ref'])
            ammo[row['DescriptorId']]={'object':pair[key],'boosted':key=='enhanced',
                'accuracy':rule.get('HitProbability'),'range_tba':row.get('PorteeMaximaleTBA'),
                'range_ha':row.get('PorteeMaximaleHA'),'anti_ship':pair['anti_ship'],
                'range_sea':row.get('PorteeMaximaleBateaux')}
    if opt.air_ew_report:
        tiers=json.loads(opt.air_ew_report.read_text())['tiers']
        for tier in tiers:
            for pair,oid in zip(report['ammo_pairs'],tier['ammunition']):
                row=db.read(oid);rule=db.read(row['HitRollRule']['ref'])
                ammo[row['DescriptorId']]={'object':oid,'boosted':True,
                    'suppression':tier['coefficient'],'accuracy':rule.get('HitProbability'),
                    'range_tba':row.get('PorteeMaximaleTBA'),'range_ha':row.get('PorteeMaximaleHA'),
                    'anti_ship':pair['anti_ship'],'range_sea':row.get('PorteeMaximaleBateaux')}
    pids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(
        ['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I)
    assert len(pids)==1,'Expected one running game'
    kernel=ct.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenProcess.restype=wt.HANDLE
    kernel.ReadProcessMemory.argtypes=[wt.HANDLE,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.POINTER(ct.c_size_t)]
    kernel.CloseHandle.argtypes=[wt.HANDLE]
    handle=kernel.OpenProcess(0x410,False,int(pids[0]));assert handle
    def read(address,size):
        assert 0<size<=262144
        buf=ct.create_string_buffer(size);n=ct.c_size_t()
        if not kernel.ReadProcessMemory(handle,address,buf,size,ct.byref(n)) or n.value!=size:
            return bytes(size)
        return buf.raw
    def u32(address):return struct.unpack('<I',read(address,4))[0]
    def f32(address):return struct.unpack('<f',read(address,4))[0]
    result={'pid':int(pids[0]),'read_only':True,'units':[]}
    try:
        world=u32(0x201d31c);assert world
        result['tick']=u32(world+0x2bc)
        for w in range(32):
            entries,count=struct.unpack('<II',read(0x2037d34+w*0x50,8))
            if not entries or not 0<count<=65536:continue
            for index in range(count):
                unit=u32(entries+4*index);head=read(unit,0x44) if unit else bytes(0x44)
                if struct.unpack_from('<I',head)[0]!=0x199440c or not head[0x40]:continue
                uid=struct.unpack_from('<I',head,0x20)[0]
                if uid!=(w<<16|index):continue
                desc=u32(unit+0x28);guid=read(desc+0xc,16).hex()
                if guid not in platforms:continue
                oid,row=platforms[guid]
                n,pointer=struct.unpack_from('<II',head,0x30);n&=0x7ffffff
                if not pointer or n>128:continue
                modules={}
                for i in range(n):
                    module=u32(pointer+8*i+4)
                    if module:modules[u32(module)]=module
                item={'uid':hex(uid),'unit':oid,'name':row.get('ClassNameForDebug'),
                      'provider':oid==report['unit'],'weapons':[]}
                if 'AttacheAeroport' in dict(row.get('Modules',[])) and 0x19a1bb8 in modules:
                    scanner=modules[0x19a1bb8];base=u32(scanner+4)
                    item['scanner']={'plane_base':f32(base+0x74),'plane_current':f32(scanner+0x80),
                        'air_strength_base':f32(base+0x2c),'air_strength_current':f32(scanner+0x34),
                        'sea_strength_base':f32(base+0x54),'sea_strength_current':f32(scanner+0x60),
                        'sea_distance_base':f32(base+0x7c),'sea_distance_current':f32(scanner+0x88),
                        'ground_base':f32(base+0x1c),'ground_current':f32(scanner+0x18)}
                wm=modules.get(0x19bf3a8)
                if wm:
                    turrets=u32(wm+0x20);nt=u32(wm+0x24)
                    if turrets and nt<=64:
                        for ti in range(nt):
                            turret=u32(turrets+4*ti);cursors=u32(turret+0x20);nc=u32(turret+0x24)
                            if not cursors or nc>128:continue
                            for wi in range(nc):
                                mount=u32(cursors+wi*0x70+0x14)
                                if not mount or u32(mount)!=0x19ba048:continue
                                projectile=u32(mount+0xc)
                                if not projectile or u32(projectile)!=0x19b00ac:continue
                                identity=read(projectile+0xc,16).hex()
                                if identity in ammo:
                                    item['weapons'].append(ammo[identity]|{'native_range_tba':f32(projectile+0x74),
                                        'native_range_ha':f32(projectile+0x7c),'native_range_sea':f32(projectile+0x8c)})
                result['units'].append(item)
    finally:kernel.CloseHandle(handle)
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({'tick':result['tick'],'providers':sum(u['provider'] for u in result['units']),
        'aircraft_and_radar':[u for u in result['units'] if u.get('scanner') or u['weapons']]},indent=1))


if __name__=='__main__':main()
