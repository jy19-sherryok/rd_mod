"""Add Airborne and expand general decks without changing specialized limits."""

SPECIAL = 14
AIRBORNE = 15  # Agglomeration, unused by tactical units and deck rules
BASE_COSTS = 9
GENERAL_SLOTS = 12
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


def layout(db):
    (manager,) = (db.read(i) for i in range(len(db.o)) if db.cls(i) == 'TShowRoomDeckRuleManager')
    slots = dict(manager['DefaultSlotMatrix'])
    costs = dict(manager['DefaultCostMatrix'])
    if (len(slots) != 10 or slots.keys() != costs.keys() or AIRBORNE in slots or SPECIAL not in slots
            or any(len(line) != BASE_COSTS for line in costs.values())):
        raise ValueError('Expected ten original categories with nine existing activation costs')
    types = {v['ref'] for _, v in manager['ModifiersForUnitType']}
    if len(types) != 7 or any(db.cls(i) != 'TDeckRulesModifier' for i in types):
        raise ValueError('Unexpected deck specializations')
    for name, values in manager.items():
        if name.startswith('ModifiersFor') and name != 'ModifiersForUnitType':
            for _, v in values:
                if v['ref'] in types or db.read(v['ref']).get('SlotsAvailable'):
                    raise ValueError(f'Unexpected slot override in {name}')
    return {**slots, AIRBORNE: slots[SPECIAL]}, types


def extend(editor, cards):
    db = editor.db
    check_units(db, cards)
    defaults, specializations = layout(db)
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
            if key == 'DefaultSlotMatrix':
                editor.patch(i, DefaultSlotMatrix=[[k, GENERAL_SLOTS] for k in defaults])
            elif key == 'DefaultCostMatrix':
                # Each category keeps its last base price, including free naval slots.
                editor.patch(i, DefaultCostMatrix=[
                    [k, line + [line[-1]] * (GENERAL_SLOTS - len(line))]
                    for k, line in rows + [[AIRBORNE, values[SPECIAL]]]
                ])
            elif key == 'SlotsAvailable' and i in specializations:
                # No specialization has its own dedicated "general" record.
                # Preserve base + signed modifier for every specialized deck.
                if not values.keys() <= defaults.keys():
                    raise ValueError(f'Unknown slot in specialization {i}')
                values[AIRBORNE] = values.get(SPECIAL, 0)
                editor.patch(i, SlotsAvailable=[
                    [k, n + values.get(k, 0) - GENERAL_SLOTS] for k, n in defaults.items()
                ])
            elif SPECIAL in values:
                editor.patch(i, **{key: rows + [[AIRBORNE, values[SPECIAL]]]})


def verify(before, after, cards):
    """Check every existing key and sparse override, including absent overrides."""
    changed = set()
    managers = 0
    defaults, specializations = layout(before)
    for i in range(len(before.o)):
        cls = before.cls(i)
        if cls not in RULES:
            continue
        old, new = before.read(i), after.read(i)
        if cls == 'TShowRoomDeckRuleManager':
            managers += 1
            assert new['DefaultSlotMatrix'] == [[k, GENERAL_SLOTS] for k in defaults]
            assert len(new['DefaultCostMatrix']) == len(new['DefaultSlotMatrix']) == 11
        for key in RULES[cls]:
            rows = old.get(key, [])
            assert AIRBORNE not in dict(rows)
            extra = [[AIRBORNE, v] for k, v in rows if k == SPECIAL]
            if key == 'SlotsAvailable' and i in specializations:
                deltas = dict(new[key])
                assert len(new[key]) == len(deltas) == len(defaults)
                for k, base in defaults.items():
                    original = SPECIAL if k == AIRBORNE else k
                    assert GENERAL_SLOTS + deltas[k] == base + dict(rows).get(original, 0), (i, k)
            elif key == 'DefaultCostMatrix':
                costs = dict(new[key])
                assert costs.keys() == defaults.keys()
                for k, line in rows + extra:
                    assert len(costs[k]) == GENERAL_SLOTS
                    assert costs[k][:BASE_COSTS] == line
                    assert all(v == line[-1] for v in costs[k][BASE_COSTS:])
            elif key != 'DefaultSlotMatrix':
                assert new.get(key, []) == rows + extra, (i, key)
            if new.get(key, []) != rows:
                changed.add(i)
        assert {k:v for k,v in new.items() if k not in RULES[cls]} == {
            k:v for k,v in old.items() if k not in RULES[cls]}
    assert managers == 1 and changed
    check_units(after, cards)
    return changed
