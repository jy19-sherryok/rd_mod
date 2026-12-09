"""Read-only audit of retail airport limits and AIR/NAV aircraft descriptors.

This produces evidence for an air-command extension, not an installable patch.
It never opens a process, edits an archive, or starts the game.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent/'fpv'))
from build_data import Editor, Edat, MEMBER, ROOT

EXE_SHA256 = '5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
GAME = Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
TABS = [dict(name='air', factory=7, slots=9),
        dict(name='naval', factory=12, slots=9),
        dict(name='special', factory=None, slots=0, enabled=False)]


def executable_evidence(path):
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != EXE_SHA256:
        raise ValueError(f'Unsupported executable SHA256: {digest}')
    import pefile
    pe = pefile.PE(data=payload)
    image = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    checks = []

    def expect(address, expected, meaning):
        actual = image[address-base:address-base+len(expected)]
        if actual != expected:
            raise ValueError(f'Unexpected instruction bytes at {address:#x}')
        checks.append(dict(address=hex(address), bytes=actual.hex(), meaning=meaning))

    expect(0xcc638c, bytes.fromhex('837b2009'),
           'Simulation registration path compares airport list count with 9')
    expect(0x11c515f, bytes.fromhex('83f809'),
           'Airport card builder stops assigning rows at index 9')
    expect(0xcbf9cb, bytes.fromhex('8b80f8000000'),
           'Retail category predicate reads +0xf8; runtime values differ from NDF Factory')
    for address in (0x11c8e3e, 0x11c8ef0):
        expect(address, b'\xe8'+struct.pack('<i', 0x11c5000-address-5),
               'Airport menu invokes the native aircraft-card builder')
    return dict(sha256=digest, image_base=hex(base), checks=checks)


def aircraft_evidence(path):
    archive = Edat(path)
    db = Editor(archive.get(MEMBER)).db
    banks = {'air': [], 'naval': []}
    airport_descriptors = []
    for oid in range(len(db.o)):
        cls = db.cls(oid)
        if cls == 'TModernWarfareTeamAirportModuleDescriptor':
            airport_descriptors.append(dict(object=oid, fields=db.read(oid)))
        if cls != 'TUniteAuSolDescriptor':
            continue
        row = db.read(oid)
        factory = row.get('Factory')
        modules = dict(row.get('Modules', []))
        if factory not in (7, 12) or 'AttacheAeroport' not in modules:
            continue
        bank = 'air' if factory == 7 else 'naval'
        banks[bank].append(dict(object=oid, factory=factory,
                               country=row.get('MotherCountry'),
                               name_token=row.get('NameInMenuToken'),
                               debug_name=row.get('ClassNameForDebug'),
                               airport_module=modules['AttacheAeroport']))
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                member=MEMBER, airport_descriptors=airport_descriptors,
                counts={name: len(rows) for name, rows in banks.items()},
                aircraft_descriptors=banks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, default=GAME/'WarGame3.exe')
    parser.add_argument('--ndf', type=Path,
                        default=GAME/'mods/ztz85iia_model_probe/131544/NDF_Win.dat')
    parser.add_argument('--out', type=Path,
                        default=ROOT/'development/build/air-command/audit.json')
    args = parser.parse_args()
    try:
        report = dict(status='read_only_static_audit', target_tabs=TABS,
                      routing='Factory 7/12 with AttacheAeroport -> air/naval',
                      executable=executable_evidence(args.exe),
                      data=aircraft_evidence(args.ndf))
    except ValueError as error:
        parser.error(str(error))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(report=str(args.out), status=report['status'],
                          aircraft_descriptors=report['data']['counts'],
                          checked_instructions=len(report['executable']['checks'])),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
