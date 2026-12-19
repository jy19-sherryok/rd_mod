"""Measure the project once per file ID, excluding junctions. Never edits files."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
from ctypes import wintypes as w

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT/'development/build'
STORE = BUILD/'.snapshot-store'


def windows_allocation():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    create.restype = w.HANDLE
    info = kernel.GetFileInformationByHandleEx
    info.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    info.restype = w.BOOL
    close = kernel.CloseHandle
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL

    class Standard(ctypes.Structure):
        _fields_ = [('allocated', ctypes.c_int64), ('size', ctypes.c_int64),
                    ('links', w.DWORD), ('deleted', ctypes.c_byte), ('directory', ctypes.c_byte)]

    def allocation(path, _):
        handle = create(str(path), 0, 7, None, 3, 0, None)
        if handle == w.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            result = Standard()
            if not info(handle, 1, ctypes.byref(result), ctypes.sizeof(result)):
                raise ctypes.WinError(ctypes.get_last_error())
            return result.allocated
        finally:
            close(handle)

    return allocation


def files(directory, report):
    with os.scandir(directory) as items:
        for entry in items:
            s = entry.stat(follow_symlinks=False)
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                report['links_skipped'] += 1
            elif stat.S_ISDIR(s.st_mode):
                yield from files(entry.path, report)
            elif stat.S_ISREG(s.st_mode):
                yield Path(entry.path)


def measure(verify):
    allocation = windows_allocation() if os.name == 'nt' else lambda p, s: s.st_blocks * 512
    seen = set()
    verified = {}
    report = dict(logical_bytes=0, allocated_bytes=0, paths=0, links_skipped=0)
    directory = ROOT
    if os.name == 'nt':
        directory = Path('\\\\?\\' + str(ROOT))
    for path in files(directory, report):
        s = path.lstat()
        key = s.st_dev, s.st_ino
        report['paths'] += 1
        report['logical_bytes'] += s.st_size
        if key not in seen:
            seen.add(key)
            report['allocated_bytes'] += allocation(path, s)
        if verify and path.relative_to(directory).parts[:3] == ('development', 'build', '.snapshot-store'):
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if digest != path.name.split('.')[0] or digest[:2] != path.parent.name:
                raise ValueError(f'Unexpected or damaged backup object: {path}')
            if s.st_mode & stat.S_IWRITE:
                raise ValueError(f'Writable backup object: {path}')
            verified[key] = digest
    report['unique_files'] = len(seen)
    report['allocated_GiB'] = round(report['allocated_bytes']/2**30, 3)
    if verify:
        report['objects_verified'] = len(verified)
        report['migrated_paths_verified'] = 0
        # Optional local migration inventories. Validate links without hashing
        # the same large archive hundreds of times.
        for ledger in (BUILD/'space-audit').glob('*-changed.jsonl'):
            if ledger.name not in ('cp-changed.jsonl', 'archives-changed.jsonl'):
                continue
            for row in ledger.read_text(encoding='utf8').splitlines():
                rel, expected, _ = json.loads(row)
                p = ROOT/rel
                if not p.resolve().is_relative_to(BUILD):
                    raise ValueError(f'Unexpected backup path: {p}')
                s = p.lstat()
                if verified.get((s.st_dev, s.st_ino)) != expected:
                    raise ValueError(f'Backup path no longer matches its object: {p}')
                report['migrated_paths_verified'] += 1
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Also rehash immutable objects')
    print(json.dumps(measure(parser.parse_args().verify), indent=2))
