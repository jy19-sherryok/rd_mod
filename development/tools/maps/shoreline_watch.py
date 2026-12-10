"""Bounded read-only position sampling for native map reinforcement tests."""
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import re
import struct
import subprocess
import time


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds', type=float, default=20)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    assert 0 < a.seconds <= 30
    processes = subprocess.check_output(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV', '/NH'])
    pids = re.findall(rb'"WarGame3.exe","(\d+)"', processes, re.I)
    assert len(pids) == 1
    k = ct.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k.OpenProcess.restype = wt.HANDLE
    k.ReadProcessMemory.argtypes = [wt.HANDLE, ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.POINTER(ct.c_size_t)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    h = k.OpenProcess(0x410, False, int(pids[0]))
    if not h:
        raise ct.WinError(ct.get_last_error())

    def read(at, size):
        b = ct.create_string_buffer(size)
        got = ct.c_size_t()
        return b.raw if k.ReadProcessMemory(h, at, b, size, ct.byref(got)) and got.value == size else b''

    rows = []
    start = time.monotonic()
    try:
        while time.monotonic() - start < a.seconds:
            # World 0 is the native gameplay entity registry. Validate UID and
            # vtable before interpreting its bounded module array.
            table = read(0x2037d34, 8)
            if len(table) != 8:
                break
            pointer, count = struct.unpack('<II', table)
            assert count <= 4096
            entries = read(pointer, count*4)
            assert len(entries) == count*4
            units = []
            for uid, at in enumerate(struct.unpack('<'+'I'*count, entries)):
                head = read(at, 0x38) if at else b''
                if len(head) != 0x38 or struct.unpack_from('<I', head)[0] != 0x199440c:
                    continue
                if struct.unpack_from('<I', head, 0x20)[0] != uid:
                    continue
                n, modules = struct.unpack_from('<II', head, 0x30)
                n &= 0x7ffffff
                assert n <= 128
                body = read(modules, n*8)
                if len(body) != n*8:
                    continue
                record = {'uid': uid, 'address': hex(at)}
                for _, module in struct.iter_unpack('<II', body):
                    vt = read(module, 4)
                    if vt == struct.pack('<I', 0x19a1184):
                        pose = read(module+0x30, 24)
                        if len(pose) == 24:
                            record['xyz'] = struct.unpack_from('<3f', pose)
                            record['velocity'] = struct.unpack_from('<3f', pose, 12)
                    elif vt == struct.pack('<I', 0x19b5b08):
                        hp = read(module+0x194, 12)
                        if len(hp) == 12:
                            record['maximum'], _, record['received'] = struct.unpack('<3f', hp)
                units.append(record)
            rows.append({'seconds': time.monotonic()-start, 'units': units})
            time.sleep(.2)
    finally:
        k.CloseHandle(h)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({'pid': int(pids[0]), 'read_only': True, 'samples': rows}, indent=2))
    tracks = {}
    for row in rows:
        for u in row['units']:
            if 'xyz' in u:
                tracks.setdefault(u['uid'], []).append(u)
    print(json.dumps({'samples': len(rows), 'ships': [
        {'uid': uid, 'first': t[0], 'last': t[-1]}
        for uid, t in tracks.items() if t[0].get('maximum', 0) >= 100]}))


if __name__ == '__main__':
    main()
