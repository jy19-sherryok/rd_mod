"""Audit every post-retail unit, including hidden transports and airborne copies."""
from collections import Counter

from awacs.build_data import body
from weapon_targets.aps import APSEditor

FIRST = 126032  # 131544 everything.ndfbin object count
ORDER = "ModernWarfareOrderable"
FIRE = ("CanAttack", "CanShoot", "CanMoveAndAttack")
AIR = ("CanAirplanePatrol", "CanAirplaneAttack", "CanAirplaneTakeOff", "CanAirplaneEvacuate",
       "CanRefuelAirplane", "CanRepairAirplane", "CanRearmAirplane", "CanAirplaneShoot")
CV = (135731, 139489, 139566, 148011, 154295, 155826, 156253, 156282, 172724)
ENGINEERS = (138524, 173102)
SHIPS = (152735, 152779, 159962, 170541, 170561, 170591, 170651)
SUPPLY = (156029, 159912, 170656)
SCOUTS = (140786, 140836)
REMOTE = (127439, 133646, 147076, 147104)
DECK_AIR = (162574, 162765, 162927, 170474, 170667)


def units(d, first=FIRST):
    return (i for i in range(first, len(d.o)) if d.cls(i) == "TUniteAuSolDescriptor")


def module(d, i, key):
    return body(d, dict(d.read(i)["Modules"])[key])


def company(d, i):
    return d.read(module(d, i, "CompanyUnit"))["CompanyDescriptor"]["ref"]


def armed(d, i):
    if "WeaponManager" not in dict(d.read(i)["Modules"]):
        return False
    manager = d.read(module(d, i, "WeaponManager"))
    for t in manager.get("TurretDescriptorList", []):
        for ref in d.read(t["ref"]).get("MountedWeaponDescriptorList", []):
            mount = d.read(ref["ref"])
            a = d.read(mount["Ammunition"]["ref"])
            if a.get("PhysicalDamages", 0) > 0 and any(
                    a.get("PorteeMaximale"+suffix, 0) > 0 for suffix in ("", "TBA", "Bateaux", "HA")):
                return True
    return False


def audit(d):
    for i in units(d):
        unit = d.read(i)
        mods = dict(unit["Modules"])
        c = company(d, i)
        order = d.read(module(d, c, ORDER))
        need = ["CanMove", "CanStop"]
        special = []
        moving = unit.get("UnitMovingType")
        if moving in (2, 3, 5, 7, 8):
            need.append("CanReverse")
        ordinary = "AttacheAeroport" not in mods and i not in REMOTE
        if ordinary:
            need.extend(("CanAskForSupply", "CanGoGetSupply", "CanSpread"))
        if (moving == 6 and ordinary) or i in DECK_AIR:
            need.extend(("CanLand", "CanGoDown", "CanGoUp"))
        if "AttacheAeroport" in mods:
            need.extend(AIR)
        elif armed(d, i):
            need.extend(FIRE)
        if "Supply" in mods:
            need.append("CanSupplyUnit")
        if unit.get("UnitMovingType") == 1:
            need.append("CanEnterDistrict")
        if "Transportable" in mods:
            if i in (156029, 162777, 162936, 170479):
                special.append("deck-parent")
            else:
                need.append("CanLoadIntoTransport")
        if "Transporter" in mods:
            cats = d.read(module(d, i, "Transporter")).get("Categories", [])
            if not cats or i in DECK_AIR or i == 170517:
                special.append("empty/attachment")
            else:
                need.extend(("CanLoadUnit", "CanUnloadFromTransport"))
        yield dict(unit=i, name=unit.get("AliasName", ""), company=c, factory=unit.get("Factory"),
                   required=need, missing=[k for k in need if not order.get(k)], special=special,
                   enabled=sorted(k for k in order if k.startswith("Can") and order[k]))


def flight(e, i):
    # Private slow scouts inherited an unscaled 12 t jet with a 20 m² wing.
    # Use the mod's light UAV wing and turn radius. At 200 km/h, scale mass
    # to keep the donor's lift/weight at cruise and preserve thrust/weight.
    d = e.db
    move = d.read(module(d, i, "MouvementHandler"))
    phys = move["PhysicsConfiguration"]["ref"]
    assert phys in (140778, 140828) and move["Maxspeed"] == 10400
    assert [u for u in units(d, 0) if "MouvementHandler" in dict(d.read(u)["Modules"]) and
            d.read(module(d, u, "MouvementHandler")).get("PhysicsConfiguration") == e.ref(phys)] == [i]
    p = d.read(phys)
    scale = (80 / 20) * (200 / 750) ** 2
    fields = dict(WingSizeInM2=80., AgilityRadiusInMeter=350., MassInTons=12*scale, EnginePowerInTons=7*scale)
    if all(abs(p[k]-v) < 1e-5 for k, v in fields.items()):
        return
    assert [p[k] for k in fields] == [20., 800., 12., 7.]
    e.patch(phys, **fields)


def repair(raw):
    if not __debug__:
        raise RuntimeError("Order repair requires validation")
    e = APSEditor(raw)
    d = e.db
    checks = list(audit(d))
    missing = {r["unit"]: tuple(r["missing"]) for r in checks if r["missing"]}
    expected = {i: FIRE for i in CV+ENGINEERS+SHIPS}
    expected.update({i: ("CanSupplyUnit",) for i in SUPPLY})
    if missing and missing != expected:
        raise ValueError(f"Unknown order template gaps: {missing}")
    uses = Counter(company(d, i) for i in units(d, 0) if "CompanyUnit" in dict(d.read(i)["Modules"]))
    replacements = {59733: 59824, 133479: 59221}
    for i, fields in missing.items():
        c = company(d, i)
        assert uses[c] == 1
        mods = dict(d.read(c)["Modules"])
        src = mods[ORDER]["ref"]
        if src not in replacements:
            assert src in (74048, 73938, 162743)
            replacements[src] = e.selector(src, f"orders/armed/{src}", **dict.fromkeys(fields, True))[0]
        mods[ORDER] = e.ref(replacements[src])
        e.patch(c, Modules=list(mods.items()))
    for i in SCOUTS:
        flight(e, i)
    if not e.changes:
        return raw
    fixed, after = e.finish()
    assert all(d.o[j] == after.o[j] for j in range(len(d.o)) if j not in e.changes)
    for i, fields in missing.items():
        c = company(d, i)
        old = d.read(module(d, c, ORDER))
        assert after.read(module(after, c, ORDER)) == {**old, **dict.fromkeys(fields, True)}
    assert not [r for r in audit(after) if r["missing"]]
    return fixed
