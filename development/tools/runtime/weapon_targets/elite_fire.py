"""Separate infantry firing groups without taking another soldier for animation."""
from collections import Counter
import re

from awacs.build_data import body
from weapon_targets.aps import APSEditor

ELITE = '8f37594f19619c07'
RECON = 'a8caadf3143f0000'
MOUNTS = 'MountedWeaponDescriptorList'
TURRETS = 'TurretDescriptorList'


def operators(stage):
    # Read the actual runtime registrations, including future drone variants.
    text = (stage/'fpv_variants_data.h').read_text()
    rows = re.findall(r'^Operator\{\{([0-9,]+)\},.*\},(\d+)\},$', text, re.M)
    result = {bytes(map(int, guid.split(','))).hex(): int(n) for guid, n in rows}
    assert len(result) == text.count('Operator{') and result
    return result


def badge(d, mods):
    company = d.read(body(d, mods['CompanyUnit']))['CompanyDescriptor']
    label = dict(d.read(company['ref'])['Modules'])['Label']
    return d.read(body(d, label)).get('NATOTextureName')


def policy(card, symbol, size, fpv_third):
    if fpv_third:
        return 'fpv'
    if size != 2 and card.get('Training') == ELITE and symbol == 'NATO_Special_force':
        return 'recon' if card.get('TypeUnitHintToken') == RECON else 'special'
    return None


def slot(m):
    return m.get('SalvoStockIndex_ForInterface', m.get('SalvoStockIndex', 0))


def manager(d, i):
    return d.read(body(d, dict(d.read(i)['Modules'])['WeaponManager']))


def candidates(d, registry):
    for i in range(len(d.o)):
        if d.cls(i) != 'TUniteAuSolDescriptor':
            continue
        unit = d.read(i)
        mods = dict(unit['Modules'])
        if 'GroupeCombat' not in mods or 'WeaponManager' not in mods:
            continue
        behaviour = d.read(body(d, mods['GroupeCombat']))['BehaviourDescriptor']
        size = d.read(behaviour['ref'])['NbSoldatInGroupeCombat']
        card = d.read(body(d, mods['TypeUnit']))
        fpv = registry.get(unit['DescriptorId'])
        turrets = manager(d, i)[TURRETS]
        groups = [[d.read(m['ref']) for m in d.read(t['ref'])[MOUNTS]] for t in turrets]
        pair = [[j for j, group in enumerate(groups) if any(slot(m) == n for m in group)]
                for n in (1, 2)]
        if not all(pair):
            continue
        third = [m for group in groups for m in group if slot(m) == 2]
        drone = any(m.get('SalvoStockIndex', 0) == fpv or m['Ammunition']['ref'] == 127476
                    for m in third)
        mode = policy(card, badge(d, mods), size, drone)
        if not mode:
            continue
        if drone:
            assert fpv is not None and all(m['SalvoStockIndex'] == fpv for m in third), i
        # Never silently reassign a specialist on an unfamiliar model layout.
        assert all(len(g) == 1 for g in pair), (i, pair)
        a, b = (g[0] for g in pair)
        assert b in (a, a+1) and all(m.get('AnimateOnlyOneSoldier')
            for group in groups for m in group if slot(m) in (1, 2)), i
        assert not any(m.get('AnimateOnlyOneSoldier') for group in groups[:a] for m in group), i
        yield dict(unit=i, size=size, mode=mode, first=a, split=a == b)


def apply(packed, registry):
    e = APSEditor(packed)
    d = e.db
    rows = list(candidates(d, registry))
    for row in rows:
        if not row['split']:
            continue
        i, j = row['unit'], row['first']
        key = f'infantry/fire/{i}/'
        mods = dict(d.read(i)['Modules'])
        groups = list(manager(d, i)[TURRETS])
        t = groups[j]['ref']
        assert d.cls(t) == 'TTurretInfanterieDescriptor'
        mounts = d.read(t)[MOUNTS]
        move = [m for m in mounts if slot(d.read(m['ref'])) == 2]
        keep = [m for m in mounts if m not in move]
        # Keep hidden stock, other weapons and every original mount intact.
        groups[j] = e.ref(e.patch(e.clone(t, key+'second'), MountedWeaponDescriptorList=keep))
        used = {d.read(g['ref']).get('TargetPositionPhysicalPropertyName')
                for g in manager(d, i)[TURRETS]}
        n = next(n for n in range(3, 9) if f'TargetPositionTurret{n}' not in used)
        groups.insert(j+1, e.ref(e.patch(e.clone(t, key+'third'),
            MountedWeaponDescriptorList=move, TargetPositionPhysicalPropertyName=f'TargetPositionTurret{n}',
            FlyingTimeAndHitPhysicalPropertyName=f'FlyingTimeAndHit{n}')))
        mods['WeaponManager'] = e.ref(e.selector(mods['WeaponManager']['ref'], key+'manager',
                                               TurretDescriptorList=groups)[0])
        e.patch(i, Modules=list(mods.items()))
    return e.finish(), rows


def header(rows, guid):
    entries = ['{'+guid(r['unit'])+','+str(r['first'])+'}' for r in rows]
    return 'constexpr std::array<SharedPair,'+str(len(rows))+'> pairs{{'+','.join(entries)+'}};\n'


def verify(before, packed, report, stage):
    registry = operators(stage)
    (rebuilt, d), rows = apply(before, registry)
    assert packed == rebuilt and rows == report['infantry_fire']
    old = APSEditor(before).db
    assert {i for i in range(len(old.o)) if old.o[i] != d.o[i]} == {
        r['unit'] for r in rows if r['split']}
    assert list(candidates(d, registry)) == [dict(r, split=False) for r in rows]
    for r in rows:
        i, j = r['unit'], r['first']
        x, y = manager(old, i), manager(d, i)
        assert x == dict(y, TurretDescriptorList=x[TURRETS])
        assert dict(old.read(i)['Modules']) == dict(dict(d.read(i)['Modules']),
            WeaponManager=dict(old.read(i)['Modules'])['WeaponManager'])
        def mounts(db, w):
            return Counter(m['ref'] for t in w[TURRETS] for m in db.read(t['ref'])[MOUNTS])
        assert mounts(old, x) == mounts(d, y)
        a, b = (d.read(t['ref']) for t in y[TURRETS][j:j+2])
        assert a.get('TargetPositionPhysicalPropertyName') != b.get('TargetPositionPhysicalPropertyName')
        assert a.get('FlyingTimeAndHitPhysicalPropertyName') != b.get('FlyingTimeAndHitPhysicalPropertyName')
    ids = {d.read(r['unit'])['DescriptorId']: r['first'] for r in rows}
    from weapon_targets import lift
    for c in report['lift']['cards']:
        if c['country']=='CHI' and c['donor'] in {r['unit'] for r in rows}:
            first=next(r['first'] for r in rows if r['unit']==c['donor'])
            ids[c['guid']]=first
    entries = re.findall(r'\{\{([0-9,]+)\}\},(\d+)', (stage/'infantry_pairs.h').read_text())
    assert len(entries) == len(ids) == len(lift.pairs(report,rows))
    assert {bytes(map(int, k.split(','))).hex(): int(v) for k, v in entries} == ids
    modes = {r['unit']: r['mode'] for r in rows}
    assert modes[18882] == modes[18893] == 'special' and modes[20111] == 'recon'
    assert 19563 not in modes and 18881 not in modes and modes[18889] == 'fpv'
    for c in report['china']['cards']:
        if c['name'] == 'lijian 20':
            i = c['unit']
            assert modes[i] == 'special'
            mods = dict(d.read(i)['Modules'])
            card = d.read(body(d, mods['TypeUnit']))
            assert card['TypeUnitValue'] == 21 and card['Training'] == ELITE
            assert dict(card['Filters'])[3] == d.read(i)['UnitTypeTokens']
            assert badge(d, mods) == 'NATO_Special_force'
    print('PASS infantry simultaneous fire + shared actor', Counter(modes.values()), flush=True)
    return {r['unit'] for r in rows if r['split']}
