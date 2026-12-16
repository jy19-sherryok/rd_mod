"""Extend the existing SPECIAL layer on retail 131544 with an independent Airborne row."""

SPECIAL = 14
AIRBORNE = 15  # Agglomeration, unused by tactical units and deck rules
RULES = {
    'TShowRoomDeckRuleManager': ('DefaultCostMatrix', 'DefaultSlotMatrix'),
    'TDeckRulesModifier': ('Availability', 'ActivationCost', 'SlotsAvailable', 'ExperienceBonus'),
}


def check_units(db, cards):
    expected = [c['unit'] for c in cards if c['role'] in ('TRANSPORT_PLANE','AIR_CARGO')]
    planes = {c['unit'] for c in cards if c['role']=='TRANSPORT_PLANE'}
    actual = [i for i in range(len(db.o)) if db.cls(i)=='TUniteAuSolDescriptor'
              and db.read(i).get('Factory')==AIRBORNE]
    if actual != expected or {i for i in actual if 'AttacheAeroport' in dict(db.read(i)['Modules'])}!=planes:
        raise ValueError(f'Unexpected Factory 15 assignment: {actual}, expected {expected}')


def extend(editor, cards):
    db = editor.db
    check_units(db, cards)
    for i in range(len(db.o)):
        cls = db.cls(i)
        if cls not in RULES:
            continue
        row = db.read(i)
        for key in RULES[cls]:
            rows = row.get(key, [])
            values = dict(rows)
            if AIRBORNE in values or len(values) != len(rows):
                raise ValueError(f'Conflicting category in {i}.{key}')
            if cls == 'TShowRoomDeckRuleManager' and SPECIAL not in values:
                raise ValueError('Missing SPECIAL rules')
            if SPECIAL in values:
                editor.patch(i, **{key: rows + [[AIRBORNE, values[SPECIAL]]]})


def verify(before, after, cards):
    """Check every existing key and sparse override, including absent overrides."""
    changed = set()
    managers = 0
    for i in range(len(before.o)):
        cls = before.cls(i)
        if cls not in RULES:
            continue
        old, new = before.read(i), after.read(i)
        if cls == 'TShowRoomDeckRuleManager':
            managers += 1
            assert dict(new['DefaultSlotMatrix'])[AIRBORNE] == 5
            assert len(new['DefaultCostMatrix']) == len(new['DefaultSlotMatrix']) == 11
        for key in RULES[cls]:
            rows = old.get(key, [])
            assert AIRBORNE not in dict(rows)
            extra = [[AIRBORNE, v] for k, v in rows if k == SPECIAL]
            assert new.get(key, []) == rows + extra, (i, key)
            if extra:
                changed.add(i)
        assert {k:v for k,v in new.items() if k not in RULES[cls]} == {
            k:v for k,v in old.items() if k not in RULES[cls]}
    assert managers == 1 and changed
    check_units(after, cards)
    return changed
