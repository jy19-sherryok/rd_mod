"""Read-only retail weapon/target type audit; no process access or installation.

Run from the repository root. Raw game data and disassembly stay in ignored build/.
The NDF reader validates the retail archive hash before any inspection.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
EXE_HASH = '5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
GAME = Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon')
OUT = ROOT / 'development/build/weapon-target-research'
RANGES = {
    'ammo-registration': (0xc2f6f0, 0xc2fe4a),
    'range-max-switch': (0xc2ba70, 0xc2baa5),
    'range-min-switch': (0xc2bb60, 0xc2bb96),
    'projectile-type-dispatch': (0xc2bbb0, 0xc2be4c),
    'target-eligibility': (0xda2c70, 0xda2f6d),
    'position-target-class': (0xda5b90, 0xda5d00),
    'target-snapshot': (0xb54a60, 0xb54c36),
    'ground-target-eligibility': (0xc2ade0, 0xc2ae43),
    'target-manager-update': (0xd81870, 0xd818e0),
    'target-search': (0xd87cf0, 0xd87e76),
    'guided-target-refresh': (0xcef6b0, 0xcef8e0),
    'radar-emitter': (0xdb0610, 0xdb0713),
    'target-class-from-flags': (0xb9d2c0, 0xb9d364),
    'position-class-refresh': (0xb54ea0, 0xb54f19),
    'reflex-fire-gate': (0xd79bb0, 0xd79cf4),
    'guided-module-registration': (0xce4e20, 0xce4ea6),
    'role-registration': (0xb947b0, 0xb94a10),
    'damage-record': (0xcfa120, 0xcfa30a),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, default=GAME / 'WarGame3.exe')
    parser.add_argument('--source-game', type=Path,
                        default=ROOT / 'development/build/source-game')
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()
    os.environ['WGRD_GAME_DIR'] = str(args.source_game.resolve())
    sys.path.insert(0, str(ROOT / 'development/tools/audit'))
    from reader import db, source
    import capstone
    import pefile

    payload = args.exe.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != EXE_HASH:
        raise ValueError(f'Unsupported executable: {digest}')
    pe = pefile.PE(data=payload)
    image = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    args.out.mkdir(parents=True, exist_ok=True)

    def body(oid):
        if db.cls(oid) == 'TModuleSelector':
            return db.read(oid).get('Default', {}).get('ref')
        return oid

    def object_row(oid):
        return dict(id=oid, cls=db.cls(oid), fields=db.read(oid))

    # Optional labels from the previously generated retail audit, never mutated.
    names, unit_names = {}, {}
    labels = ROOT / 'development/build/audit-131544/RedDragon_131544.sqlite'
    if labels.exists():
        with sqlite3.connect(labels.as_uri() + '?mode=ro', uri=True) as sql:
            names = dict(sql.execute('select ammo_id,name_en from ammo'))
            unit_names = dict(sql.execute('select unit_id,name_en from units'))

    classes = Counter(db.cls(i) for i in range(len(db.o)))
    ammo, missiles, roles, scanners = [], {}, defaultdict(list), []
    for oid in range(len(db.o)):
        cls = db.cls(oid)
        if cls == 'TAmmunition':
            row = object_row(oid)
            row['name'] = names.get(oid)
            ammo.append(row)
            mid = row['fields'].get('MissileDescriptor', {}).get('ref')
            if mid is not None and mid not in missiles:
                missile = object_row(mid)
                missile['modules'] = {}
                for slot, link in missile['fields'].get('Modules', []):
                    if slot not in ('TypeUnit', 'Flags', 'Position', 'GuidedMissile',
                                    'MouvementHandler', 'Damage'):
                        continue
                    rid = link['ref']
                    entry = object_row(rid)
                    default = body(rid)
                    if default is not None and default != rid:
                        entry['default'] = object_row(default)
                    missile['modules'][slot] = entry
                missiles[mid] = missile
        if cls not in ('TUniteAuSolDescriptor', 'TUniteDescriptor'):
            continue
        row = db.read(oid)
        if 'Factory' not in row:
            continue
        modules = dict(row.get('Modules', []))
        tid = body(modules['TypeUnit']['ref']) if 'TypeUnit' in modules else None
        if tid is not None:
            role = db.read(tid)
            roles[str(role.get('TypeUnitValue', '<omitted>'))].append(dict(
                unit=oid, name=unit_names.get(oid), module=tid,
                hint=role.get('TypeUnitHintToken'),
                debug=row.get('ClassNameForDebug')))
        if 'ScannerConfiguration' in modules:
            sid = body(modules['ScannerConfiguration']['ref'])
            if sid is not None:
                scanners.append(dict(unit=oid, name=unit_names.get(oid),
                                     scanner=object_row(sid)))

    # Exact instructions, not only string matches, tie fields to native behavior.
    checks = []

    def expect(address, hex_bytes, meaning):
        expected = bytes.fromhex(hex_bytes)
        actual = image[address-base:address-base+len(expected)]
        if actual != expected:
            raise ValueError(f'Unexpected instruction bytes at {address:#x}')
        checks.append(dict(address=hex(address), bytes=actual.hex(), meaning=meaning))

    expect(0xc2f8b6, '6884000000', 'PorteeMaximaleProjectile field offset +84')
    expect(0xc2fe1d, '6808010000', 'TAmmunition.Guidance field offset +108')
    expect(0xc2ba8d, 'd98184000000', 'Projectile range selector reads +84')
    expect(0xda2cfa, '2500000002', 'Target eligibility requires flags word1 bit25 = flag57')
    expect(0xda2d44, '83bb0801000002', 'Anti-radar target eligibility branch Guidance == 2')
    expect(0xda2dd9, '83b80801000001', 'Anti-radar target must have enabled Guidance == 1 weapon')
    expect(0xb9d32b, '2500200000', 'Target classifier reads flags word3 bit13 = flag109')
    expect(0xb9d33a, 'b806000000', 'Flag109 maps to projectile target class6')
    expect(0xc2bc03, '83b8ec00000005', 'ProjectileType dispatch has compiled 0..5 range')
    expect(0xcef6ef, '837e2002', 'Guided missile instance anti-radar mode2 branch')
    expect(0xcef6ff, 'e80c0f0c00', 'Anti-radar in-flight refresh calls radar-emitter predicate')

    mismatch = []
    for entry in ammo:
        fields = entry['fields']
        mid = fields.get('MissileDescriptor', {}).get('ref')
        if mid is None:
            continue
        guidance = missiles[mid]['modules']['GuidedMissile']['fields'].get('Guidance', 0)
        if guidance != fields.get('Guidance', 0):
            mismatch.append(entry['id'])
    if mismatch:
        raise ValueError(f'Retail ammo/module guidance mismatch: {mismatch}')

    # This is a measured correlation, not a claim that these fields alone are a
    # sufficient recipe for every new interception target.
    interception_groups = Counter()
    for missile in missiles.values():
        modules = missile['modules']
        flags = modules['Flags']['fields'].get('InitialFlagSet', [])
        interception_groups[(57 in flags, 109 in flags,
                             modules['Position']['fields'].get('InGeoDb', False),
                             'Damage' in modules)] += 1

    dis = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    evidence = {}
    for name, (start, end) in RANGES.items():
        lines = [f'{i.address:08x} {i.bytes.hex():24s} {i.mnemonic:9s} {i.op_str}'
                 for i in dis.disasm(image[start-base:end-base], start)]
        (args.out / (name + '.asm')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
        evidence[name] = [hex(start), hex(end)]

    # Decode the simple registration pattern: offset, zero, property-name, call.
    registration = []
    insns = list(dis.disasm(image[0xc2f6f0-base:0xc2fe4a-base], 0xc2f6f0))
    for index, insn in enumerate(insns):
        if index < 2 or insn.mnemonic != 'push' or not insn.op_str.startswith('0x19'):
            continue
        previous, zero = insns[index-2:index]
        if previous.mnemonic != 'push' or zero.mnemonic != 'push' or zero.op_str != '0':
            continue
        address = int(insn.op_str, 16)
        name = image[address-base:address-base+100].split(b'\0')[0].decode('ascii', errors='replace')
        try:
            offset = int(previous.op_str, 0)
        except ValueError:
            continue
        registration.append(dict(name=name, offset=hex(offset), address=hex(insn.address)))

    rtti = []
    selected = re.compile(r'^\.\?AV(?:TAmmunition|TModuleGuidedMissile(?:Descriptor|Instance)|'
                          r'TMouvementHandler_GuidedMissile(?:Descriptor)?|'
                          r'TTypeUnitModule(?:Descriptor)?|TTargetManagerModule(?:Descriptor)?)@')
    for match in re.finditer(rb'\.\?A[UV][^\x00]{1,250}\x00', image):
        name = match.group()[:-1].decode('ascii', errors='replace')
        if not selected.search(name):
            continue
        td = base + match.start() - 8
        vtables = []
        for ref in re.finditer(re.escape(struct.pack('<I', td)), image):
            col = ref.start() - 12
            if col < 0:
                continue
            fields = struct.unpack_from('<5I', image, col)
            if fields[0] == 0 and fields[3] == td:
                vtables.extend(hex(base + m.start() + 4) for m in re.finditer(
                    re.escape(struct.pack('<I', base + col)), image))
        rtti.append(dict(name=name, type=hex(td), vtables=vtables))

    report = dict(
        status='read_only_static_audit', installed=False, combat_tested=False,
        ndf_source=str(source), ndf_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        exe_sha256=digest, class_counts=classes,
        registered_fields={cls: [n for n, k in db.p if db.c[k] == cls]
                           for cls in ('TAmmunition', 'TModuleGuidedMissileDescriptor',
                                       'TFlagsModuleDescriptor', 'TTypeUnitModuleDescriptor',
                                       'TModernWarfareDamageModuleDescriptor',
                                       'TScannerConfigurationDescriptor')},
        histograms={field: dict(Counter(str(a['fields'].get(field, '<omitted>')) for a in ammo))
                    for field in ('Guidance', 'ProjectileType', 'IsFireAndForget', 'TirReflexe',
                                  'InterdireTirReflexe', 'WeaponCursorType')},
        ammunition=ammo, missiles=list(missiles.values()), roles=dict(roles), scanners=scanners,
        def_ammo=[a['id'] for a in ammo if a['fields'].get('PorteeMaximaleProjectile', 0) > 0],
        guidance_modules=[object_row(i) for i in range(len(db.o))
                          if db.cls(i) == 'TModuleGuidedMissileDescriptor'],
        guidance_mismatches=mismatch,
        interception_groups=[dict(flag57=k[0], flag109=k[1], in_geo_db=k[2],
                                  damage_module=k[3], count=v)
                             for k, v in interception_groups.items()],
        rtti=rtti, instruction_checks=checks, ammo_field_registration=registration,
        disassembly_ranges=evidence,
        max_range_switch=[hex(x) for x in struct.unpack_from('<6I', image, 0xc2baa8-base)],
        projectile_type_switch=[hex(x) for x in struct.unpack_from('<6I', image, 0xc2be4c-base)],
    )
    (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding='utf-8')
    print(json.dumps(dict(out=str(args.out), ammo=len(ammo), missile_descriptors=len(missiles),
                          def_ammo=len(report['def_ammo']), histograms=report['histograms'],
                          installed=False, combat_tested=False), ensure_ascii=False))


if __name__ == '__main__':
    main()
