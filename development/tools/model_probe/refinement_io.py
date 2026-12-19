"""Local archive editing and checkpointed installation for model refinement."""
import hashlib
import json
import os
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GAME = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon')
ACTIVE = GAME / 'mods/ztz85iia_model_probe'
STAGE = ROOT / 'development/build/modeling/refinement'
STAGE.mkdir(parents=True, exist_ok=True)
os.environ['WGRD_GAME_DIR'] = str(ROOT / 'development/build/source-game')
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, pack_ndf, replace_sections
from reader import DB
sys.path.insert(0, str(ROOT / 'development/tools/runtime'))
from snapshot_store import snapshot, stage_copy

MEMBER = r'pc\ndf\patchable\gfx\everything.ndfbin'


def database(data):
    raw, sections = unpack_ndf(data)
    return DB({n: bytes(raw[o:o+s]) for n, (o, s) in sections.items()})


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(label, files):
    import subprocess
    processes = subprocess.check_output(['tasklist', '/FI', 'IMAGENAME eq WarGame3.exe', '/FO', 'CSV'], text=True)
    if 'wargame3.exe' in processes.lower():
        raise RuntimeError('Close the game before installing resources')
    folder = STAGE / label
    suffix = 1
    while folder.exists():
        suffix += 1
        folder = STAGE / f'{label}-{suffix}'
    folder.mkdir()
    profile = ROOT / 'controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml'
    registration = ET.parse(profile)
    mapping = {ACTIVE / rel: source for rel, source in files.items()}
    for rel, source in files.items():
        key = 'mods/ztz85iia_model_probe/' + rel
        element = registration.getroot().find(f"check[@path='{key}']")
        if element is None:
            element = ET.SubElement(registration.getroot(), 'check', path=key)
        element.set('sha256', digest(source))
    new_profile = folder / 'model-loader.xml'
    registration.write(new_profile, encoding='utf-8', xml_declaration=True)
    mapping[profile] = new_profile
    backups = {}
    for i, target in enumerate(mapping):
        backup = folder / f'before-{i}-{target.name}'
        if backup.exists():
            raise FileExistsError(backup)
        if target.exists():
            snapshot(target, backup, store=ROOT / 'development/build/.snapshot-store')
            backups[target] = backup
    replaced = []
    try:
        for target, source in mapping.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.refinement-stage')
            stage_copy(source, temporary)
            assert digest(temporary) == digest(source)
            os.replace(temporary, target)
            replaced.append(target)
        assert all(digest(target) == digest(source) for target, source in mapping.items())
    except BaseException:
        for target in reversed(replaced):
            if target in backups:
                stage_copy(backups[target], target)
            else:
                target.unlink()
        raise
    (folder / 'installed.json').write_text(json.dumps({str(t): {'sha256': digest(t), 'backup': str(backups.get(t, ''))} for t in mapping}, indent=2), encoding='utf8')


def replace_fields(data, changes, strings=()):
    """Replace encoded fields, optionally extending strings without shifting old ids."""
    raw, sections = unpack_ndf(data)
    db = database(data)
    strg = raw[sections['STRG'][0]:sum(sections['STRG'])]
    for value in strings:
        encoded = value.encode('utf8')
        strg += struct.pack('<I', len(encoded)) + encoded
    objects = list(db.o)
    for oid, fields in changes.items():
        spans = {}
        db.decode(oid, spans)
        value = bytearray(objects[oid])
        for field, encoded in sorted(fields.items(), key=lambda p: spans[p[0]][0], reverse=True):
            start, end = spans[field]
            value[start:end] = encoded
        objects[oid] = bytes(value)
    separator = b'\xab' * 4
    return pack_ndf(replace_sections(raw, sections, {'STRG': strg, 'OBJE': separator.join(objects) + separator}))


def encoded_field(db, oid, field):
    spans = {}
    db.decode(oid, spans)
    start, end = spans[field]
    return db.o[oid][start:end]
