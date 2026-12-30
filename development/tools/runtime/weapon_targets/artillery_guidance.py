"""Isolate the land launchers that use native guided projectiles."""

import math


# The air-delivered donors must keep their original motion and LINK behaviour.
MISSIONS = {"US023_2", "US023_3", "US025_2", "US025_3", "TW046_2",
            "US173_1", "US174_1", "US174_2"}
LINK = "US174_2"
MOTION = "MouvementHandler"


def _loadouts(report):
    result = {}
    for card in report["strait"]["cards"]:
        key = card["source"]
        if key in MISSIONS:
            weapon, = card["equipment"]
            assert key not in result and weapon["source"] == (133466 if key == LINK else 91867)
            result[key] = weapon
    assert result.keys() == MISSIONS
    return result


def _selection(db, report, speeds):
    cards = _loadouts(report)
    donors = {w["ammo"]: db.read(w["source"])["MissileDescriptor"]["ref"]
              for w in cards.values()}
    if len(donors) != len(MISSIONS) or donors.keys() != speeds.keys():
        raise ValueError("Expected all eight ground-launched guided weapons")
    tags = {a["id"]: a for a in report["ammo_tags"]["ammo"] if a["id"] in donors}
    for aid, speed in speeds.items():
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError(f"Invalid projectile speed for {aid}")
        a = db.read(aid)
        row = tags[aid]
        assert a["ProjectileType"] == 5 and row["kind"] == "GUIDED_BOMB"
        assert row["guid"] == a["DescriptorId"] and row["entity"] == a["MissileDescriptor"]["ref"]
        assert {"BOMB", "HE", "ECM_SENSITIVE", "TARGETABLE"} <= set(row["tags"])
        assert ("DATALINK" in row["tags"]) == (aid == cards[LINK]["ammo"])
    return donors, tags


def apply(e, report, speeds):
    """Return bindings for the caller's ammo edits. Only append private objects."""
    d = e.db
    donors, tags = _selection(d, report, speeds)
    if any(tags[i]["entity"] != donor for i, donor in donors.items()):
        verify(d, report, speeds)
        return {i: tags[i]["entity"] for i in donors}

    owners = report["bomb_fx"]["blue"]["owners"]
    targets = report["ammo_tags"]["targets"]
    groups = {}
    for aid, donor in sorted(donors.items()):
        speed = float(speeds[aid])
        key = donor, speed
        if key not in groups:
            modules = dict(d.read(donor)["Modules"])
            motion = modules[MOTION]["ref"]
            assert d.cls(motion) == "TMouvementHandler_GuidedMissileDescriptor"
            label = f"Missile_RD_Ground_{donor}_{aid}_WT_GUIDED_BOMB"
            drive = e.clone(motion, label + "/motion")
            e.patch(drive, Maxspeed=speed)
            modules[MOTION] = e.ref(drive)
            mid = groups[key] = e.clone(donor, label)
            e.patch(mid, Modules=list(modules.items()), ClassNameForDebug=label,
                    _ShortDatabaseName="Descriptor_" + label)
            assert mid in e.topo
            # Unlike the shared aircraft entities, each private group carries
            # a single payload family. Use the actual ammo tags for its target.
            targets.append(dict(id=mid, guid=e.changes[mid]["DescriptorId"],
                                kind=tags[aid]["kind"], tags=list(tags[aid]["tags"])))
            if "DATALINK" in tags[aid]["tags"]:
                owners[str(mid)] = owners[str(donor)]
        tags[aid]["entity"] = groups[key]

    # The full build retains this list. The integrated manifest uses ammo_tags.
    for row in report.get("ammunition", []):
        if row["ammo"] in tags:
            row["missile"] = tags[row["ammo"]]["entity"]
    return {i: tags[i]["entity"] for i in donors}


def verify(db, report, speeds):
    """Read back the registry, motion and all unchanged guidance and observer modules."""
    donors, tags = _selection(db, report, speeds)
    index = report["ammo_tags"]
    targets = {t["id"]: t for t in index["targets"]}
    assert len(targets) == len(index["targets"]) == len({t["guid"] for t in targets.values()})
    groups, drives = {}, set()
    for aid, donor in donors.items():
        row = tags[aid]
        mid = row["entity"]
        assert mid not in donors.values() and groups.setdefault((donor, speeds[aid]), mid) == mid
        entity = db.read(mid)
        assert targets[mid] == dict(id=mid, guid=entity["DescriptorId"],
                                    kind=row["kind"], tags=row["tags"])
        original = dict(db.read(donor)["Modules"])
        modules = dict(entity["Modules"])
        assert modules == original | {MOTION: modules[MOTION]}
        drive, source = modules[MOTION]["ref"], original[MOTION]["ref"]
        assert drive != source and db.cls(drive) == db.cls(source)
        drives.add(drive)
        speed = db.read(drive)["Maxspeed"]
        assert math.isclose(speed, speeds[aid], rel_tol=1e-6)
        assert db.read(drive) == db.read(source) | {"Maxspeed": speed}
        if "DATALINK" in row["tags"]:
            owners = report["bomb_fx"]["blue"]["owners"]
            assert owners[str(mid)] == owners[str(donor)]
            assert {"Visibility", "Scanner", "ScannerConfiguration"} <= modules.keys()
            assert {"OWN_VISION", "AUTO_ACQUIRE"} <= set(row["tags"])
    private = set(groups.values())
    assert len(private) == len(groups) == len(drives)
    assert {a["id"] for a in index["ammo"] if a.get("entity") in private} == donors.keys()


def link_header(text, report, guid):
    """Keep Typhon's LINK observer and targeting while using native missile flight."""
    aid = _loadouts(report)[LINK]["ammo"]
    prefix = "Profile{" + guid(aid) + ","
    flight = prefix + "initial_speed,search_radius,limits,"
    old = flight + "true,search_cosine,true}"
    new = flight + "false,search_cosine,false}"
    if text.count(prefix) != 1 or (old not in text and new not in text):
        raise ValueError("Unexpected MRC TYPHON CM LINK profile")
    return text.replace(old, new)
