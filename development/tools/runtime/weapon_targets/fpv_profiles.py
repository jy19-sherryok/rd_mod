"""Final FPV balance pass on everything.ndfbin, including airborne operators.

Run after lift, elite_fire, smoke isolation and the original stock checks. The
projectile identities are the two pairs already handled by fpv/live.h. Only the
light operators' non-firing inventory needs its own ID for the HUD.
"""

from collections import Counter
import re

from airborne_ew.build_data import token
from awacs.build_data import body
from weapon_targets.aps import APSEditor

LIGHT = 147076
STRIKE = 147104
LIGHT_STOCK = "00c4b9fb0aed99b44f834309939168c4"
INVENTORY = 127476
LIGHT_NAME = token("fpv/light/armed")
STRIKE_NAME = token("fpv/strike/armed")
NAMES = {LIGHT_NAME: ("LIGHT FPV", "轻型 FPV"), STRIKE_NAME: ("STRIKE FPV", "打击型 FPV")}
# Both payloads occupy stock zero. The HE/AT catalogue variants keep one
# mount each so buying the specified warhead does not grant a second option.
DUAL = (127439, 133646, LIGHT, STRIKE)
HE_ONLY = (139648, 139686, 155503)
AT_ONLY = (139667, 139705, 155524)
AIRFRAMES = DUAL + HE_ONLY + AT_ONLY
# Actual stock index and squad stock, not the row in the weapon panel.
SCOUTS = {135229: (2, 3), 135859: (3, 2), 172868: (2, 3), 172886: (2, 3), 173030: (3, 2)}
OPERATORS = {
    **SCOUTS, 18889: (2, 5), 127509: (2, 5), 20111: (3, 5), 19563: (3, 5),
    135087: (3, 1), 135110: (3, 2), 138564: (2, 12), 155677: (2, 12), 173120: (2, 12),
}


def module(d, uid, key):
    return d.read(body(d, dict(d.read(uid)["Modules"])[key]))


def mounts(d, uid):
    for t in module(d, uid, "WeaponManager")["TurretDescriptorList"]:
        for m in d.read(t["ref"])["MountedWeaponDescriptorList"]:
            yield t["ref"], m["ref"], d.read(m["ref"])


def _inventory(d, uid):
    slot, count = OPERATORS[uid]
    assert module(d, uid, "WeaponManager")["Salves"][slot] == count
    row, = [x for x in mounts(d, uid) if x[2].get("SalvoStockIndex", 0) == slot]
    return row


def _profile(d, light):
    # Native panel thresholds in ground, air, sea, stealth order.
    grades = d.read(115160)
    fields = ("OptiqueSolColorStep", "OptiqueAirColorStep", "OptiqueBoatColorStep", "DiscretionColorStep")
    return tuple(grades[key][-1 if light else -2] for key in fields)


def _operator_stock(e):
    d = e.db
    stock = e.clone(INVENTORY, "light-fpv/inventory")
    assert e.changes[stock]["DescriptorId"] == LIGHT_STOCK
    e.patch(stock, Name=LIGHT_NAME.hex(), TypeName=LIGHT_NAME.hex())
    # Never rewrite the hunter's mount in place. Its airborne copies share
    # weapon managers, not unit descriptors. Preserve shooter/group order.
    managers = {}
    for uid in SCOUTS:
        modules = dict(d.read(uid)["Modules"])
        source = modules["WeaponManager"]["ref"]
        if source not in managers:
            turret, mount, row = _inventory(d, uid)
            assert row["Ammunition"] == e.ref(INVENTORY)
            key = f"light-fpv/{source}/"
            private = e.patch(e.clone(mount, key + "mount"), Ammunition=e.ref(stock))
            items = d.read(turret)["MountedWeaponDescriptorList"]
            replacement = [e.ref(private) if item == e.ref(mount) else item for item in items]
            group = e.patch(e.clone(turret, key + "group"), MountedWeaponDescriptorList=replacement)
            groups = module(d, uid, "WeaponManager")["TurretDescriptorList"]
            patched = [e.ref(group) if item == e.ref(turret) else item for item in groups]
            managers[source] = e.ref(e.selector(source, key + "manager", TurretDescriptorList=patched)[0])
        modules["WeaponManager"] = managers[source]
        e.patch(uid, Modules=list(modules.items()))


def _airframes(e):
    d = e.db
    # The unmodified hunter pair is AP10/HE5. The SCV pair already uses
    # HEAT row 49 (AP15). Reuse its own hit rule and raise only HE to 7.
    e.patch(147099, PhysicalDamages=7.0)
    for aid in (127468, 127470, 147097, 147099, INVENTORY):
        label = LIGHT_NAME if aid in (127468, 127470) else STRIKE_NAME
        e.patch(aid, Name=label.hex(), TypeName=label.hex())
    pairs = {uid: dict(d.read(uid)["Modules"])["WeaponManager"] for uid in (127439, STRIKE)}
    for uid in AIRFRAMES:
        light = uid == LIGHT
        speed, hp = (150, 1) if light else (200, 3)
        ground, air, sea, stealth = _profile(d, light)
        modules = dict(d.read(uid)["Modules"])

        def change(name, **fields):
            old = module(d, uid, name)
            if old != dict(old, **fields):
                src = modules[name]["ref"]
                modules[name] = e.ref(e.selector(src, f"fpv/profile/{uid}/{name}", **fields)[0])

        # Reuse the existing four-face damage descriptors. Only armour
        # differs from the Kiowa common damage template.
        common = module(d, 133646 if light else STRIKE, "Damage")["CommonDamageDescriptor"]
        change("Damage", MaxDamages=float(hp), MaxHPForHUD=hp, CommonDamageDescriptor=common)
        change("Visibility", UnitStealthBonus=stealth)
        change("ScannerConfiguration", OpticalStrength=ground, OpticalStrengthAltitude=air,
               SpecializedOpticalStrengths=[[6, sea]])
        change("MouvementHandler", Maxspeed=float(speed * 52))
        change("Fuel", FuelMoveDuration=360000.0 / speed)
        if uid in DUAL:
            modules["WeaponManager"] = pairs[127439 if light else STRIKE]
            e.patch(uid, NameInMenuToken=(LIGHT_NAME if light else STRIKE_NAME).hex())
        else:
            turret, _, _ = next(mounts(d, uid))
            tid = e.clone(turret, f"fpv/single/{uid}")
            e.patch(tid, MountedWeaponDescriptorList=[e.ref(147100 if uid in HE_ONLY else 147098)])
            change("WeaponManager", TurretDescriptorList=[e.ref(tid)])
        e.patch(uid, Modules=list(modules.items()), VitesseCombat=float(speed * 52))


def _inspect(d):
    assert d.read(LIGHT)["DescriptorId"] == "c6a592badcd20099ee4cd61c14569656"
    assert d.read(INVENTORY)["DescriptorId"] == "b18ae39db56626f74d189ea622c52de3"
    assert _profile(d, True) == (220, 500, 220, 3)
    assert _profile(d, False) == (170, 300, 170, 2.5)
    stock = _inventory(d, 135229)[2]["Ammunition"]["ref"]
    assert d.read(stock) == dict(d.read(INVENTORY), DescriptorId=LIGHT_STOCK,
                                 Name=LIGHT_NAME.hex(), TypeName=LIGHT_NAME.hex())
    rows = []
    for uid, (slot, count) in OPERATORS.items():
        _, _, item = _inventory(d, uid)
        assert item["Ammunition"]["ref"] == (stock if uid in SCOUTS else INVENTORY)
        if uid in SCOUTS:
            assert item["SalvoStockIndex_ForInterface"] == slot
        rows.append(dict(unit=uid, slot=slot, count=count, light=uid in SCOUTS))

    for aid, kind, damage in ((127468, 44, 1), (127470, 3, 5), (147097, 49, 1), (147099, 3, 7)):
        shell = d.read(aid)
        assert shell["Arme"] == kind and shell["PhysicalDamages"] == damage
        assert shell["RadiusSplashPhysicalDamages"] > 0 and shell["NbTirParSalves"] == 1
        assert abs(shell["PorteeMaximale"] * 7 / 520 - 750) < .01
    planes = []
    for uid in AIRFRAMES:
        light = uid == LIGHT
        hp, armor, speed = (1, 1, 150) if light else (3, 2, 200)
        u = d.read(uid)
        if uid in DUAL:
            assert u["NameInMenuToken"] == (LIGHT_NAME if light else STRIKE_NAME).hex()
        damage = module(d, uid, "Damage")
        assert damage["MaxDamages"] == damage["MaxHPForHUD"] == hp
        common = d.read(damage["CommonDamageDescriptor"]["ref"])
        plates = d.read(common["BlindageProperties"]["ref"])
        assert len(plates) == 4 and all(d.read(x["ref"])["BaseBlindage"] == 4 + armor for x in plates.values())
        assert u["VitesseCombat"] == module(d, uid, "MouvementHandler")["Maxspeed"] == speed * 52
        assert abs(module(d, uid, "Fuel")["FuelMoveDuration"] * speed / 3600 - 100) < .01
        scan = module(d, uid, "ScannerConfiguration")
        profile = _profile(d, light)
        assert (scan["OpticalStrength"], scan["OpticalStrengthAltitude"]) == profile[:2]
        assert scan["SpecializedOpticalStrengths"] == [[6, profile[2]]]
        assert module(d, uid, "Visibility")["UnitStealthBonus"] == profile[3]
        wm = module(d, uid, "WeaponManager")
        assert wm["Salves"] == [1] + [-1] * 28
        payload = []
        for _, _, m in mounts(d, uid):
            assert m["SalvoStockIndex"] == m["SalvoStockIndex_ForInterface"] == 0
            payload.append(m["Ammunition"]["ref"])
        expected = ([127468, 127470] if light else [147097, 147099] if uid in DUAL
                    else [147099] if uid in HE_ONLY else [147097])
        assert payload == expected, (uid, payload)
        planes.append(dict(unit=uid, hp=hp, armor=armor, kmh=speed, payload=payload, price=u["ProductionPrice"][0]))
    return dict(light_stock=stock, inventory_guid=LIGHT_STOCK, operators=rows, airframes=planes)


def repair(packed: bytes) -> tuple[bytes, dict]:
    """Process the gameplay member in memory. A second run is byte-stable."""
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    e = APSEditor(packed)
    d = e.db
    aid = _inventory(d, 135229)[2]["Ammunition"]["ref"]
    if d.read(aid)["DescriptorId"] == LIGHT_STOCK:
        return packed, _inspect(d)
    assert d.read(LIGHT)["ClassNameForDebug"] == "Unit_RD_QING_FPV"
    assert d.read(STRIKE)["ClassNameForDebug"] == "Unit_RD_SCV_FPV"
    assert d.read(147099)["DescriptorId"] == "0140dda95a16bb3e8b1f938712ceb8e8"
    _operator_stock(e)
    _airframes(e)
    packed, db = e.finish()
    return packed, _inspect(db)


def verify(before_bytes, after_bytes, report):
    """Read back identities, payload, optics, and all registered squad stores."""
    before = APSEditor(before_bytes).db
    after = APSEditor(after_bytes).db
    assert report == _inspect(after)
    payloads = (127468, 127470, 147097, 147099, INVENTORY)
    touched = set(AIRFRAMES) | set(SCOUTS) | set(payloads)
    assert all(after.o[i] == raw for i, raw in enumerate(before.o) if i not in touched)
    for aid in payloads:
        label = LIGHT_NAME if aid in (127468, 127470) else STRIKE_NAME
        expected = dict(before.read(aid), Name=label.hex(), TypeName=label.hex())
        if aid == 147099:
            expected["PhysicalDamages"] = 7.0
        assert after.read(aid) == expected
    for uid in (*AIRFRAMES, *SCOUTS):
        a, b = before.read(uid), after.read(uid)
        assert b == dict(a, Modules=b["Modules"], VitesseCombat=b["VitesseCombat"],
                         NameInMenuToken=b["NameInMenuToken"] if uid in DUAL else a["NameInMenuToken"])
        old, new = dict(a["Modules"]), dict(b["Modules"])
        allowed = {"WeaponManager"}
        if uid in AIRFRAMES:
            allowed.update(("Damage", "Visibility", "ScannerConfiguration", "MouvementHandler", "Fuel"))
        assert old.keys() == new.keys() and all(old[k] == new[k] for k in old if k not in allowed)
    for uid in SCOUTS:
        assert before.read(uid)["VitesseCombat"] == after.read(uid)["VitesseCombat"]
        a, b = (module(d, uid, "WeaponManager") for d in (before, after))
        assert b == dict(a, TurretDescriptorList=b["TurretDescriptorList"])
        for src, dst in zip(a["TurretDescriptorList"], b["TurretDescriptorList"], strict=True):
            t, u = before.read(src["ref"]), after.read(dst["ref"])
            assert u == dict(t, MountedWeaponDescriptorList=u["MountedWeaponDescriptorList"])
            for x, y in zip(t["MountedWeaponDescriptorList"], u["MountedWeaponDescriptorList"], strict=True):
                if x != y:
                    m = before.read(x["ref"])
                    assert m["Ammunition"]["ref"] == INVENTORY
                    assert after.read(y["ref"]) == dict(m, Ammunition={"ref": report["light_stock"]})


def update_tags(index, report):
    """Update the runtime index after every legacy ammunition pass has run."""
    by_id = {row["id"]: row for row in index["ammo"]}
    for aid in (147097, 147099):
        tags = by_id[aid]["tags"]
        assert "FPV_PAYLOAD" in tags
        if "TOP_ATTACK" not in tags:
            tags.append("TOP_ATTACK")
    if "TOP_ATTACK" in by_id[127468]["tags"]:
        by_id[127468]["tags"].remove("TOP_ATTACK")
    stock = dict(by_id[INVENTORY], id=report["light_stock"], guid=LIGHT_STOCK, name="Light FPV stock")
    if stock["id"] in by_id:
        assert by_id[stock["id"]] == stock
    else:
        assert all(row["guid"] != LIGHT_STOCK for row in index["ammo"])
        index["ammo"].append(stock)
    target, = [v for v in index["targets"] if v["id"] == LIGHT]
    target["tags"] = ["FPV", "PLAYER_CONTROL", "TARGETABLE", "VARIABLE_PAYLOAD"]
    index["counts"] = dict(Counter(t for row in index["ammo"] for t in row["tags"]))


def operator_header(d, source):
    """Use the SEAL's dual-purpose body for the US operator, not a single HE shop card."""
    ids = {d.read(i)["DescriptorId"]: i for i in (*OPERATORS, *AIRFRAMES)}
    seen = set()

    def guid(i):
        return "{" + ",".join(map(str, bytes.fromhex(d.read(i)["DescriptorId"]))) + "}"

    def company(uid):
        return module(d, uid, "CompanyUnit")["CompanyDescriptor"]["ref"]

    def row(m):
        uid, drone = (ids[bytes(map(int, s.split(","))).hex()] for s in m.group(1, 2))
        assert uid not in seen and uid in OPERATORS
        seen.add(uid)
        assert int(m[4]) == OPERATORS[uid][0]
        assert "{" + m[3] + "}" == guid(company(drone))
        if uid == 155677:
            assert drone in (155503, 127439)
            drone = 127439
        assert drone in DUAL and (drone == LIGHT) == (uid in SCOUTS)
        return "Operator{" + ",".join((guid(uid), guid(drone), guid(company(drone)), m[4])) + "},"

    text = re.sub(r"^Operator\{\{([\d,]+)\},\{([\d,]+)\},\{([\d,]+)\},(\d+)\},$", row, source, flags=re.M)
    assert seen == OPERATORS.keys()
    return text
