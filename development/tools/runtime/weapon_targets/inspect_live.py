"""Read-only combat evidence: descriptor identity, HP, weapons and native stocks.

Never writes game memory, invokes game functions or issues orders. Stock decoding
mirrors retail DA3490/DA3570: three buckets at +0/+4/+8, cost at +10, stride 50.
"""
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
import math
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Editor,Edat,MEMBER
from weapon_targets.build_data import STAGE


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--ndf',type=Path,default=STAGE/'NDF_Win.dat')
    p.add_argument('--samples',type=int,default=1)
    p.add_argument('--interval',type=float,default=.2)
    o=p.parse_args();assert 1<=o.samples<=3600 and .1<=o.interval<=10
    d=Editor(Edat(o.ndf).get(MEMBER)).db
    names={d.read(i)['DescriptorId']:(i,d.read(i).get('ClassNameForDebug',d.cls(i)))
           for i in range(len(d.o)) if d.cls(i) in ('TUniteDescriptor','TUniteAuSolDescriptor','TAmmunition')}
    ids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(
        ['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I)
    assert len(ids)==1,'Expected one game'
    k=ct.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE
    k.ReadProcessMemory.argtypes=[wt.HANDLE,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.POINTER(ct.c_size_t)]
    k.CloseHandle.argtypes=[wt.HANDLE]
    h=k.OpenProcess(0x410,False,int(ids[0]));assert h,ct.get_last_error()
    def read(a,n):
        assert 0<n<=262144
        b=ct.create_string_buffer(n);got=ct.c_size_t()
        return b.raw if k.ReadProcessMemory(h,a,b,n,ct.byref(got)) and got.value==n else bytes(n)
    def u(a):return struct.unpack('<I',read(a,4))[0]
    def f(a):return struct.unpack('<f',read(a,4))[0]
    result=dict(pid=int(ids[0]),read_only=True,ndf=str(o.ndf),
                ndf_sha256=hashlib.sha256(o.ndf.read_bytes()).hexdigest(),samples=[])
    o.out.parent.mkdir(parents=True,exist_ok=True)
    def flush():
        temporary=o.out.with_suffix(o.out.suffix+'.tmp');temporary.write_text(json.dumps(result,indent=2))
        temporary.replace(o.out)
    try:
        for sample in range(o.samples):
            start=time.monotonic();world=u(0x201d31c)
            row=dict(tick=u(world+0x2bc) if world else None,entities=[])
            for w in range(32):
                entries,count=struct.unpack('<II',read(0x2037d34+w*0x50,8))
                if not entries or not 0<count<=65536:continue
                table=read(entries,count*4)
                for index,(unit,) in enumerate(struct.iter_unpack('<I',table)):
                    if not unit:continue
                    head=read(unit,0x44);uid=struct.unpack_from('<I',head,0x20)[0]
                    if struct.unpack_from('<I',head)[0]!=0x199440c or uid!=w<<16|index or not head[0x40]:continue
                    desc=u(unit+0x28);guid=read(desc+0xc,16).hex()
                    oid,name=names.get(guid,(None,None))
                    item=dict(uid=hex(uid),address=hex(unit),descriptor=guid,object=oid,name=name)
                    n,mp=struct.unpack_from('<II',head,0x30);n&=0x7ffffff
                    if not mp or n>128:continue
                    modules={u(m):m for _,m in struct.iter_unpack('<II',read(mp,n*8)) if m}
                    if (m:=modules.get(0x19a1184)):item['position']=struct.unpack('<fff',read(m+0x30,12))
                    if (m:=modules.get(0x19b5b08)):
                        item['hp']=f(m+0x194)-f(m+0x19c);item['suppression_tier']=u(m+0x1b0)
                    if (m:=modules.get(0x19b2350)):item['company']=hex(u(m+0x10))
                    if (m:=modules.get(0x19b9e40)):item['guided']=read(m,0xb4).hex()
                    if (wm:=modules.get(0x19bf3a8)):
                        item['stocks']=[];stocks=u(wm+0xc4);ns=u(wm+0xc8)
                        if stocks and ns<=64:
                            for si in range(ns):
                                record=read(stocks+si*0x50,0x50)
                                buckets=struct.unpack_from('<3I',record);cost=struct.unpack_from('<I',record,0x10)[0]
                                if not cost and si>=4:continue
                                item['stocks'].append(dict(index=si,buckets=buckets,cost=cost,
                                    capacity=struct.unpack_from('<I',record,0x18)[0]//cost if cost else None,
                                    rounds=sum(buckets)//cost if cost else None,raw=record.hex()))
                        item['weapons']=[];turrets=u(wm+0x20);nt=u(wm+0x24)
                        if turrets and nt<=64:
                            for ti in range(nt):
                                tr=u(turrets+4*ti);cursors=u(tr+0x20);nc=u(tr+0x24)
                                if not cursors or nc>128:continue
                                for wi in range(nc):
                                    cursor=cursors+wi*0x70;mount=u(cursor+0x14);ammo=u(mount+0xc) if mount else 0
                                    if not ammo or u(ammo)!=0x19b00ac:continue
                                    aid=read(ammo+0xc,16).hex();ao,an=names.get(aid,(None,None))
                                    item['weapons'].append(dict(turret=ti,mount=wi,ammo_object=ao,ammo_guid=aid,
                                        owner=hex(u(tr+0xb8)),target=hex(u(tr+0x120)),state=u(tr+0x84),
                                        cursor=hex(cursor),raw=read(cursor,0x70).hex(),turret_raw=read(tr,0x128).hex()))
                                    if name=='Unit_RD_C625E_CHI' and ti<2 and u(tr)==0x19bef94:
                                        item['weapons'][-1].update(yaw=f(tr+0x20c),pitch=f(tr+0x204),
                                            speed_deg=math.degrees(f(u(tr+0x7c)+0x48)))
                    row['entities'].append(item)
            result['samples'].append(row)
            if sample%10==0 or sample+1==o.samples:
                flush()
            if sample+1<o.samples:time.sleep(max(0,o.interval-(time.monotonic()-start)))
    finally:
        k.CloseHandle(h)
        if result['samples']:flush()
    print(json.dumps(dict(pid=result['pid'],samples=len(result['samples']),tick=row['tick'],
        units=[dict(uid=e['uid'],name=e['name'],hp=e.get('hp'),
                    rounds=[s['rounds'] for s in e.get('stocks',[])[:4]])
               for e in row['entities'] if e.get('object')==126813 or e.get('name')=='Unit_RD_C625E_CHI'],
        out=str(o.out))))


if __name__=='__main__':main()
