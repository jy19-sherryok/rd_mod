"""Content-addressed, read-only backups. Never link a live file to the store."""
import errno
import hashlib
import os
from pathlib import Path
import shutil
import stat
import tempfile


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def identity(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
        raise ValueError(f'Not a regular file: {path}')
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def _directory(path):
    path.mkdir(exist_ok=True)
    s = path.lstat()
    if not stat.S_ISDIR(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
        raise ValueError(f'Invalid store directory: {path}')


def _object(source, root, key, shard, verified):
    if len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('Invalid SHA-256')
    directory = root / key[:2]
    _directory(root)
    _directory(directory)
    obj = directory / (key if not shard else f'{key}.{shard}')
    if not os.path.lexists(obj):
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
            tmp = Path(output.name)
            try:
                with source.open('rb') as f:
                    shutil.copyfileobj(f, output, 2**20)
                output.flush()
                os.fsync(output.fileno())
            except BaseException:
                output.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            if sha256(tmp) != key:
                raise RuntimeError(f'Snapshot changed during copy: {source}')
            try:
                os.link(tmp, obj)
            except FileExistsError:
                pass
            else:
                verified[obj] = identity(obj)
        finally:
            tmp.unlink(missing_ok=True)
    state = identity(obj)
    if verified.get(obj) != state:
        if sha256(obj) != key or state != identity(obj):
            raise RuntimeError(f'Damaged backup object: {obj}')
        verified[obj] = state
    if obj.stat().st_mode & stat.S_IWRITE:
        obj.chmod(stat.S_IREAD)
    return obj


def link_backup(source, dest, root, key, verified):
    """Create an exclusive new snapshot path. NTFS has a per-file link limit."""
    shard = 0
    while True:
        obj = _object(source, root, key, shard, verified)
        if obj.stat().st_nlink < 1000:
            try:
                os.link(obj, dest)
                return obj
            except OSError as e:
                if e.errno != errno.EMLINK and getattr(e, 'winerror', None) != 1142:
                    raise
        shard += 1


def snapshot(source, dest, *, store=None):
    # <build>/<layer>/checkpoints/<stamp>/<file>; keep old transaction paths valid.
    if store is not None:
        root = Path(store)
    elif dest.parent.parent.name != 'checkpoints':
        # Standalone fixtures and legacy callers do not have a shared build root.
        root = dest.parent / '.snapshot-store'
    else:
        root = dest.parents[3] / '.snapshot-store'
    state = identity(source)
    key = sha256(source)
    link_backup(source, dest, root, key, {})
    if state != identity(source):
        raise RuntimeError(f'Source changed during snapshot: {source}')
    return key


def stage_copy(source, target):
    """Materialize a writable copy even when restoring an immutable checkpoint."""
    if os.path.lexists(target):
        identity(target)
        if target.stat().st_nlink != 1:
            raise RuntimeError(f'Shared staging file: {target}')
    shutil.copy2(source, target)
    target.chmod(target.stat().st_mode | stat.S_IWRITE)
