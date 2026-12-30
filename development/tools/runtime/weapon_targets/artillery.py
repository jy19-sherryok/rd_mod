"""Apply the ground fire-support recipe to an integrated gameplay member."""
from collections import defaultdict
import json
import struct

from airborne_ew.build_data import token
from fpv.build_data import ROOT
from weapon_targets import artillery_guidance, chi46
from weapon_targets.aps import APSEditor
from weapon_targets.naval_salvos import game, installed_racks


RECIPE = json.loads((ROOT / "development/mod/artillery.json").read_bytes())
LABELS = {token("artillery/" + name): name for name in ("122mm HE", "370mm")}
# Both extra cards use the complete weapon manager of the indicated parent.
SHARED = {1218: (1291, "PLL-05"), 1516: (1814, "M777A2")}
RADIUS = ("RadiusSplashPhysicalDamages", "RadiusSplashSuppressDamages")
SPREAD = ("DispersionAtMinRange", "DispersionAtMaxRange")
RANGE = ("PorteeMinimale", "PorteeMaximale")


def envelope(group, p):
    """Interpolate the M26 and M39 anchors and snap to a 175 m display step."""
    anchors = RECIPE["anchors"]
    gun, rocket, strike = (anchors[k] for k in ("gun", "rocket", "strike"))
    maximum = strike["range_m"][1]
    if group == "guns":
        high = 175 * round(p["km"] * gun["range_m"][1] / gun["km"] / 175)
        return high / 10, high
    if group == "rockets":
        km, mid = p["km"], rocket["range_m"][1]
        if km <= rocket["km"]:
            high = km * mid / rocket["km"]
        else:
            fraction = (km - rocket["km"]) / (strike["km"] - rocket["km"])
            high = mid + (maximum - mid) * min(fraction, 1)
        maximum = 175 * round(high / 175)
    return p["min"], maximum


def recipes():
    specs = {}
    for group in ("guns", "rockets", "strikes"):
        for name, p in RECIPE[group].items():
            low, high = envelope(group, p)
            assert 0 < low < high and p["speed"] > 0 and p["aim"] > 0
            assert sum(key in p for key in ("dispersion", "hit_pct", "error_m")) == 1
            if "error_m" in p:
                assert 0 < p["error_m"] < low and game(high) / p["speed"] < 180
            if "dispersion" in p:
                near, far = p["dispersion"]
                assert 0 < near <= far
            for sid in p["cards"]:
                assert sid not in specs
                both = p.get("double_pod") == sid
                # Fire a full rack of rockets, but only one guided missile per salvo.
                salvo = p.get("salvo", 1) * (2 if both and group == "rockets" else 1)
                stock = p["rounds"] * (2 if both else 1)
                specs[sid] = dict(p, profile=name, low=low, high=high, salvo=salvo, stock=stock)
    return specs


def check_anchors(db, racks):
    for row in RECIPE["anchors"].values():
        aid = row["ammo"]
        (wm, slot), = [(w, s) for u, _, w, _, _, a, s in racks if u == row["unit"] and a == aid]
        a = db.read(aid)
        assert a["TirIndirect"] and a["TempsDeVisee"] == 10 and a["FX_vitesse_de_depart"] == 55000
        assert [a[k] for k in RANGE] == list(map(game, row["range_m"]))
        assert [a[k] for k in SPREAD] == list(map(game, row["dispersion_m"]))
        assert a["Arme"] == row["arme"] and a["PhysicalDamages"] == row["physical"]
        assert a["SuppressDamages"] == row["suppression"]
        assert db.read(wm)["Salves"][slot] * a["NbTirParSalves"] == row["rounds"]


def payload(db, key):
    spec = RECIPE["damage"][key]
    a = db.read(spec["retail"])
    # M39 supplies the suppression reference for unitary strikes, never its AP class.
    physical = spec.get("he", a["PhysicalDamages"])
    radii = list(map(game, spec["radii_m"])) if "radii_m" in spec else [a[k] for k in RADIUS]
    return dict(PhysicalDamages=float(physical),
                SuppressDamages=float(spec.get("suppression", a["SuppressDamages"])),
                RayonPinned=a["RayonPinned"], **dict(zip(RADIUS, radii, strict=True)))


def fields(db, a, p, secondary):
    smoke = secondary and not p.get("illum")
    changes = dict(PorteeMinimale=game(p["low"]), PorteeMaximale=game(p["high"]),
                   TempsDeVisee=p["aim"] * (.5 if smoke else 1.),
                   FX_vitesse_de_depart=float(p["speed"]),
                   NbTirParSalves=p["salvo"], AffichageMunitionParSalve=p["salvo"])
    if "dispersion" in p:
        spread = p["dispersion"]
        if smoke:
            # G6 smoke has 70 m more dispersion. Keep the old gun's larger spread.
            spread = [max(175, v + 70) for v in spread]
        changes.update(zip(SPREAD, map(game, spread), strict=True))
    elif "error_m" in p:
        # Only the managed trajectory may displace the ordered coordinate.
        assert a["AngleDispersion"] == a[SPREAD[0]] == a[SPREAD[1]] == 0
        changes.update(chi46.cruise_sea_ranges(changes))
    else:
        assert not any(k in a for k in SPREAD) and 0 < p["hit_pct"] <= 100
    if secondary:
        assert a.get("SmokeDescriptor") and not a.get("PhysicalDamages")
        if smoke:
            assert not a.get("SuppressDamages")
    else:
        profile = RECIPE["damage"][p["damage"]]
        cluster = p["damage"] in ("M26", "300CLU", "370CLU")
        assert bool(a.get("IsSubAmmunition")) == cluster
        assert a["Arme"] == (db.read(profile["retail"])["Arme"] if cluster else 3)
        changes.update(payload(db, p["damage"]))
    if p.get("illum"):
        changes["Caliber"] = db.read(81269)["Caliber"]
        if not secondary:
            changes["Name"] = token("artillery/122mm HE").hex()
    elif p["damage"] in ("370R", "370CLU"):
        changes["Caliber"] = token("artillery/370mm").hex()
    elif p["damage"] == "300R":
        changes["Caliber"] = db.read(81934)["Caliber"]
    return changes


def plan(db, report):
    """Resolve every card through the deck serializer and verify all actual users."""
    specs = recipes()
    catalog = db.read(report["c625"]["serializer"])
    ids = {side: dict(catalog[side + "UnitIds"]) for side in ("Pact", "Otan")}

    def unit(sid):
        return ids["Pact" if sid < 1500 else "Otan"][sid]["ref"]

    cards = {c["serializer_id"]: c for k in ("china", "strait") for c in report[k]["cards"]
             if c["role"] in ("SPG", "MLRS", "HEAVY_MISSILE_TEL")
             and any(db.read(m["ammo"]).get("TirIndirect") for m in c["equipment"])}
    assert specs.keys() == cards.keys(), specs.keys() ^ cards.keys()
    m57, = cards[1519]["equipment"]
    assert m57["name"] == "M57 ATACMS"
    racks = list(installed_racks(db))
    check_anchors(db, racks)
    managers, users, mounts = defaultdict(set), defaultdict(set), defaultdict(list)
    for u, _, w, _, m, aid, slot in racks:
        managers[w].add(u)
        users[aid].add(u)
        mounts[u].append((w, m, aid, slot))
    rules = defaultdict(set)
    for i in range(len(db.o)):
        if db.cls(i) == "TAmmunition":
            rules[db.read(i).get("HitRollRule", {}).get("ref")].add(i)
    cruise = {row["ammo"]: row for row in report["chi46"]["ground"]}
    speeds, edits, rows = {}, {}, []
    for sid, p in specs.items():
        c, uid = cards[sid], unit(sid)
        assert uid == c["unit"] and c["name"] == db.read(uid)["AliasName"]
        owners = {uid}
        if sid in SHARED:
            extra, label = SHARED[sid]
            assert db.read(unit(extra))["AliasName"] == label
            owners.add(unit(extra))
        weapons = [m for m in c["equipment"] if db.read(m["ammo"]).get("TirIndirect")]
        assert {x[2] for x in mounts[uid] if db.read(x[2]).get("TirIndirect")} == {w["ammo"] for w in weapons}
        with_smoke = c["name"].endswith(" SMK")
        assert len(weapons) == 1 + int(with_smoke or p.get("illum", False))
        smoke = p["smoke"] if with_smoke else 0
        card_stocks = list(c["stocks"])
        for index, item in enumerate(weapons):
            aid = item["ammo"]
            a = db.read(aid)
            (wm, mount, _, slot), = [x for x in mounts[uid] if x[2] == aid]
            assert managers[wm] == users[aid] == owners and min(wm, aid) > 134000
            assert slot == item.get("slot", item["stock"])
            if db.read(mount).get("SalvoStockIndex_ForInterface", 0) != slot:
                assert with_smoke and index and mount > 134000 and slot == 1
                edits[mount] = {"SalvoStockIndex_ForInterface": slot}
            assert slot == (0 if not index or p.get("illum") else (1 if sid < 1500 else 2))
            assert a["NbrProjectilesSimultanes"] == 1 and aid not in edits
            count = smoke if index and with_smoke else p["stock"] - smoke
            assert count > 0 and count % p["salvo"] == 0
            stock = edits.setdefault(wm, {"Salves": list(db.read(wm)["Salves"])})["Salves"]
            assert stock[slot] > 0 and db.read(wm)["Salves"][slot] == c["stocks"][slot]
            assert {x[2] for x in mounts[uid] if x[3] == slot} <= {v["ammo"] for v in weapons}
            stock[slot] = count // p["salvo"]
            card_stocks[slot] = stock[slot]
            item["stock" if "slot" in item else "count"] = count
            if p.get("illum") and not index:
                item["label"] = "122mm HE"
            edits[aid] = fields(db, a, p, index)
            if p["profile"] == "DF-17":
                edits[aid]["Caliber"] = db.read(m57["ammo"])["Caliber"]  # INS replaces donor 227 mm.
            if "hit_pct" in p:
                rule = a["HitRollRule"]["ref"]
                assert rules[rule] == {aid} and rule > 134000
                prob, = struct.unpack("<f", struct.pack("<f", p["hit_pct"] / 100))
                edits[rule] = dict(HitProbability=prob)
                speeds[aid] = p["speed"]
            if "error_m" in p:
                row = cruise.pop(aid)
                assert row["unit"] == uid and count == 2 and row["delay"] == a["TempsEntreDeuxTirs"] * 5
                row.update(minimum=p["low"], maximum=p["high"], speed=p["speed"], error_m=p["error_m"])
            rows.append(dict(card=sid, name=c["name"], unit=uid, owners=sorted(owners), profile=p["profile"],
                             ammo=aid, manager=wm, slot=slot, rounds=count, salvo=p["salvo"]))
        c["stocks"] = card_stocks
    assert not cruise
    return edits, speeds, rows


def apply(raw, report):
    """Return a new member and synchronize the corresponding in-memory manifest."""
    if not __debug__:
        raise RuntimeError("Enable archive validation")
    e = APSEditor(raw)
    edits, speeds, rows = plan(e.db, report)
    for aid, mid in artillery_guidance.apply(e, report, speeds).items():
        edits[aid]["MissileDescriptor"] = e.ref(mid)
    changed = {}
    for i, wanted in edits.items():
        old = e.db.read(i)
        delta = {k: v for k, v in wanted.items() if old.get(k) != v}
        if delta:
            e.patch(i, **delta)
            changed[i] = old | delta
    result, db = e.finish() if e.changes else (raw, e.db)
    assert {i for i, obj in enumerate(e.db.o) if obj != db.o[i]} == changed.keys()
    for i, expected in changed.items():
        assert db.read(i) == expected, i
    artillery_guidance.verify(db, report, speeds)
    for row in rows:
        ammo = db.read(row["ammo"])
        stock = db.read(row["manager"])["Salves"][row["slot"]]
        assert ammo["AffichageMunitionParSalve"] == ammo["NbTirParSalves"] == row["salvo"]
        assert stock * row["salvo"] == row["rounds"]
    report.update(artillery=rows, combat_tested=False)
    if "artillery" not in report["components"]:
        report["components"].append("artillery")
    return result, db
