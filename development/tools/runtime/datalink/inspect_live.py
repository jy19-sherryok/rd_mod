"""Bounded read-only munition movement and native sensor snapshots."""
import argparse,ctypes as ct,json,re,struct,subprocess,time
from ctypes import wintypes as wt
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--samples',type=int,default=1);p.add_argument('--interval',type=float,default=.5)
    p.add_argument('--descriptor',action='append',default=[],help='Only capture these descriptor GUIDs (including companies)');o=p.parse_args()
    assert 1<=o.samples<=3600 and .1<=o.interval<=10
    ids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I)
    assert len(ids)==1
    k=ct.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE
    k.ReadProcessMemory.argtypes=[wt.HANDLE,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.POINTER(ct.c_size_t)];k.CloseHandle.argtypes=[wt.HANDLE]
    h=k.OpenProcess(0x410,False,int(ids[0]));assert h
    def read(a,n):
        assert 0<n<=262144
        b=ct.create_string_buffer(n);count=ct.c_size_t()
        if not k.ReadProcessMemory(h,a,b,n,ct.byref(count)) or count.value!=n:return bytes(n)
        return b.raw
    def u(a):return struct.unpack('<I',read(a,4))[0]
    result={'pid':int(ids[0]),'read_only':True,'samples':[]}
    try:
        for sample in range(o.samples):
            w=u(0x201d31c);row={'tick':u(w+0x2bc) if w else None,'entities':[],'observer_pools':{}}
            registry=u(0x201e6a0)
            for offset in (0x104,0xb8):
                index=u(registry+offset);pool=u(0x2026f10+4*index)
                # Native component pools expose their world-0 table directly.
                if pool:
                    entries,count=struct.unpack('<II',read(pool+0x4c,8))
                    if entries and 0<count<=65536:
                        row['observer_pools'][hex(offset)]=[{'uid':hex(i),'vtable':hex(u(mod))} for i in range(count) if (mod:=u(entries+4*i))]
            for world in range(32):
                entries,count=struct.unpack('<II',read(0x2037d34+world*0x50,8))
                if not entries or not 0<count<=65536:continue
                for i in range(count):
                    at=u(entries+4*i)
                    if not at:continue
                    head=read(at,0x44);uid=struct.unpack_from('<I',head,0x20)[0]
                    if uid!=world<<16|i or (not o.descriptor and not head[0x40]):continue
                    desc=u(at+0x28);n,mp=struct.unpack_from('<II',head,0x30);n&=0x7ffffff
                    fake=u(at)==0x19a94e4
                    if o.descriptor and read(desc+0xc,16).hex() not in o.descriptor and not fake:continue
                    item={'uid':hex(uid),'address':hex(at),'vtable':hex(u(at)),'descriptor':read(desc+0xc,16).hex(),'modules':[]}
                    if fake:item['fake_target']={'flag40':head[0x40],'data':read(at,0xc0).hex()}
                    if mp and n<=128:
                        for j in range(n):
                            mod=u(mp+8*j+4)
                            if not mod:continue
                            vt=u(mod)
                            if vt in (0x199cb64,0x19a1bb8,0x19b7044,0x19b9e40,0x19b9da4):
                                item['modules'].append({'vtable':hex(vt),'address':hex(mod),'data':read(mod,0x200 if vt==0x19b9da4 else 0xb4).hex()})
                            if vt==0x19aabfc:item['stealth']={'base':struct.unpack('<f',read(u(mod+4)+0x18,4))[0],'current':struct.unpack('<f',read(mod+0x24,4))[0]}
                            if vt==0x19b5b08:item['hp']=struct.unpack('<f',read(mod+0x194,4))[0]-struct.unpack('<f',read(mod+0x19c,4))[0]
                            if vt==0x19a1184:
                                item['position']=struct.unpack('<fff',read(mod+0x30,12))
                                item['velocity']=struct.unpack('<fff',read(mod+0x3c,12))
                            if vt==0x19a26b4:
                                item['order']={'token':hex(u(mod+0x10)),'generation':u(mod+0x14),'params':hex(u(mod+0x18)),'data':read(u(mod+0x18),96).hex()}
                                item['state_engine']=read(mod,0xc0).hex()
                            if vt==0x19b2350:item['company']=hex(u(mod+0x10))
                            if vt==0x19ba120:item['flight']=read(mod,0x300).hex()
                    row['entities'].append(item)
            result['samples'].append(row)
            if o.samples>1 and sample+1<o.samples:time.sleep(o.interval)
    finally:
        k.CloseHandle(h);o.out.parent.mkdir(parents=True,exist_ok=True);o.out.write_text(json.dumps(result,indent=2))
    print(json.dumps({'samples':len(result['samples']),'tick':row['tick'],'counts':{str(w):sum(int(e['uid'],16)>>16==w for e in row['entities']) for w in range(32) if any(int(e['uid'],16)>>16==w for e in row['entities'])},'out':str(o.out)}))
if __name__=='__main__':main()
