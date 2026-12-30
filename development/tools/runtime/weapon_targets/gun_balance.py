"""Low-altitude HE fire and main-battery magazines on the integrated roster."""
from collections import defaultdict

from weapon_targets.aps import APSEditor
from weapon_targets.naval_salvos import LOW, game, installed_racks


# Unit -> (shared salvo index, AP, HE). Like the retail WZ-551 (89124/5)
# and Z-9 (91276/7), only the HE feed can engage helicopters. The corresponding
# ground ranges are 1750 and 1575 metres, with a 1575 m HE TBA on both.
FEEDS = {
    138835: (1, 142272, 142274),  # ZBD-05
    138856: (1, 142279, 142281),  # ZBD-03
    162633: (1, 142279, 142281),  # ZBD-03 airborne
    139162: (1, 142360, 142362),  # VN20
    139246: (1, 142376, 142378),  # ZBD-05A
    139747: (2, 142410, 142412),  # ZBD-04
    139768: (1, 142417, 142419),  # ZBD-86A
    139048: (1, 142317, 142319),  # Z-19
    139096: (1, 142336, 142338),  # Z-21
    140669: (1, 142622, 142624),  # Z-10
    140717: (1, 142641, 142643),  # Z-10A
}
TBA = game(1575)

# Hull -> (main battery ammunition, original salvo count per magazine).
# The five H/PJ entries are private GUIDs from modern_guns, whose NDF indices
# can change on rebuild. Retain that module's Mk46 main guns. Exclude CIWS,
# the dual AA mounts on Type 072/815A, missile cells and active smoke.
BATTERIES = {
    139313: ("ff5447554e0000000000000000000000", 40),  # 055
    139332: ("ff5447554e0000000000000000000000", 40),  # 052D
    139351: ("ff5447554e0000000000000000000000", 40),  # 052DL
    139370: ("ff5447554e0000000000000000000001", 40),  # 052C
    139389: ("ff5447554e0000000000000000000002", 40),  # 054B
    139408: ("ff5447554e0000000000000000000003", 40),  # 054A
    139426: ("ff5447554e0000000000000000000004", 6),   # 056A
    151715: (151750, 15),   # Burke III
    151767: (151802, 15),   # Burke IIA
    151819: (172363, 80),   # Zumwalt
    151871: (151906, 20),   # Independence
    156029: (172383, 80),   # San Antonio
    170656: (172383, 80),   # San Antonio sea variant
    156075: (156110, 75),   # Legend
    156123: (156158, 30),   # Ticonderoga
    159602: (159637, 105),  # Kee Lung
    159654: (159689, 75),   # Cheng Kung
    159708: (159743, 75),   # Kang Ding SHORAD
    159760: (159795, 75),   # Kang Ding AA
    159812: (159847, 25),   # Tuo Chiang
    159912: (159949, 45),   # Yu Shan
    162556: (89751, 60),    # Added Sovremenny, deck and bare hull
    162579: (89751, 60),
    162747: (89683, 8),     # Type 071, sea and card
    162777: (89683, 8),
}


def _changes(d):
    """Fail closed if the roster, a shared feed or a magazine changed owners."""
    mounts = defaultdict(list)
    managers = defaultdict(set)
    owners = defaultdict(set)
    for u, kind, w, t, m, a, s in installed_racks(d):
        managers[w].add(u)
        owners[a].add(u)
        if u in FEEDS or u in BATTERIES:
            mounts[u, s].append((w, t, m, a))
            if u in BATTERIES:
                assert kind == "ship", u

    edits = {}
    for u, (slot, ap, he) in FEEDS.items():
        pair = mounts[u, slot]
        assert len(pair) == 2 and {p[3] for p in pair} == {ap, he}, (u, pair)
        (w, t), = {(p[0], p[1]) for p in pair}
        assert d.read(t)["AngleRotationMaxPitch"] > 0 and d.read(w)["Salves"][slot] > 0
        assert owners[he] == {i for i, row in FEEDS.items() if row[2] == he}, he
        for _, _, m, a in pair:
            mount, ammo = d.read(m), d.read(a)
            assert mount.get("SalvoStockIndex_ForInterface", 0) == slot and mount["TirContinu"]
            assert ammo["TirReflexe"] and not ammo.get("InterdireTirReflexe")
            assert ammo["Caliber"] == "b21c100000000000" and ammo["PorteeMaximale"] >= TBA
        assert d.read(ap)["Arme"] in (6, 7) and not d.read(ap).get(LOW)
        assert d.read(he)["Arme"] == 3 and d.read(he)[LOW] in (0, TBA)
        if not d.read(he)[LOW]:
            edits[he] = {LOW: TBA}

    for u, (expected, base) in BATTERIES.items():
        # Bow and stern AK-130 have separate magazines despite sharing ammunition.
        slots = (0, 4) if expected == 89751 else (0,)
        for slot in slots:
            (w, _, _, a), = mounts[u, slot]
            ident = d.read(a)["DescriptorId"] if isinstance(expected, str) else a
            assert ident == expected and managers[w] == {u}, (u, slot, a, managers[w])
            stock = d.read(w)["Salves"]
            assert stock[slot] in (base, base * 5), (u, slot, stock[slot])
            if stock[slot] == base:
                edits.setdefault(w, {"Salves": list(stock)})["Salves"][slot] = base * 5
    return edits


def repair(packed):
    if not __debug__:
        raise RuntimeError("Enable validation")
    e = APSEditor(packed)
    edits = _changes(e.db)
    if not edits:
        return packed
    for i, fields in edits.items():
        e.patch(i, **fields)
    result, out = e.finish()
    assert len(out.o) == len(e.db.o)
    assert {i for i, obj in enumerate(e.db.o) if obj != out.o[i]} == set(edits)
    for i, fields in edits.items():
        assert out.read(i) == {**e.db.read(i), **fields}, i
    verify(out)
    return result


def verify(db):
    if not __debug__:
        raise RuntimeError("Enable validation")
    pending = _changes(db)
    assert not pending, sorted(pending)
