"""Bind the active-smoke ability to one native, non-firing ammunition reserve."""

from collections import Counter
import re
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.aps import APSEditor

SLOT = 28
MORTAR = 89034  # VTT-323 120 mm HE. SupplyCost is per shot, not per burst.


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
        elif c["smoke"] in (3, 6, 8, 16) or (c["smoke"] == 2 and c.get("rotary")):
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
