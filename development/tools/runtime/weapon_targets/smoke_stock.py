"""Bind the active-smoke ability to one native, non-firing ammunition reserve."""

from collections import Counter
import re
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.aps import APSEditor

SLOT = 28
MORTAR = 89034  # VTT-323 120 mm HE. SupplyCost is per shot, not per burst.


def managers(db):
    """Include copies sharing a manager, naval variants and stock smoke retrofits."""
    for uid in range(len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        mods = dict(db.read(uid)["Modules"])
        if "CommandManager" in mods:
            assert db.read(body(db, mods["Position"])).get("MustUpdateZoneIndice"), uid
        if "WeaponManager" in mods:
            yield uid, body(db, mods["WeaponManager"])


def isolate(packed, report):
    """Final pass after weapon, landing, airborne and special infantry copies."""
    e = APSEditor(packed)
    d = e.db
    ammo = {report["smoke_stock"]["ammo"], report["fleet"]["ammo"]}
    for aid in ammo:
        a = d.read(aid)
        assert a["InterdireTirReflexe"] and not a["TirReflexe"] and not a["AffichageMenu"]
        assert not any(v for k, v in a.items() if k.startswith("PorteeMaximale"))
    # Reuse the tested Z-10 smoke-only carrier, which has no targeting channels.
    z10, = [c["unit"] for c in report["china"]["cards"] if c["name"] == "Z-10 AT"]
    template = d.read(body(d, dict(d.read(z10)["Modules"])["WeaponManager"]))["TurretDescriptorList"][-1]["ref"]
    assert d.cls(template) == "TTurretUnitDescriptor"
    assert len(d.read(template)["MountedWeaponDescriptorList"]) == 1
    unique = dict.fromkeys(wid for _, wid in managers(d))
    carriers = {}
    changed = {}
    for wid in unique:
        w = d.read(wid)
        groups = w.get("TurretDescriptorList", [])
        used = set()
        for g in groups:
            t = d.read(g["ref"])
            used.add(t.get("TagIndex", 0))
            for field in ("TargetPositionPhysicalPropertyName", "FlyingTimeAndHitPhysicalPropertyName"):
                if match := re.search(r"(\d+)$", t.get(field, "")):
                    used.add(int(match[1]))
        for g in groups:
            tr = g["ref"]
            t = d.read(tr)
            mounts = t["MountedWeaponDescriptorList"]
            stock = [m for m in mounts if d.read(m["ref"]).get("SalvoStockIndex") == SLOT]
            if not stock:
                continue
            hidden, = stock
            m = d.read(hidden["ref"])
            assert m["Ammunition"]["ref"] in ammo and m["SalvoStockIndex_ForInterface"] == -1
            if len(mounts) == 1:
                continue
            assert wid not in changed and w["Salves"][SLOT] > 0
            # Never renumber a firing group, change a shooter, or expose a new
            # weapon. A common immutable carrier suffices for each free channel.
            infantry = d.cls(tr) == "TTurretInfanterieDescriptor"
            index = next(n for n in range(4, 15) if n not in used)
            key = (infantry, hidden["ref"], index)
            if key not in carriers:
                if infantry:
                    fields = dict(TargetPositionPhysicalPropertyName=f"TargetPositionTurret{index}",
                                  FlyingTimeAndHitPhysicalPropertyName=f"FlyingTimeAndHit{index}")
                else:
                    fields = dict(Tag=f"tourelle{index}", TagIndex=index)
                carrier = e.clone(tr if infantry else template, f"smoke/isolated/{key}")
                e.patch(carrier, MountedWeaponDescriptorList=[hidden], **fields)
                carriers[key] = e.ref(carrier)
            e.patch(tr, MountedWeaponDescriptorList=[a for a in mounts if a != hidden])
            e.patch(wid, TurretDescriptorList=groups + [carriers[key]])
            changed[wid] = tr
    result, db = e.finish()
    for uid, wid in managers(db):
        w = db.read(wid)
        assert w.get("Salves") == d.read(wid).get("Salves")
        for g in w.get("TurretDescriptorList", []):
            mounts = db.read(g["ref"])["MountedWeaponDescriptorList"]
            if any(db.read(m["ref"]).get("SalvoStockIndex") == SLOT for m in mounts):
                assert len(mounts) == 1, uid
        if wid in changed:
            old = d.read(wid)["TurretDescriptorList"]
            assert w["TurretDescriptorList"][:-1] == old
            for g in old:
                tr = g["ref"]
                before = d.read(tr)["MountedWeaponDescriptorList"]
                expected = [m for m in before if d.read(m["ref"]).get("SalvoStockIndex") != SLOT]
                assert db.read(tr)["MountedWeaponDescriptorList"] == expected
    return result, db


def capacities(d, report):
    text = (ROOT / "development/tools/runtime/smoke_self/unit_registry.h").read_text()
    guids = {}
    for key, n in [("Land", 8), ("Heli", 2)]:
        section = text.split("k" + key + "Guids{{", 1)[1].split("}};", 1)[0]
        for row in section.splitlines():
            if "0x" in row:
                guid = "".join(re.findall("0x(..)", row))
                assert len(guid) == 32
                guids[guid] = n
    result = {20268: 16, report["c625"]["unit"]: report["c625"]["smoke"]}
    for i in range(len(d.o)):
        if d.cls(i) != "TUniteAuSolDescriptor":
            continue
        u = d.read(i)
        if u["DescriptorId"] in guids:
            result[i] = guids[u["DescriptorId"]]
        if u.get("ClassNameForDebug") == "Unit_RD_EW_SX250":
            result[i] = 8
    for c in report["china"]["cards"] + report.get("strait",{}).get("cards",[]):
        if c["donor"] == 134901:
            result[c["unit"]] = report["c625"]["smoke"]
        elif c["smoke"] in (2, 3, 4, 6, 8, 16):
            result[c["unit"]] = c["smoke"]
    for card in report.get("airdrop", {}).get("cards", []):
        if "production" in card and card["donor"] in result:
            result[card["unit"]] = result[card["donor"]]
    return result


def prepare(e, report):
    cost = e.db.read(MORTAR)["SupplyCost"]
    aid = e.patch(
        e.clone(127793, "smoke/reserve"),
        AffichageMenu=False,
        SupplyCost=cost,
        InterdireTirReflexe=True,
    )
    report["smoke_stock"] = dict(ammo=aid, slot=SLOT, cost=cost)


def apply(packed, report):
    e = APSEditor(packed)
    d = e.db
    reserve = report["smoke_stock"]
    hidden = e.ref(
        e.patch(
            e.clone(61516, "smoke/mount"),
            Ammunition=e.ref(reserve["ammo"]),
            SalvoStockIndex=SLOT,
            SalvoStockIndex_ForInterface=-1,
            TirContinu=False,
        )
    )
    donor = dict(d.read(127538)["Modules"])["WeaponManager"]
    dummy = d.read(body(d, donor))["TurretDescriptorList"][0]["ref"]
    inert = e.ref(
        e.patch(e.clone(dummy, "smoke/inert"), MountedWeaponDescriptorList=[hidden])
    )
    units = capacities(d, report)
    for i, n in units.items():
        mods = dict(d.read(i)["Modules"])
        key = f"smoke/{i}/"
        wm = mods.get("WeaponManager")
        w = d.read(body(d, wm)) if wm else {}
        stocks = list(w.get("Salves", [-1] * 29))
        assert len(stocks) == 29 and stocks[SLOT] < 0, i
        stocks[SLOT] = n
        turrets = list(w.get("TurretDescriptorList", []))
        flags = {}
        if turrets:
            t = turrets[-1]["ref"]
            mounts = d.read(t)["MountedWeaponDescriptorList"]
            assert all(
                d.read(m["ref"]).get("SalvoStockIndex", 0) != SLOT for m in mounts
            )
            turrets[-1] = e.ref(
                e.patch(
                    e.clone(t, key + "turret"),
                    MountedWeaponDescriptorList=mounts + [hidden],
                )
            )
        else:
            turrets = [inert]
            flags.update(HasMainSalvo=False, SalvoIsMainSalvo=[])
        mods["WeaponManager"] = e.ref(
            e.selector(
                (wm or donor)["ref"],
                key + "manager",
                Salves=stocks,
                TurretDescriptorList=turrets,
                **flags,
            )[0]
        )
        e.patch(i, Modules=list(mods.items()))
    return e.finish(), units


def verify(packed, actual, report):
    # Replay this last layer byte-for-byte. Other verifiers inspect the input
    # graph so that adding a reserve never weakens their exact weapon checks.
    (rebuilt, d), units = apply(packed, report)
    assert rebuilt == actual
    r = report["smoke_stock"]
    ammo = d.read(r["ammo"])
    assert r["cost"] == ammo["SupplyCost"] == d.read(MORTAR)["SupplyCost"] == 120
    assert (
        not ammo["AffichageMenu"]
        and not ammo["TirReflexe"]
        and ammo["AffichageMunitionParSalve"] == 1
    )
    assert not any(v for k, v in ammo.items() if k.startswith("PorteeMaximale"))
    for i, n in units.items():
        wm = d.read(body(d, dict(d.read(i)["Modules"])["WeaponManager"]))
        mounts = [
            d.read(m["ref"])
            for t in wm["TurretDescriptorList"]
            for m in d.read(t["ref"])["MountedWeaponDescriptorList"]
        ]
        (sm,) = [m for m in mounts if m.get("SalvoStockIndex") == SLOT]
        assert (
            sm["Ammunition"]["ref"] == r["ammo"]
            and sm["SalvoStockIndex_ForInterface"] == -1
            and wm["Salves"][SLOT] == n
        )
    print("PASS smoke supply", len(units), Counter(units.values()), flush=True)
    return units
