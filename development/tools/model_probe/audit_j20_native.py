"""Read-only graph and registration comparison against native aircraft.

Use the complete presentation checkpoint rather than the optional isolation
build. Compare reference targets recursively, not their numerical object IDs.
"""
from refinement_io import *
from collections import Counter, defaultdict
import argparse
from reader import names


def refs(value):
    if isinstance(value, dict):
        if 'ref' in value:
            yield value['ref']
        else:
            for v in value.values():
                yield from refs(v)
    elif isinstance(value, list):
        for v in value:
            yield from refs(v)


def audit(data, native_uid):
    db = database(data)
    raw, sections = unpack_ndf(data)
    off, size = sections['TOPO']
    roots = Counter(struct.unpack('<' + 'I' * (size // 4), raw[off:off+size]))
    uid = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI')
    diffs, registrations, paired, seen = [], [], {}, set()

    def change(path, kind, a, b):
        diffs.append(dict(path=path, kind=kind, j20=a, native=b))

    def value(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict) and 'ref' in a and 'ref' in b:
            node(a['ref'], b['ref'], path)
        elif isinstance(a, list) and isinstance(b, list):
            # Native lists of named pairs and maps are aligned by key.
            named = lambda v: bool(v) and all(isinstance(x, list) and len(x) == 2
                                              and isinstance(x[0], (str, list)) for x in v)
            if named(a) and named(b):
                ma = {json.dumps(x[0]): x[1] for x in a}
                mb = {json.dumps(x[0]): x[1] for x in b}
                for k in sorted(ma.keys() | mb.keys()):
                    if k in ma and k in mb:
                        value(ma[k], mb[k], path + '/' + k)
                    else:
                        change(path + '/' + k, 'missing_entry', ma.get(k), mb.get(k))
            else:
                if len(a) != len(b):
                    change(path, 'length', len(a), len(b))
                for i, (aa, bb) in enumerate(zip(a, b)):
                    value(aa, bb, f'{path}[{i}]')
        elif a != b:
            change(path, 'value', a, b)

    def node(a, b, path):
        if (a, b) in seen:
            return
        seen.add((a, b))
        if len(seen) > 10000:
            raise RuntimeError('Unexpected graph expansion')
        if a == b:
            return
        ca, cb = db.cls(a), db.cls(b)
        if ca != cb:
            change(path, 'class', [a, ca], [b, cb])
            return
        paired.setdefault(a, set()).add(b)
        if roots[a] != roots[b]:
            registrations.append(dict(path=path, cls=ca, j20=a, native=b,
                                      j20_roots=roots[a], native_roots=roots[b]))
        aa, bb = db.read(a), db.read(b)
        for k in sorted(aa.keys() | bb.keys()):
            p = path + '/' + k
            if k not in aa or k not in bb:
                change(p, 'missing_field', aa.get(k), bb.get(k))
                continue
            ta = struct.unpack_from('<I', encoded_field(db, a, k))[0]
            tb = struct.unpack_from('<I', encoded_field(db, b, k))[0]
            if ta != tb:
                change(p, 'wire_type', ta, tb)
            value(aa[k], bb[k], p)

    node(uid, native_uid, 'Unit')
    return dict(native_uid=native_uid, compared_pairs=len(seen), differences=diffs,
                root_differences=registrations,
                reference_aliases={str(k): sorted(v) for k, v in paired.items() if len(v) > 1})


def registration_audit(data):
    db = database(data)
    raw, sections = unpack_ndf(data)
    section = lambda name: raw[sections[name][0]:sum(sections[name])]
    strings = names(section('TRAN'))
    tree = section('EXPR')
    exports = defaultdict(list)

    def visit(offset, prefix):
        token, oid, count = struct.unpack_from('<III', tree, offset)
        path = prefix + [strings[token]]
        if oid != 0xffffffff:
            exports['/'.join(path)].append(oid)
        for relative in struct.unpack_from('<' + 'I' * count, tree, offset + 12):
            visit(offset + 12 + relative, path)

    visit(0, [])
    identities = defaultdict(list)
    identity_classes = {owner for prop, owner in db.p if prop == 'DescriptorId'}
    for oid, obj in enumerate(db.o):
        if struct.unpack_from('<I', obj)[0] in identity_classes:
            identity = db.read(oid).get('DescriptorId')
            if identity:
                identities[identity].append(oid)
    roots = Counter(struct.unpack('<' + 'I' * (len(section('TOPO')) // 4), section('TOPO')))
    j20 = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI')
    units = (j20, 20690, 20635)
    result = dict(export_path_collisions={p: v for p, v in exports.items() if len(v) > 1},
                  descriptor_identity_collisions={p: v for p, v in identities.items() if len(v) > 1},
                  units={})
    for uid in units:
        company_module = dict(db.read(uid)['Modules'])['CompanyUnit']['ref']
        company = db.read(db.read(company_module)['Default']['ref'])['CompanyDescriptor']['ref']
        result['units'][uid] = dict(
            exports={p: ids for p, ids in exports.items() if uid in ids or company in ids},
            unit_roots=roots[uid], company_roots=roots[company],
            modules_wire_type=struct.unpack_from('<I', encoded_field(db, uid, 'Modules'))[0])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--installed', action='store_true')
    args = parser.parse_args()
    source = (ACTIVE / '131544/NDF_Win.dat' if args.installed else
              STAGE / '11-j20-bare-presentation/before-0-NDF_Win.dat')
    data = Edat(source).get(MEMBER)
    results = [audit(data, uid) for uid in (20690, 20635)]
    target = STAGE / ('j20-native-graph-installed.json' if args.installed else 'j20-native-graph-audit.json')
    registration = registration_audit(data)
    target.write_text(json.dumps(dict(source=str(source), comparisons=results,
                                     registration=registration), indent=2), encoding='utf8')
    for result in results:
        print('NATIVE', result['native_uid'], 'PAIRS', result['compared_pairs'])
        print('ROOT DIFFERENCES', json.dumps(result['root_differences']))
        for diff in result['differences']:
            if diff['kind'] != 'value' or not diff['path'].endswith(('DescriptorId', 'NameInMenuToken', '_ShortDatabaseName', 'ClassNameForDebug', 'FileName', 'TextureName')):
                print(json.dumps(diff))
    print(target)
