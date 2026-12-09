"""Bounded read-only cooldown validation; never injects input or writes memory."""
import ctypes as ct
from ctypes import wintypes as wt
import json,re,subprocess,time,argparse
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--button',type=lambda x:int(x,0),required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
k=ct.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE
k.ReadProcessMemory.argtypes=[wt.HANDLE,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.POINTER(ct.c_size_t)]
k.CloseHandle.argtypes=[wt.HANDLE]
ids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I)
assert len(ids)==1
h=k.OpenProcess(0x410,False,int(ids[0]));assert h

def read(addr,n=4):
    buf=ct.create_string_buffer(n);got=ct.c_size_t()
    assert k.ReadProcessMemory(h,addr,buf,n,ct.byref(got)) and got.value==n
    return int.from_bytes(buf.raw,'little')
try:
    assert read(a.button)==0x19fa75c
    log=Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/patcher.log').read_text(errors='replace')
    fired=re.findall(r'entity=([0-9a-f]+) tick=(\d+) result=12 remaining=(\d+)',log)
    assert fired
    entity,birth,remaining=fired[-1];birth=int(birth)
    world=read(0x201D31C);assert world
    samples=[];deadline=time.monotonic()+7
    while time.monotonic()<deadline:
        row={'tick':read(world+0x2bc),'enabled':read(a.button+0xb1,1)}
        assert row['enabled'] in (0,1)
        if not samples or row!=samples[-1]:samples.append(row)
        time.sleep(0.02)
    result=dict(read_only=True,entity=entity,fired_tick=birth,remaining=int(remaining),samples=samples)
    disabled=[r for r in samples if not r['enabled']]
    enabled=[r for r in samples if r['enabled']]
    # Simulation and HUD are different threads: it may still be disabled early
    # within the boundary tick while the next status query is being published.
    result['passed']=bool(disabled and enabled and all(r['tick']<=birth+26 for r in disabled) and all(r['tick']>=birth+25 for r in enabled) and enabled[0]['tick']<=birth+26)
    a.out.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
    assert result['passed']
finally:k.CloseHandle(h)
