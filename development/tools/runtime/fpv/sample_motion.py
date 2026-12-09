"""Bounded read-only motion sampling from an inspect_live.py unit snapshot."""
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import struct
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not 0 < args.seconds <= 30:
        raise ValueError('Sampling duration must be in (0, 30] seconds')
    snapshot = json.loads(args.snapshot.read_text())
    kernel = ct.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.ReadProcessMemory.argtypes = [wt.HANDLE, ct.c_void_p, ct.c_void_p,
                                       ct.c_size_t, ct.POINTER(ct.c_size_t)]
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    handle = kernel.OpenProcess(0x410, False, snapshot['pid'])
    if not handle:
        raise ct.WinError(ct.get_last_error())

    def read(address, size):
        buf = ct.create_string_buffer(size)
        got = ct.c_size_t()
        return (buf.raw if kernel.ReadProcessMemory(handle, address, buf, size, ct.byref(got))
                and got.value == size else b'')

    tracks = []
    for unit in snapshot['units']:
        uid = struct.unpack_from('<I', bytes.fromhex(unit['header']), 0x20)[0]
        for module in unit['modules']:
            if module['data'].startswith('84119a01'):
                tracks.append((uid, int(unit['address'], 16), int(module['address'], 16)))
    samples = []
    started = time.monotonic()
    try:
        while time.monotonic() - started < args.seconds:
            row = {'seconds': time.monotonic()-started, 'units': []}
            world_data = read(0x201d31c, 4)
            tick = read(struct.unpack('<I', world_data)[0]+0x2bc, 4) if world_data else b''
            row['tick'] = struct.unpack('<I', tick)[0] if tick else None
            for uid, unit, position in tracks:
                table = read(0x2037d34+(uid >> 16)*0x50, 8)
                if not table:
                    continue
                entries, count = struct.unpack('<II', table)
                if not entries or (uid & 0xffff) >= count:
                    continue
                current = read(entries+(uid & 0xffff)*4, 4)
                if not current or struct.unpack('<I', current)[0] != unit:
                    continue
                identity = read(unit+0x20, 4)
                if not identity or struct.unpack('<I', identity)[0] != uid:
                    continue
                pose = read(position, 0x84)
                if (len(pose) != 0x84 or struct.unpack_from('<I', pose)[0] != 0x19a1184
                        or struct.unpack_from('<I', pose, 8)[0] != uid):
                    continue
                writer = struct.unpack_from('<I', pose, 0x80)[0]
                published = read(writer+0xf0, 12) if writer else b''
                row['units'].append({'uid': uid, 'xyz': struct.unpack_from('<3f', pose, 0x30),
                    'velocity': struct.unpack_from('<3f', pose, 0x3c),
                    'agl': struct.unpack_from('<f', pose, 0x7c)[0],
                    'published': struct.unpack('<3f', published) if published else None})
            samples.append(row)
            time.sleep(.05)
    finally:
        kernel.CloseHandle(handle)
    args.out.write_text(json.dumps({'pid': snapshot['pid'], 'read_only': True,
                                   'samples': samples}, indent=2))
    print(f'Saved {len(samples)} bounded read-only samples to {args.out}')


if __name__ == '__main__':
    main()
