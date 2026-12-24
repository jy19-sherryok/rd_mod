"""One infantry-only protection tier and a non-firing equipment marker."""
import copy
from pathlib import Path
import struct

from awacs.build_data import body

ART = Path(__file__).resolve().parents[3] / "build/riot"
ID = "L_WUJING20"
SHIELD = "Riot Shield"
TIER = 113244
TABLE = 112746
LIGHT = struct.unpack("<f", struct.pack("<f", .1))[0]


def squad(recipe):
    primary, shield = recipe["layout"]
    assert shield == SHIELD
    return dict(
        id=ID, platform="CHI_WUJING20", **recipe,
        donor=18880, photo="wujing", domain="ground", branch="INF", role="INFANTRY",
        tags=[], smoke=0, passenger=True, soldiers=["SRIOT", "SRIOT"],
        slots=[dict(label=primary, stock=1600), dict(label=shield, stock=0)],
    )


def protection(e, modules, clone):
    d = e.db
    assert d.read(TIER)["BaseBlindage"] == 1
    # Refuse to repurpose this column if a later baseline already uses it.
    ref = struct.pack("<III", 0xbbbbbbbb, TIER, d.c.index(d.cls(TIER)))
    assert not any(ref in obj for obj in d.o)
    rows = copy.deepcopy(d.read(TABLE)["Values"])
    for kind, values in rows:
        assert values[1] == 0
        values[1] = {0: LIGHT, 1: .5}.get(kind, values[2])
    e.patch(TABLE, Values=rows)
    common = d.read(body(d, modules["Damage"]))["CommonDamageDescriptor"]["ref"]
    base = d.read(common)["BlindageProperties"]["ref"]
    sides = {k: e.ref(TIER) for k in d.read(base) if k.startswith("ArmorDescriptor")}
    assert len(sides) == 4
    armor = clone(base, "shield", **sides)
    return e.ref(clone(common, "protected", BlindageProperties=e.ref(armor)))


def stations(d, turrets, stocks, clone, ref):
    # Both native SMG modes share a counter and a button. Drop the RPG and MG.
    rifle, support = (t["ref"] for t in turrets)
    pair = [ref(clone(x["ref"], f"smg/{j}", Ammunition=ref(82699+j)))
            for j, x in enumerate(d.read(rifle)["MountedWeaponDescriptorList"])]
    assert len(pair) == 2
    source = d.read(support)["MountedWeaponDescriptorList"][0]["ref"]
    marker = clone(source, "plate", Ammunition=ref(128069), SalvoStockIndex=1,
                   SalvoStockIndex_ForInterface=1, TirEnMouvement=True)
    stocks[1:3] = [0, -1]
    return [ref(clone(rifle, "qcq", MountedWeaponDescriptorList=pair)),
            ref(clone(support, "equipment", MountedWeaponDescriptorList=[ref(marker)]))]


def tune(e, aid, path, changes, labels, blank):
    src = e.db.read(aid)
    if aid == 128069:
        # The armory divides by the salvo grouping even with zero inventory
        # (131545, 0xdb2e71). Keep divisors positive. No rounds or targets exist.
        # Long intervals make the integral RPM readout zero. Avoid AoE and STAT.
        labels[blank] = " ".encode("utf-16le")
        changes.update(TypeArme=blank.hex(), TypeName=blank.hex(), Caliber=blank.hex(),
                       Puissance=0., Arme=0, SupplyCost=1, NbTirParSalves=2,
                       AffichageMunitionParSalve=1, NbrProjectilesSimultanes=1,
                       TempsEntreDeuxTirs=600., TempsEntreDeuxSalves=600.,
                       InterdireTirReflexe=True, TirReflexe=False)
        assert not any(v for k, v in src.items() if k.startswith("Portee"))
        return
    assert aid in (82699, 82700)
    h = e.clone(src["HitRollRule"]["ref"], path+"accuracy")
    static, moving = (.30, .20) if aid == 82699 else (.60, .50)
    e.patch(h, HitProbability=static, HitProbabilityWhileMoving=moving)
    changes.update(HitRollRule=e.ref(h), TempsEntreDeuxSalves=4., TempsDeVisee=.5)


def verify(d, card):
    u = d.read(card["unit"])
    assert u["MaxPacks"] == 2 and u["MaxDeployableAmount"] == [0, 20, 0, 0, 0]
    assert u["ProductionPrice"][0] == 10 and u["MotherCountry"] == "CHI"
    users = []
    for i in range(len(d.o)):
        if d.cls(i) != "TUniteAuSolDescriptor":
            continue
        m = dict(d.read(i)["Modules"])
        if "GroupeCombat" not in m:
            continue
        common = d.read(body(d, m["Damage"]))["CommonDamageDescriptor"]["ref"]
        armor = d.read(d.read(common)["BlindageProperties"]["ref"])
        tiers = [d.read(v["ref"])["BaseBlindage"] for k, v in armor.items()
                 if k.startswith("ArmorDescriptor")]
        assert tiers == [1 if i == card["unit"] else 2]*4, (i, tiers)
        if 1 in tiers:
            users.append(i)
    assert users == [card["unit"]]
    assert {k: x[1] for k, x in d.read(TABLE)["Values"] if x[1]} == {
        0: LIGHT, 1: .5, 3: 1., 4: 1.}
    primary, close, marker = card["equipment"]
    assert [primary["source"], close["source"]] == [82699, 82700]
    assert marker["slot"] == 1 and marker["label"] == SHIELD
    a = d.read(marker["ammo"])
    assert a["AffichageMenu"] and a["InterdireTirReflexe"] and not a["TirReflexe"]
    assert not any(v for k, v in a.items() if k.startswith("Portee"))
    assert all(a[k] == 0 for k in ("PhysicalDamages", "SuppressDamages", "Puissance", "Arme"))
    assert all(a[k] > 0 for k in ("SupplyCost", "NbTirParSalves",
               "NbrProjectilesSimultanes", "AffichageMunitionParSalve"))
    assert 60 / min(a["TempsEntreDeuxTirs"], a["TempsEntreDeuxSalves"]) < .5
    assert not any(d.read(a["HitRollRule"]["ref"]).values())
    assert card["stocks"][:3] == [20, 0, -1]
