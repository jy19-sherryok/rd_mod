"""One pass over the RD0566 squad MGs, including their airborne copies."""
from collections import Counter, defaultdict

from weapon_targets.gun_classes import HMG, LMG, MMG, TAGS, family
from weapon_targets.naval_salvos import BURST, DISPLAY, LOW, PROJECTILE, RELOAD, game, installed_racks

SAW = "e1d2010000000000"
INTERVAL = "TempsEntreDeuxTirs"
RADIUS = "RadiusSplashSuppressDamages"


def _squads(db, meta, cfg):
    """Require a private round and an exclusive stock slot for each weapon."""
    roster = set(meta["modern_guns"]["infantry"])
    models = {name for key in ("long_belt", "long_belt_if_mobile", "support", "heavy") for name in cfg[key]}
    guns = {}
    for side in ("china", "strait"):
        for card in meta[side]["cards"]:
            if card["unit"] not in roster:
                continue
            for item in card["equipment"]:
                name = item.get("label", item.get("name"))
                if name not in models:
                    continue
                aid = item["ammo"]
                assert aid >= 126019 and aid not in guns and aid in meta["modern_guns"]["ammo"]
                assert db.read(aid)["TypeArme"] in {SAW, LMG, MMG, HMG}
                guns[aid] = (name, card, item)
    assert Counter(row[0] for row in guns.values()) == {
        "QJB-201": 6, "M249": 8, "T75 5.56mm": 9, "QJY-201": 3, "M240L": 4, "QJZ-89": 2, "M2HB": 3}
    assert not guns.keys() & {a for a, _ in meta["ew_balance"]["ammo"]}
    # Two earlier carrier variants predate the lift registry. One has its own
    # manager, so updating the corresponding main card alone would miss it.
    parent = {c["unit"]: c["donor"] for c in meta["lift"]["cards"]}
    parent.update({162647: 135585, 162654: 135624})
    mounts, cells = defaultdict(list), defaultdict(set)
    for uid, _, wm, _, mount, aid, slot in installed_racks(db):
        cells[wm, slot].add(aid)
        if aid in guns:
            assert parent.get(uid, uid) == guns[aid][1]["unit"]
            assert "GroupeCombat" in dict(db.read(uid)["Modules"]) and wm >= 126019
            mounts[aid].append((uid, wm, mount, slot))
    assert sum(map(len, mounts.values())) == 47
    for aid, (name, card, item) in sorted(guns.items()):
        slot = item.get("slot", item["stock"])
        racks = mounts[aid]
        assert card["unit"] in {uid for uid, *_ in racks}
        assert all(i == slot and cells[wm, i] == {aid} for _, wm, _, i in racks)
        assert all(db.read(wm)["Salves"][slot] == card["stocks"][slot] for _, wm, _, _ in racks)
        moving, = {bool(db.read(m).get("TirEnMouvement")) for _, _, m, _ in racks}
        rounds = card["stocks"][slot] * db.read(aid)[DISPLAY]
        assert item.get("count", item["stock"]) == rounds > 0
        yield aid, name, card, item, racks, slot, moving, rounds


def _belt(cfg, name, moving):
    # M249s retain their mount-specific movement restrictions. Static T75
    # support teams retain their original cadence, including the police team.
    long = name in cfg["long_belt"] or (name in cfg["long_belt_if_mobile"] and moving)
    return cfg["long" if long else "short"]


def apply(editor, meta, cfg):
    """Stage changes alongside the primary guns. The caller refreshes tag counts once."""
    db = editor.db
    tags = {t["id"]: t for t in meta["ammo_tags"]["ammo"]}
    permissions = {r["ammo"]: r for r in meta["interceptors"]}
    assert meta["interception"]["native_pairs"]["LIGHT_MG"] == ["FPV"]
    report = dict(weapons=[], heavy=[], reclassified=[])
    for aid, name, card, item, racks, slot, moving, rounds in _squads(db, meta, cfg):
        old = db.read(aid)
        if name in cfg["heavy"]:
            assert family(old) == HMG and old[LOW] == game(875)
            report["heavy"].append(aid)
            continue
        assert old[LOW] == game(525) and old[RADIUS] == game(7), "Expected RD0566 MGs"
        belt = _belt(cfg, name, moving)
        shots = belt["shots"]
        # Stock Minimi / l.MG3 display ten rounds per event. All 194 retail
        # infantry MG mounts set SupplyCost equal to the number of events.
        fields = {LOW: game(cfg["low_m"]), RADIUS: game(cfg["suppression_radius_m"]),
                  BURST: shots, DISPLAY: shots * 10, "SupplyCost": shots}
        if "interval" in belt:
            fields.update({INTERVAL: belt["interval"], RELOAD: belt["reload"]})
        previous = card["stocks"][slot]
        # Five-man SEAL and Hai Long teams receive three complete belts.
        total = cfg["rounds"].get(str(aid), rounds)
        belts, remainder = divmod(total, fields[DISPLAY])
        assert belts > 0 and remainder == 0 and (total == rounds or rounds == 500)
        if belts != previous:
            for wm in {w for _, w, _, _ in racks}:
                salves = editor.changes.setdefault(wm, {}).setdefault("Salves", list(db.read(wm)["Salves"]))
                assert salves[slot] == previous
                salves[slot] = belts
            card["stocks"][slot] = belts
            item["count" if "count" in item else "stock"] = total
        if old["TypeArme"] == SAW:
            # Only the four private QJBs inherited this non-intercepting
            # category. Match their two LMG siblings without changing retail SAWs.
            assert name == "QJB-201" and aid not in permissions and not old.get(PROJECTILE)
            sibling = 141411
            assert db.read(sibling)["TypeArme"] == LMG
            assert set(tags[aid]["tags"]) | {"FPV_ONLY", TAGS[LMG]} == set(tags[sibling]["tags"])
            tags[aid]["tags"] = list(tags[sibling]["tags"])
            assert old["PorteeMaximale"] == permissions[sibling]["range"]
            fields.update(TypeArme=LMG, PorteeMaximaleProjectile=permissions[sibling]["range"])
            meta["interceptors"].append(dict(permissions[sibling], ammo=aid))
            report["reclassified"].append(aid)
        editor.patch(aid, **fields)
        report["weapons"].append(dict(
            unit=card["unit"], weapon=name, ammo=aid, units=sorted(u for u, *_ in racks),
            moving=moving, shots=shots, belts=belts, rounds=total, events=belts * shots,
            previous_rounds=rounds, previous_events=previous * old[BURST],
            interval=round(fields.get(INTERVAL, old[INTERVAL]), 4), reload=fields.get(RELOAD, old[RELOAD])))
    assert report["reclassified"] == [141450, 141542, 141618, 141632]
    return report


def verify(after, meta, report, cfg):
    tags = {t["id"]: set(t["tags"]) for t in meta["ammo_tags"]["ammo"]}
    permissions = {r["ammo"]: r for r in meta["interceptors"]}
    rows = {r["ammo"]: r for r in report["weapons"]}
    assert len(permissions) == len(meta["interceptors"])
    assert Counter(r["shots"] for r in rows.values()) == {20: 18, 10: 12}
    assert len(report["heavy"]) == 5
    for aid, name, card, _, racks, slot, moving, rounds in _squads(after, meta, cfg):
        a = after.read(aid)
        if name in cfg["heavy"]:
            assert aid in report["heavy"] and family(a) == HMG and a[LOW] == game(875)
            continue
        row = rows[aid]
        assert row["unit"] == card["unit"] and row["weapon"] == name
        assert row["units"] == sorted(u for u, *_ in racks) and row["moving"] == moving
        assert row["belts"] == card["stocks"][slot]
        assert rounds == row["rounds"] == 10 * row["events"]
        assert _belt(cfg, name, moving)["shots"] == row["shots"] == a[BURST] == a["SupplyCost"] == a[DISPLAY] / 10
        assert (round(a[INTERVAL], 4), a[RELOAD]) == (row["interval"], row["reload"])
        if a[BURST] == 20:
            assert (row["interval"], row["reload"]) == (.8, 5.)
        assert a[LOW] == game(595) and a[RADIUS] == game(35)
        assert family(a) in (LMG, MMG) and {"FPV_ONLY", TAGS[family(a)]} <= tags[aid]
        assert permissions[aid]["group"] == permissions[aid]["role"] == "LIGHT_MG"
        assert a[PROJECTILE] == a["PorteeMaximale"] == permissions[aid]["range"]
