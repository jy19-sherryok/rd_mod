"""Final unified deck layout. Keep all serializer, export and air-command identities."""
from special_category.airborne import RULES
from weapon_targets.aps import APSEditor
from weapon_targets.card_rows import weapons

INF, VEH, REC, HEL, SUP, AA = 6, 8, 10, 11, 13, 14
ROLES = {
    'UAV_ISR': REC, 'UCAV': REC, 'UAV_SMALL': REC,
    'AWACS': SUP, 'EW_AIR': SUP, 'FIREFIGHTER': SUP,
    'EW_GROUND': VEH, 'UGV': VEH,
}
# Retired probes and the landing/airdrop proxy retain their hidden status.
LEGACY = {
    REC: ('SPECIAL_18889', 'SPECIAL_18739'),
    VEH: ('SPECIAL_19831', 'SPECIAL_20023', 'SPECIAL_20160', 'EW_SX250',
          'ENGINEER_20024', 'ENGINEER_20037', 'Water_AB_128043'),
    HEL: ('SPECIAL_20549', 'SPECIAL_20551', 'ENGINEER_20470'),
    SUP: ('AWACS_KJ2000_CHI', 'J16D', 'J15D', 'IL102_FIRE', 'IL102_DATALINK'),
    INF: ('ENGINEER_18892',),
}


def plan(db, report):
    cards = {c['unit']: c for c in report['china']['cards']}
    blue = {c['unit']: c['branch'] for c in report.get('strait',{}).get('cards',[])}
    hidden = {'Descriptor_Unit_RD_' + key: tab for tab, keys in LEGACY.items() for key in keys}
    moves, rules, roots = {}, {}, []
    for i in range(len(db.o)):
        cls = db.cls(i)
        if cls in RULES:
            for key in RULES[cls]:
                rows = db.read(i).get(key, [])
                values = dict(rows)
                assert len(values) == len(rows)
                if key == 'DefaultCostMatrix':
                    # Global AntiAir base prices, before specialization modifiers.
                    prices = list(values[SUP])
                    assert prices[1:3] == [2, 2]
                    prices[1:3] = [1, 1]
                    values[AA] = prices
                    rules.setdefault(i, {})[key] = list(map(list, values.items()))
                    continue
                if (AA in values) == (SUP in values) and values.get(AA) == values.get(SUP):
                    continue
                # Sparse modifiers distinguish missing entries from zero.
                if SUP in values:
                    values[AA] = values[SUP]
                else:
                    del values[AA]
                rules.setdefault(i, {})[key] = list(map(list, values.items()))
        elif cls in ('TUniteAuSolDescriptor', 'TUniteDescriptor'):
            tab = db.read(i).get('Factory')
            if i in blue:
                if blue[i]=='AA':moves[i]=AA
                continue
            if tab == SUP and any(a.get('PorteeMaximaleHA', 0) > 0 for a in weapons(db, i)):
                moves[i] = AA
            elif tab == AA:
                if i in cards:
                    c = cards[i]
                    if c['role'] == 'INF_SUPPORT':
                        moves[i], = [tab for tag, tab in [('FPV', REC), ('ENG', INF)] if tag in c['tags']]
                    else:
                        moves[i] = ROLES[c['role']]
                else:
                    moves[i] = hidden[db.read(i)['_ShortDatabaseName']]
    for i in range(len(db.o)):
        if db.cls(i) not in ('TUniteAuSolDescriptor', 'TUniteDescriptor'):
            continue
        row = db.read(i)
        parent = row.get('UpgradeRequire', {}).get('ref')
        if parent is not None and (i in moves or parent in moves):
            if moves.get(i, row.get('Factory')) != moves.get(parent, db.read(parent).get('Factory')):
                roots.append(i)
    assert set(roots) <= moves.keys(), roots
    return moves, rules, roots


def apply(packed, report):
    editor = APSEditor(packed)
    moves, rules, roots = plan(editor.db, report)
    for i, tab in moves.items():
        if i not in roots:
            editor.patch(i, Factory=tab)
            continue
        # Dropping the four-byte property index and its reference makes this
        # card a root. Encode Factory before removal so its offsets stay valid.
        spans = {}
        editor.db.decode(i, spans)
        raw = bytearray(editor.objects[i])
        a, b = spans['Factory']
        raw[a:b] = editor.encode(bytes(raw[a:b]), tab)
        a, b = spans['UpgradeRequire']
        del raw[a-4:b]
        editor.objects[i] = bytes(raw)
        editor.patch(i)
    for i, fields in rules.items():
        editor.patch(i, **fields)
    result, db = editor.finish()
    report['deck_tabs'] = dict(moves={str(k): v for k, v in moves.items()},
                               roots=roots, rules=sorted(rules))
    verify(packed, result, report)
    return result, db


def verify(before, after, report):
    old, new = APSEditor(before), APSEditor(after)
    def section(e, key):
        offset, size = e.sections[key]
        return e.raw[offset:offset+size]
    for key in ('EXPR', 'IMPR', 'TRAN', 'TOPO', 'STRG'):
        assert section(old, key) == section(new, key), key
    a, b = old.db, new.db
    moves, rules, roots = plan(a, report)
    assert report['deck_tabs'] == dict(moves={str(k): v for k, v in moves.items()},
                                       roots=roots, rules=sorted(rules))
    assert len(a.o) == len(b.o)
    changed = {i for i in range(len(a.o)) if a.o[i] != b.o[i]}
    assert changed == moves.keys() | rules.keys()
    for c in report['china']['cards']:
        if c['role'] in ('SPAAG', 'SHORAD', 'SAM_MR', 'SAM_LR') and a.read(c['unit'])['Factory'] == SUP:
            assert moves[c['unit']] == AA
    for i in changed:
        expected = dict(a.read(i))
        if i in moves:
            expected['Factory'] = moves[i]
        if i in roots:
            del expected['UpgradeRequire']
        expected.update(rules.get(i, {}))
        assert expected == b.read(i), i
    for i in range(len(b.o)):
        cls = b.cls(i)
        if cls in RULES:
            for key in RULES[cls]:
                values = dict(b.read(i).get(key, []))
                if key == 'DefaultCostMatrix':
                    assert values[SUP] == dict(a.read(i)[key])[SUP]
                    assert values[AA] == [p - (j in (2, 3)) for j, p in enumerate(values[SUP], 1)]
                else:
                    assert (SUP in values) == (AA in values) and values.get(SUP) == values.get(AA)
        elif cls in ('TUniteAuSolDescriptor', 'TUniteDescriptor'):
            row = b.read(i)
            tab = row.get('Factory')
            if tab == AA:
                assert a.read(i)['Factory'] == SUP
                if not any(x.get('PorteeMaximaleHA', 0) > 0 for x in weapons(b, i)):
                    assert any(c['unit']==i and c['code']=='US192' for c in report.get('strait',{}).get('cards',[]))
            if 'AttacheAeroport' in dict(row.get('Modules', [])):
                original=next((c['branch'] for c in report.get('strait',{}).get('cards',[]) if c['unit']==i),None)
                assert (AA if tab in (REC, SUP) and not original else tab) == a.read(i)['Factory'], i
    return changed
