"""Bounded, read-only snapshots of the local game process for ABI investigation.

No injection, hooks, memory writes, background loop, or UI input.
"""
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import re
import struct
import subprocess
import time


class MBI(ct.Structure):
    _fields_ = [('BaseAddress', ct.c_void_p), ('AllocationBase', ct.c_void_p),
                ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD),
                ('RegionSize', ct.c_size_t), ('State', wt.DWORD),
                ('Protect', wt.DWORD), ('Type', wt.DWORD)]


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--find-vtable', type=lambda s: int(s, 0), action='append', default=[])
    args.add_argument('--dump', type=lambda s: int(s, 0), action='append', default=[])
    args.add_argument('--unit-modules', type=lambda s: int(s, 0), action='append', default=[],
                      help='Read a known native unit and its bounded module array')
    args.add_argument('--entity-modules', type=lambda s: int(s, 0), action='append', default=[],
                      help='Resolve a known simulation UID, then read its unit/company modules')
    args.add_argument('--size', type=int, default=256)
    args.add_argument('--limit-mb', type=int, default=1024)
    args.add_argument('--memory-type', choices=('private', 'mapped', 'both'), default='private')
    args.add_argument('--out', type=Path, required=True)
    opt = args.parse_args()
    if not 1 <= opt.size <= 4096 or not 1 <= opt.limit_mb <= 2048:
        raise ValueError('Snapshot bounds exceeded')
    output = subprocess.check_output(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'])
    pids = re.findall(rb'"WarGame3.exe","(\d+)"', output, re.I)
    if len(pids) != 1:
        raise RuntimeError('Expected one running game')
    kernel = ct.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.ReadProcessMemory.argtypes = [wt.HANDLE, ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.POINTER(ct.c_size_t)]
    kernel.VirtualQueryEx.argtypes = [wt.HANDLE, ct.c_void_p, ct.POINTER(MBI), ct.c_size_t]
    kernel.VirtualQueryEx.restype = ct.c_size_t
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    handle = kernel.OpenProcess(0x410, False, int(pids[0]))
    if not handle:
        raise ct.WinError(ct.get_last_error())

    def read(address, size):
        buf = ct.create_string_buffer(size)
        count = ct.c_size_t()
        if not kernel.ReadProcessMemory(handle, address, buf, size, ct.byref(count)):
            return b''
        return buf.raw[:count.value]

    start = time.monotonic()
    result = dict(pid=int(pids[0]), read_only=True, matches=[], dumps=[], scanned_bytes=0)
    try:
        world_pointer=read(0x201d31c,4)
        if len(world_pointer)==4:
            world=struct.unpack('<I',world_pointer)[0]
            tick=read(world+0x2bc,4) if world else b''
            if len(tick)==4:
                result['simulation_tick']=struct.unpack('<I',tick)[0]
        for address in opt.dump:
            result['dumps'].append(dict(address=hex(address), data=read(address, opt.size).hex()))
        result['units'] = []
        result['other_entities'] = []
        result['missing_entities'] = []
        addresses=list(opt.unit_modules)
        resolved=set()
        for entity in opt.entity_modules:
            if not 0<=entity<0x100000000: raise ValueError('Invalid UID')
            world,index=entity>>16,entity&0xffff
            if world>31: raise ValueError('World snapshot bound exceeded')
            table=read(0x2037d34+world*0x50,8)
            if len(table)!=8: raise ValueError('Unreadable world table')
            pointer,count=struct.unpack('<II',table)
            if not pointer or index>=count: raise ValueError('UID outside world table')
            entry=read(pointer+index*4,4)
            if len(entry)!=4: raise ValueError('Unreadable UID entry')
            address=struct.unpack('<I',entry)[0]
            header=read(address,0x28)
            if len(header)!=0x28 or struct.unpack_from('<I',header,0x20)[0]!=entity:
                # A consumed FPV/purchase ghost may disappear between samples.
                # Preserve other requested entities and report the tombstone;
                # never follow the stale/reused pointer into module inspection.
                result['missing_entities'].append(dict(uid=hex(entity), reason='UID identity mismatch'))
                continue
            addresses.append(address);resolved.add(address)
        for address in dict.fromkeys(addresses):
            header = read(address, 0x38)
            allowed=(0x199440c,0x199d9a8,0x19a94e4) if address in resolved else (0x199440c,)
            if address in resolved and len(header)==0x38 and struct.unpack_from('<I',header)[0] not in allowed:
                # Native Fire Pos creates a non-unit target proxy. Retain a
                # bounded raw record, without interpreting its module layout.
                result['other_entities'].append(dict(address=hex(address),data=read(address,opt.size).hex()))
                continue
            if len(header) != 0x38 or struct.unpack_from('<I', header)[0] not in allowed:
                raise ValueError('Expected a known gameplay unit/company')
            n, pointer = struct.unpack_from('<II', header, 0x30)
            n &= 0x7ffffff
            if n > 128: raise ValueError('Module snapshot bound exceeded')
            array = read(pointer, n*8)
            if len(array) != n*8: raise ValueError('Unreadable module array')
            modules = []
            for i in range(n):
                key, module = struct.unpack_from('<II', array, i*8)
                data=read(module,opt.size)
                record=dict(key=key,address=hex(module),data=data.hex())
                # StateEngine +18 is its optional current state custom-data
                # pointer (B656F0). Inspect at most one small, RTTI-backed
                # object; do not recursively follow arbitrary heap pointers.
                if key==38 and len(data)>=0x1c and struct.unpack_from('<I',data)[0]==0x19a26b4:
                    custom=struct.unpack_from('<I',data,0x18)[0]
                    body=read(custom,min(opt.size,256)) if custom>=0x10000 else b''
                    if len(body)>=4:
                        record['current_state_data']=dict(address=hex(custom),data=body.hex())
                    if len(data)>=0x44:
                        stack,count=struct.unpack_from('<II',data,0x3c)
                        if stack and 0<count<=32:
                            pointers=read(stack,count*4)
                            if len(pointers)==count*4:
                                children=[]
                                ids_pointer=struct.unpack_from('<I',data,0x28)[0]
                                ids=read(ids_pointer,count*2)
                                if len(ids)==count*2:
                                    record['state_ids']=list(struct.unpack('<'+'H'*count,ids))
                                for index,child in enumerate(struct.unpack('<'+'I'*count,pointers)):
                                    body=read(child,128) if child>=0x10000 else b''
                                    if len(body)>=4:
                                        children.append(dict(index=index,address=hex(child),data=body.hex()))
                                record['state_stack']=children
                modules.append(record)
            result['units'].append(dict(address=hex(address),header=header.hex(),modules=modules))
        if opt.find_vtable:
            patterns = [(value, struct.pack('<I', value)) for value in opt.find_vtable]
            address = 0x10000
            while address < 0x100000000:
                info = MBI()
                if not kernel.VirtualQueryEx(handle, address, ct.byref(info), ct.sizeof(info)):
                    break
                address = int(info.BaseAddress or 0) + info.RegionSize
                kinds = {'private': (0x20000,), 'mapped': (0x40000,), 'both': (0x20000, 0x40000)}
                if info.State != 0x1000 or info.Type not in kinds[opt.memory_type] or info.Protect & 0x101:
                    continue
                if info.Protect & 0xff not in (0x04, 0x08, 0x40, 0x80):
                    continue
                for offset in range(0, info.RegionSize, 4 * 1024 * 1024):
                    size = min(4 * 1024 * 1024, info.RegionSize - offset)
                    if result['scanned_bytes'] + size > opt.limit_mb * 1024 * 1024:
                        result['truncated'] = True
                        break
                    origin = int(info.BaseAddress or 0) + offset
                    data = read(origin, size)
                    result['scanned_bytes'] += len(data)
                    for value, pattern in patterns:
                        for match in re.finditer(re.escape(pattern), data):
                            at = origin + match.start()
                            if at % 4:
                                continue
                            result['matches'].append(dict(address=hex(at), vtable=hex(value),
                                                          data=read(at, opt.size).hex()))
                            if len(result['matches']) >= 4096:
                                result['truncated'] = True
                                break
                    if result.get('truncated'):
                        break
                if result.get('truncated'):
                    break
    finally:
        kernel.CloseHandle(handle)
    result['seconds'] = time.monotonic() - start
    opt.out.parent.mkdir(parents=True, exist_ok=True)
    opt.out.write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('matches', 'dumps', 'units', 'other_entities')}))
    print('matches', len(result['matches']), '; saved', opt.out)


if __name__ == '__main__':
    main()
