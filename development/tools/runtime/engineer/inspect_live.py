"""Read-only positions, wreck lifecycles and native orders for clearance tests."""
import argparse,ctypes as ct,json,re,struct,subprocess,time
from ctypes import wintypes as wt
from pathlib import Path
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--samples',type=int,default=1);p.add_argument('--interval',type=float,default=1);o=p.parse_args()
    assert 1<=o.samples<=60 and .1<=o.interval<=10
    ids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I);assert len(ids)==1
    k=ct.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE
    k.ReadProcessMemory.argtypes=[wt.HANDLE,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.POINTER(ct.c_size_t)];k.CloseHandle.argtypes=[wt.HANDLE]
    h=k.OpenProcess(0x410,False,int(ids[0]));assert h
    def read(a,n):
        assert 0<n<=262144
        b=ct.create_string_buffer(n);got=ct.c_size_t()
        return b.raw if k.ReadProcessMemory(h,a,b,n,ct.byref(got)) and got.value==n else bytes(n)
    def u(a):return struct.unpack('<I',read(a,4))[0]
    result={'pid':int(ids[0]),'read_only':True,'order_tokens':{hex(x):u(u(0x203af20)+x) for x in (0x14,0x18,0x2c)},'samples':[]}
    try:
        for _ in range(o.samples):
            world=u(0x201d31c);row={'tick':u(world+0x2bc) if world else None,'entities':[]}
            for w in range(32):
                entries,n=struct.unpack('<II',read(0x2037d34+w*0x50,8))
                if not entries or not 0<n<=65536:continue
                for i in range(n):
                    at=u(entries+4*i)
                    if not at or u(at+0x20)!=(w<<16|i):continue
                    desc=u(at+0x28);count=u(at+0x30)&0x7ffffff;mods=u(at+0x34)
                    item={'uid':hex(w<<16|i),'address':hex(at),'vtable':hex(u(at)),'descriptor':read(desc+0xc,16).hex(),'flag40':read(at+0x40,1)[0],'modules':[]}
                    if mods and count<256:
                        for j in range(count):
                            mod=u(mods+8*j+4);vt=u(mod) if mod else 0
                            item['modules'].append({'vtable':hex(vt),'address':hex(mod)})
                            if vt==0x19a1184:item['position']=struct.unpack('<fff',read(mod+0x30,12))
                            if vt==0x19b5330:item['corpse']={'state':u(mod+0x10),'deadline':u(mod+0x18),'flags':read(u(mod+4)+0x18,6).hex()}
                            if vt==0x19a26b4:item['order']={'token':hex(u(mod+0x10)),'generation':u(mod+0x14),'params':read(u(mod+0x18),24).hex()}
                            if vt==0x19b2350:item['company']=hex(u(mod+0x10))
                    row['entities'].append(item)
            result['samples'].append(row)
            if len(result['samples'])<o.samples:time.sleep(o.interval)
    finally:k.CloseHandle(h);o.out.parent.mkdir(parents=True,exist_ok=True);o.out.write_text(json.dumps(result,indent=2))
    print(json.dumps({'tick':row['tick'],'entities':len(row['entities']),'corpses':sum(bool(e.get('corpse',{}).get('state')) for e in row['entities']),'out':str(o.out)}))
if __name__=='__main__':main()
