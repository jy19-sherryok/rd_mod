"""Bounded thread-context snapshot for the one local WarGame3 process.

Briefly suspends each thread individually to obtain a consistent x86 context,
always resumes in finally. Never changes context, code, registers or game data.
"""
import ctypes as c
from ctypes import wintypes as w
import json
from pathlib import Path
import re
import struct
import subprocess
import argparse

parser=argparse.ArgumentParser()
parser.add_argument('--stack-bytes',type=int,default=1024)
parser.add_argument('--out',type=Path)
args=parser.parse_args()
assert 1024<=args.stack_bytes<=65536

k=c.WinDLL('kernel32',use_last_error=True)
class Entry(c.Structure):
    _fields_=[('size',w.DWORD),('usage',w.DWORD),('tid',w.DWORD),('pid',w.DWORD),
              ('base_priority',w.LONG),('delta_priority',w.LONG),('flags',w.DWORD)]
k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];k.CreateToolhelp32Snapshot.restype=w.HANDLE
k.Thread32First.argtypes=[w.HANDLE,c.POINTER(Entry)];k.Thread32Next.argtypes=k.Thread32First.argtypes
k.OpenThread.argtypes=[w.DWORD,w.BOOL,w.DWORD];k.OpenThread.restype=w.HANDLE
k.SuspendThread.argtypes=[w.HANDLE];k.SuspendThread.restype=w.DWORD
k.ResumeThread.argtypes=[w.HANDLE];k.ResumeThread.restype=w.DWORD
k.Wow64GetThreadContext.argtypes=[w.HANDLE,c.c_void_p]
k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];k.OpenProcess.restype=w.HANDLE
k.ReadProcessMemory.argtypes=[w.HANDLE,c.c_void_p,c.c_void_p,c.c_size_t,c.POINTER(c.c_size_t)]
k.CloseHandle.argtypes=[w.HANDLE]
pids=re.findall(rb'"WarGame3.exe","(\d+)"',subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV','/NH']),re.I)
assert len(pids)==1
pid=int(pids[0]); process=k.OpenProcess(0x410,False,pid)
assert process
def read(address,length):
    data=b''
    while len(data)<length:
        pos=address+len(data); size=min(length-len(data),4096-pos%4096)
        buf=c.create_string_buffer(size);got=c.c_size_t()
        ok=k.ReadProcessMemory(process,pos,buf,size,c.byref(got))
        data+=buf.raw[:got.value]
        if not ok or got.value<size:break
    return data
snapshot=k.CreateToolhelp32Snapshot(4,0)
rows=[]
blocks={}
try:
    entry=Entry();entry.size=c.sizeof(entry)
    ok=k.Thread32First(snapshot,c.byref(entry))
    while ok:
        if entry.pid==pid and len(rows)<256:
            thread=k.OpenThread(0x4a,False,entry.tid)
            if thread:
                suspended=False
                try:
                    if k.SuspendThread(thread)!=0xffffffff:
                        suspended=True
                        context=c.create_string_buffer(716)
                        struct.pack_into('<I',context,0,0x10007)
                        if k.Wow64GetThreadContext(thread,context):
                            data=context.raw
                            ebp,eip,esp=[struct.unpack_from('<I',data,o)[0] for o in (180,184,196)]
                            rows.append({'tid':entry.tid,'eip':hex(eip),'esp':hex(esp),'ebp':hex(ebp),
                                         'registers':data[156:204].hex(),'stack':read(esp,args.stack_bytes).hex()})
                            if 0x400000 <= eip < 0x2250000:
                                stack=bytes.fromhex(rows[-1]['stack'])
                                pointers=list(struct.unpack_from('<6I',data,156))
                                pointers += [v[0] for v in struct.iter_unpack('<I',stack[:128])]
                                for pointer in pointers:
                                    if pointer>=0x10000000 and pointer%4==0:
                                        block=read(pointer,384)
                                        if block: blocks[hex(pointer)]=block.hex()
                finally:
                    if suspended:k.ResumeThread(thread)
                    k.CloseHandle(thread)
        ok=k.Thread32Next(snapshot,c.byref(entry))
finally:
    for depth in range(2):
        candidates=[]
        for address,encoded in list(blocks.items()):
            block=bytes.fromhex(encoded)
            for value, in struct.iter_unpack('<I',block[:128]):
                if 0x10000000<=value<0xe0000000 and value%4==0 and hex(value) not in blocks:
                    candidates.append(value)
        for pointer in candidates[:80]:
            block=read(pointer,384)
            if block: blocks[hex(pointer)]=block.hex()
    k.CloseHandle(snapshot);k.CloseHandle(process)
out=args.out or Path(__file__).resolve().parents[3]/'build/fpv/threads.json'
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps({'pid':pid,'threads':rows,'blocks':blocks},indent=2))
print(json.dumps({'pid':pid,'threads':len(rows),'active_game_threads':[{'tid':r['tid'],'eip':r['eip']} for r in rows if 0x400000<=int(r['eip'],16)<0x2250000]},indent=2))
