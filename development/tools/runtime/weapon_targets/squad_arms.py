"""Apply one infantry revision to an intact RD0566 gameplay graph."""
from collections import Counter, defaultdict
import json
from math import isclose

from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets import modern_mg
from weapon_targets.elite_fire import ELITE, MOUNTS, slot
from weapon_targets.naval_salvos import (
    AIM, BURST, DISPLAY, LOW, PROJECTILE, RELOAD, SEA, game, installed_racks,
)
from weapon_targets.strait import Private

CONFIG = ROOT / "development/mod/squad_arms.json"
LAND, MIN, SEA_MIN = "PorteeMaximale", "PorteeMinimale", "PorteeMinimaleBateaux"
INTERVAL = "TempsEntreDeuxTirs"
HIT = ("HitProbability", "HitProbabilityWhileMoving")
TRAINING = {ELITE: "elite", "5593495d19619c07": "shock",
            "d6173d5c19619c07": "regular", "de644d5719619c07": "militia"}
BOUNDARY = 130
TAGS = ("weapon_effet_tag1", "weapon_effet_tag3")


def profile(db, cfg, family, pair, override):
    """Read the two native ammunition records. Never multiply the 130 sentinel."""
    normal, close = (db.read(i) for i in pair)
    typ = cfg["types"]["assault" if family == "compact" else family]
    assert normal["TypeArme"] == close["TypeArme"] == typ
    assert normal[MIN] == close[LAND] == BOUNDARY and not close.get(MIN)
    assert normal[LAND] == normal[LOW] and not close.get(LOW)
    assert all(normal[k] == close[k] for k in (BURST, INTERVAL, RELOAD, AIM, "SuppressDamages"))
    assert all(a["PhysicalDamages"] == 1 and not a.get("Arme") and a["AffecteParNombre"]
               and not a.get("EfficaciteSelonPortee") for a in (normal, close))
    chances = []
    for ammo in (normal, close):
        roll = db.read(ammo["HitRollRule"]["ref"])
        chances.append([round(roll[k] * 100) + cfg["accuracy_points"] for k in HIT])
    shots = normal[BURST]
    fields = {"TypeArme": typ, BURST: shots, "SupplyCost": shots, DISPLAY: shots * 10,
              INTERVAL: normal[INTERVAL], "TempsEntreDeuxFx": normal[INTERVAL],
              RELOAD: override.get("reload", normal[RELOAD]), AIM: override.get("aim", normal[AIM]),
              "SuppressDamages": normal["SuppressDamages"]}
    return normal[LAND] * cfg["range_factor"], fields, override.get("accuracy", chances)


def _roster(db, meta):
    roster = set(meta["modern_guns"]["infantry"])
    arsenal = set(meta["modern_guns"]["ammo"])
    assert len(roster) == 70 and len(arsenal) == 174 and min(arsenal) >= 126019
    assert not arsenal.intersection(a for a, _ in meta["ew_balance"]["ammo"])
    cards = {c["unit"]: c for side in ("china", "strait") for c in meta[side]["cards"] if c["unit"] in roster}
    assert cards.keys() == roster
    # The first four carried variants predate the lift card registry.
    parents = {c["unit"]: c["donor"] for c in meta["lift"]["cards"]}
    parents.update({162647: 135585, 162654: 135624, 162661: 135706, 162668: 135665})
    racks = defaultdict(list)
    owners = defaultdict(set)
    for uid, _, wm, turret, mount, aid, stock in installed_racks(db):
        for oid in (wm, turret, aid):
            owners[oid].add(uid)
        if aid not in arsenal:
            continue
        assert "GroupeCombat" in dict(db.read(uid)["Modules"])
        parent = parents.get(uid, uid)
        assert parent in roster and min(wm, turret, mount) >= 126019
        racks[parent].append((uid, wm, turret, mount, aid, stock))
    assert racks.keys() == roster
    for parent, items in racks.items():
        units = {x[0] for x in items}
        assert parent in units
        for _, wm, turret, _, aid, _ in items:
            assert owners[aid] == units and owners[wm] <= units and owners[turret] <= units
    assert {i for items in racks.values() for *_, i, _ in items} == arsenal
    return cards, racks


def _primary(editor, cfg, card, racks, names, tags):
    db = editor.db
    uid = card["unit"]
    # The engineer's first slot is a tool. Never use a fixed slot number.
    guns = [(u, w, t, m, a, s) for u, w, t, m, a, s in racks
            if names[db.read(a)["Name"]] in cfg["models"]]
    base = [(m, a) for u, _, _, m, a, _ in guns if u == uid]
    assert len(base) in (1, 2)
    mount, aid = base[0]
    source = db.read(aid)
    model = names[source["Name"]]
    stock, = {s for *_, s in guns}
    assert source[MIN] == BOUNDARY and source["AffecteParNombre"]
    assert len(guns) == len(base) * len({u for u, *_ in racks})
    for _, _, turret, mid, ammo, _ in guns:
        assert [r["ref"] for r in db.read(turret)[MOUNTS]] == [m for m, _ in base]
        m = db.read(mid)
        assert (mid, ammo) in base and m["TirEnMouvement"] and slot(m) == stock
        assert m["EffectTag"] == TAGS[base.index((mid, ammo))]
        assert db.read(ammo)["Name"] == source["Name"] and not db.read(ammo).get(PROJECTILE)
        assert tags[ammo]["tags"] == ["UNSPECIFIED", "DIRECT"]
    mods = dict(db.read(uid)["Modules"])
    level = TRAINING[db.read(body(db, mods["TypeUnit"]))["Training"]]
    family = "compact" if uid in cfg["compact_roles"] else cfg["models"][model]
    special = cfg["overrides"].get(str(uid), {})
    assert special.get("model", model) == model
    pair = special["pair"] if special else cfg["profiles"][family][level]
    reach, common, accuracy = profile(db, cfg, family, pair, special)
    previous = card["stocks"][stock]
    total = previous * source[DISPLAY]
    count = round(total / common[DISPLAY])
    rounds = count * common[DISPLAY]
    assert count > 0 and abs(total - rounds) <= common[DISPLAY] / 2
    for w in {w for _, w, *_ in guns}:
        assert db.read(w)["Salves"][stock] == previous
        if previous != count:
            salves = editor.changes.setdefault(w, {}).setdefault("Salves", list(db.read(w)["Salves"]))
            salves[stock] = count
    card["stocks"][stock] = count
    items = [item for item in card["equipment"] if item["ammo"] in {a for _, a in base}]
    assert len(items) == len(base)
    for item in items:
        field = "count" if "count" in item else "stock"
        assert item[field] == total
        item[field] = rounds

    key = f"squad-arms/{uid}"
    if len(base) == 1:
        close = editor.clone(aid, key + "/near")
        extra = editor.clone(mount, key + "/mount")
        editor.patch(extra, Ammunition=editor.ref(close), EffectTag=TAGS[1])
        for turret in {t for _, _, t, *_ in guns}:
            editor.patch(turret, MountedWeaponDescriptorList=[editor.ref(mount), editor.ref(extra)])
        tags[close] = dict(tags[aid], id=close, guid=editor.changes[close]["DescriptorId"])
        # Mirror the existing two-record Chinese equipment convention. The
        # second reference shares the stock; it never adds another magazine.
        card["equipment"].insert(card["equipment"].index(items[0]) + 1,
                                 dict(items[0], ammo=close, source=aid))
    else:
        close = base[1][1]

    for idx, target in enumerate((aid, close)):
        # Private roll objects avoid editing any shared hit or critical rolls.
        rule = editor.clone(source["HitRollRule"]["ref"], key + f"/roll/{idx}")
        editor.patch(rule, **{k: v / 100 for k, v in zip(HIT, accuracy[idx], strict=True)})
        lo, hi = (0, BOUNDARY) if idx else (BOUNDARY, reach)
        fields = dict(common, HitRollRule=editor.ref(rule))
        fields.update({MIN: lo, LAND: hi, LOW: 0 if idx else reach})
        # Only the police had a ship channel. Do not enable one for 69 other squads.
        fields.update({SEA_MIN: lo if source.get(SEA) else 0, SEA: hi if source.get(SEA) else 0})
        editor.patch(target, **fields)
    return dict(unit=uid, units=sorted({u for u, *_ in guns}), weapon=model, training=level,
                profile=family, donor=pair, primary=aid, close=close, added=len(base) == 1,
                stock=stock, groups=count, previous_rounds=total, rounds=rounds, accuracy=accuracy)

def _specialists(editor, cfg, tags, meta):
    db = editor.db
    direct = set(meta["modern_guns"]["ammo"])
    rifles = cfg["precision"]
    marksman = db.read(rifles["donor"])
    assert marksman[LAND] == game(1050) and marksman[LOW] == game(595)
    for aid in rifles["marksman"] + rifles["sniper"]:
        old = db.read(aid)
        assert aid in direct and old["AffecteParNombre"] and not old.get(LOW)
        assert old["TypeArme"] == cfg["primary"]["types"]["assault"]
        # A single specialist doesn't gain a second whole-squad rifle or a CQB mode.
        fields = {"TypeArme": marksman["TypeArme"], "AffecteParNombre": False, MIN: marksman[MIN]}
        if aid in rifles["marksman"]:
            assert old[LAND] == game(918.75) and old[BURST] == 2
            fields.update({LAND: marksman[LAND], LOW: marksman[LOW]})
        else:
            assert old[LAND] > marksman[LAND] and old[BURST] == 1
        editor.patch(aid, **fields)

    grenades = cfg["grenades"]
    standard = db.read(grenades["donor"])
    ids = set(grenades["assault"] + grenades["support"])
    permissions = {p["ammo"]: p for p in meta["interceptors"]}
    for aid in ids:
        old = db.read(aid)
        assert aid in direct and old["Arme"] == standard["Arme"] == 3
        assert "GUN_AUTOCANNON" in tags[aid]["tags"] and permissions[aid]["group"] == "HEAVY_GUN"
        tags[aid]["tags"].remove("GUN_AUTOCANNON")
        fields = {"TypeArme": standard["TypeArme"], PROJECTILE: 0}
        if aid in grenades["assault"]:
            assert old[LAND] == game(551.25)
            # Match the stock infantry GL suppression footprint. Preserve HE,
            # physical splash, ammunition and cadence, particularly on the QLU.
            for k in ("SuppressDamages", "RadiusSplashSuppressDamages"):
                fields[k] = standard[k]
        editor.patch(aid, **fields)
    meta["interceptors"] = [p for p in meta["interceptors"] if p["ammo"] not in ids]


def verify(db, meta):
    """Read back the installed graph for every card, including the carried variants."""
    report = meta["small_arms"]
    rows = report["primary"]
    cards = {u: row for row in rows for u in row["units"]}
    assert len(rows) == 70 and len(cards) == 93 and sum(r["added"] for r in rows) == 48
    assert len({a for r in rows for a in (r["primary"], r["close"])}) == 140
    observed = defaultdict(list)
    for u, _, w, tr, m, a, stock in installed_racks(db):
        if u in cards and stock == cards[u]["stock"]:
            observed[u].append((w, tr, m, a))
    assert observed.keys() == cards.keys()
    for u, row in cards.items():
        (w, tr, m, a), (w2, tr2, m2, b) = observed[u]
        assert (a, b) == (row["primary"], row["close"]) and (w, tr) == (w2, tr2)
        assert db.read(m2) == dict(db.read(m), Ammunition={"ref": b}, EffectTag=TAGS[1])
        assert db.read(m)["TirEnMouvement"] and db.read(m)["EffectTag"] == TAGS[0]
        assert db.read(w)["Salves"][row["stock"]] == row["groups"]
        normal, close = db.read(a), db.read(b)
        assert normal[LAND] == normal[LOW] > normal[MIN] == close[LAND] == BOUNDARY
        assert not close.get(LOW) and not close.get(MIN)
        assert normal["HitRollRule"] != close["HitRollRule"]
        for key in ("Name", "TypeArme", "PhysicalDamages", BURST, DISPLAY, INTERVAL, RELOAD, AIM, "SupplyCost"):
            assert normal[key] == close[key]
        for ammo, expected in zip((normal, close), row["accuracy"], strict=True):
            assert not ammo.get("PorteeMaximaleHA") and not ammo.get("EfficaciteSelonPortee")
            assert ammo["AffecteParNombre"] and ammo["TirReflexe"] and not ammo.get("InterdireTirReflexe")
            assert ammo[DISPLAY] == ammo[BURST] * 10 == ammo["SupplyCost"] * 10
            assert ammo[DISPLAY] * row["groups"] == row["rounds"]
            assert isclose(ammo["PhysicalDamages"], 1.05, abs_tol=1e-6)
            hit = db.read(ammo["HitRollRule"]["ref"])
            assert [round(hit[k] * 100, 4) for k in HIT] == expected
    modern_mg.verify(db, meta, report["mg"], json.loads(CONFIG.read_bytes())["machine_guns"])


def build(packed, meta, names):
    if not __debug__ or "small_arms" in meta:
        raise ValueError("Build once from the validated RD0566 baseline with assertions enabled")
    cfg = json.loads(CONFIG.read_bytes())
    editor = Private(packed)
    db = editor.db
    cards, racks = _roster(db, meta)
    index = meta["ammo_tags"]
    tags = {r["id"]: r for r in index["ammo"]}
    assert len(tags) == len(index["ammo"])
    primary = [_primary(editor, cfg["primary"], cards[u], racks[u], names, tags) for u in sorted(cards)]
    _specialists(editor, cfg, tags, meta)
    mg = modern_mg.apply(editor, meta, cfg["machine_guns"])
    index["ammo"] = list(tags.values())
    index["counts"] = dict(Counter(t for row in index["ammo"] for t in row["tags"]))
    arsenal = meta["modern_guns"]["ammo"]
    arsenal.extend(r["close"] for r in primary if r["added"])
    assert len(arsenal) == len(set(arsenal)) == 222
    meta["small_arms"] = dict(base=cfg["base"], primary=primary, precision=cfg["precision"],
                              grenades=cfg["grenades"], mg=mg)
    allowed = {a for a in arsenal if a < len(db.o) and tags[a]["kind"] != "RPG"} - set(mg["heavy"])
    managers = {w for items in racks.values() for _, w, *_ in items}
    turrets = {t for items in racks.values() for _, _, t, *_ in items}
    for oid, fields in editor.changes.items():
        if oid < len(db.o) and oid not in allowed:
            assert ((oid in managers and fields.keys() == {"Salves"}) or
                    (oid in turrets and fields.keys() == {MOUNTS})), oid
    output, revised = editor.finish()
    assert all(obj == revised.o[i] for i, obj in enumerate(db.o) if i not in editor.changes)
    verify(revised, meta)
    return output
