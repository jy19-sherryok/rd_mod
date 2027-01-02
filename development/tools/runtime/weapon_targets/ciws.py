"""Resolve close-in firing events against the installed modern ship loadouts."""
from collections import defaultdict
import math

from awacs.build_data import body
from weapon_targets import amphibious_fx as fx, apron, ciws_ports as ports, ciws_ram, naval_salvos
from weapon_targets.c625 import appearance


# Retail event donors, keyed by simulation turret number, not stock index.
PHALANX, AK630, AUTOCANNON, BROWNING, MK19 = 74154, 74314, 74378, 73895, 73897
PAIR = {1: BROWNING, 2: MK19}
PROFILES = {
    **{name: dict.fromkeys(range(5, 9), AUTOCANNON) for name in
       ("d055", "d052d", "d052dl", "d052c", "f054b", "f054a")},
    "c056a": dict.fromkeys(range(4, 8), AK630),
    "buddg": {3: PHALANX}, "bucg": {3: PHALANX},
    "buzum": {1: AUTOCANNON}, "busan": {1: AUTOCANNON},
    "bulegend": {2: PHALANX, 3: BROWNING}, "bucheng": {2: PHALANX},
    "butuo": {3: PHALANX}, "buyushan": {3: PHALANX}, "bukuang": {2: BROWNING},
    "bupan": {1: PHALANX, 2: BROWNING},
    "bulcac": PAIR, "combat_boat_90": PAIR, "lcu_1610": PAIR,
    "yema726": {2: 170316, 3: 170321},
    "bulcs": {},  # RAM only
}
# Guided mounts that inherited a gun effect. Cheng Kung has three weapons
# on turret 2. Give the missiles independent discrete triggers, leaving the
# Phalanx and all of the existing magazines and firing groups in place.
MISSILES = {172366: 7, 172379: 5, 159696: 5, 159702: 6, 159851: 2,
            159860: 5, 159904: 1, 159956: 5}
RETAIL_ART = {55306, 55390}


def track(n):
    return dict(TargetPositionPhysicalPropertyName=f"TargetPositionTurret{n}",
                FlyingTimeAndHitPhysicalPropertyName=f"FlyingTimeAndHit{n}")


def ships(db):
    """Enumerate active cards, including transports and support variants."""
    for uid in range(126019, len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(uid)
        if unit.get("UnitMovingType") != 9 or "Option" in unit["ClassNameForDebug"]:
            continue
        mods = dict(unit["Modules"])
        art = appearance(db, mods["ApparenceModel"])
        first = db.read(art)["DepictionAlternatives"][0]
        mesh = db.read(first["ref"])["MeshDescriptor"]
        yield uid, ports.design(db.read(mesh["ref"])["FileName"]), body(db, mods["WeaponManager"]), art


def event(e, donor, n, port, delay, cache):
    key = donor, n, port, delay
    if key not in cache:
        name = f"ciws/event/{len(cache)}"
        fire, sound = e.db.read(donor)["SubHappenings"]
        action = e.db.read(fire["ref"])["ActionDescriptor"]["ref"]
        launcher = e.patch(e.clone(action, name+"/launch"), SousMobile=port)
        shot = e.patch(e.clone(fire["ref"], name+"/fire"), WaitBetweenShot=delay,
                       ActionDescriptor=e.ref(launcher), **track(n))
        cache[key] = e.patch(e.clone(donor, name), SubHappenings=[e.ref(shot), sound])
    return cache[key]


def private_art(e, uid, art, copies):
    if art not in RETAIL_ART:
        return art
    mods = dict(e.db.read(uid)["Modules"])
    if art not in copies:
        key = f"ciws/art/{art}"
        model = mods["ApparenceModel"]["ref"]
        depiction = e.db.read(model)["Depiction"]["ref"]
        assert e.db.read(depiction)["DepictionTemplate"] == e.ref(art)
        private = e.clone(art, key)
        desc = e.patch(e.clone(depiction, key+"/depiction"), DepictionTemplate=e.ref(private))
        app = e.patch(e.clone(model, key+"/model"), Depiction=e.ref(desc))
        copies[art] = private, e.ref(app), e.ref(model)
    private, new, old = copies[art]
    assert mods["ApparenceModel"] == old
    mods["ApparenceModel"] = new
    e.patch(uid, Modules=list(mods.items()))
    return private


def operators(e, hull, original):
    result = []
    for op in original:
        oid = op["ref"]
        # The 056A's eighth operator is a pending clone in this same edit.
        row = dict(e.db.read(e.sources.get(oid, oid)), **e.changes.get(oid, {}))
        if "ZAxisNode" not in row:
            result.append(op)
            continue
        n = int(row["ZAxisNode"].split("_")[-1])
        if hull == "combat_boat_90":
            # Point the two working gun meshes at the modern manager's
            # channels. Retail slot 1 is a Hellfire launcher.
            if n in (2, 5):
                tag = "tourelle" + str({2: 1, 5: 2}[n])
                new = e.patch(e.clone(op["ref"], "ciws/cb90/"+tag), OperatorId=tag,
                              ZAxisPhysicalPropertyName=tag, YAxisPhysicalPropertyName=tag+"axe")
                result.append(e.ref(new))
        elif n not in ports.FIXED.get(hull, {}):
            result.append(op)
    return result


def apply(e):
    db, ref = e.db, e.ref
    cache, templates, copies = {}, {}, {}
    managers, missiles, owners = set(), set(), defaultdict(set)
    cards = list(ships(db))
    for uid, hull, wm, art in cards:
        if hull in PROFILES:
            owners[art].add(uid)
            owners[wm].add(uid)
    # Check *all* users, including the retail boats and deck options.
    for i in range(len(db.o)):
        if db.cls(i) != "TUniteAuSolDescriptor":
            continue
        mods = dict(db.read(i)["Modules"])
        for key, get in (("ApparenceModel", appearance), ("WeaponManager", body)):
            if key in mods:
                obj = get(db, mods[key])
                if obj in owners and obj not in RETAIL_ART:
                    assert i in owners[obj], (obj, i)
    for uid, hull, wm, art in cards:
        if hull not in PROFILES:
            continue
        target = private_art(e, uid, art, copies)
        if wm in managers:
            assert target in templates
            continue
        managers.add(wm)
        groups = list(db.read(wm)["TurretDescriptorList"])
        changes, replace, seen = {}, set(), set()
        for j, group in enumerate(groups):
            tid = group["ref"]
            turret = db.read(tid)
            n = turret["TagIndex"]
            mounts = list(turret["MountedWeaponDescriptorList"])
            patch = {}
            for k, mr in enumerate(mounts):
                mid = mr["ref"]
                m = db.read(mid)
                ammo = db.read(m["Ammunition"]["ref"])
                old = tag = m["EffectTag"]
                if mid in MISSILES:
                    assert ammo.get("MissileDescriptor")
                    missiles.add(mid)
                    tag = f"weapon_effet_tag{MISSILES[mid]}"
                    trigger, effect = "tir", 59045
                elif n in PROFILES[hull] and not ammo.get("MissileDescriptor"):
                    assert n not in seen and ammo.get(naval_salvos.PROJECTILE, 0) > 0
                    seen.add(n)
                    if hull == "c056a":
                        tag = f"weapon_effet_tag{n}"
                    trigger = "tir_c"
                    effect = event(e, PROFILES[hull][n], n, ports.socket(hull, n),
                                   ammo["TempsEntreDeuxFx"], cache)
                    patch.update({p: v for p, v in track(n).items() if turret.get(p) != v})
                else:
                    continue
                replace.update((old, tag))
                assert tag not in changes
                changes[tag] = [[tag, trigger, "1"], ref(effect)]
                updates = {p: v for p, v in dict(EffectTag=tag, TirContinu=trigger=="tir_c").items()
                           if m.get(p, False) != v}
                if updates:
                    if hull == "c056a":
                        # Already isolated by the HHQ-10 inventory pass.
                        assert e.changes[mid]["SalvoStockIndex_ForInterface"] == -1
                        e.patch(mid, **updates)
                    else:
                        mounts[k] = ref(e.patch(e.clone(mid, f"ciws/{wm}/{mid}"), **updates))
            if mounts != turret["MountedWeaponDescriptorList"]:
                patch["MountedWeaponDescriptorList"] = mounts
            if patch:
                groups[j] = ref(e.patch(e.clone(tid, f"ciws/{wm}/{tid}"), **patch))
        assert seen == set(PROFILES[hull]), (uid, seen)
        if groups != db.read(wm)["TurretDescriptorList"]:
            assert wm not in e.changes
            e.patch(wm, TurretDescriptorList=groups)
        original = dict(db.read(art), **e.changes.get(art, {}))
        actions = [pair for pair in original["Actions"] if pair[0][0] not in replace]
        actions.extend(changes.values())
        edits = dict(Actions=actions, Operators=operators(e, hull, original["Operators"]))
        assert templates.setdefault(target, edits) == edits
    assert missiles == MISSILES.keys()
    for art, edits in templates.items():
        e.patch(art, **edits)
    ciws_ram.apply(e)


def audit(db, report):
    """Follow the live references, including guns left on their original rig."""
    ciws_ram.verify(db)
    rows = []
    main = {89751, 216483, 216486, 216489, 216492, 216495}
    ram = {172378, 172386, report["ship_armament"]["ammo"]}
    cards = list(ships(db))
    assert len(cards) == 43 and len({h for _, h, _, _ in cards}) == 32
    for uid, hull, wm, art in cards:
        assert art not in RETAIL_ART
        template = db.read(art)
        actions = defaultdict(list)
        for key, value in template["Actions"]:
            actions[key[0]].append((key[1:], value["ref"]))
        seen = set()
        for tr in db.read(wm)["TurretDescriptorList"]:
            turret = db.read(tr["ref"])
            n = turret["TagIndex"]
            for mr in turret["MountedWeaponDescriptorList"]:
                mount = db.read(mr["ref"])
                aid = mount["Ammunition"]["ref"]
                ammo = db.read(aid)
                tag = mount["EffectTag"]
                events = actions[tag]
                if ammo.get("MissileDescriptor"):
                    assert not mount.get("TirContinu") and events
                    assert all(k[0] == "tir" and db.cls(i) == "TSoundHappening" for k, i in events)
                    if aid not in ram:
                        continue
                    assert events == [(["tir", "1"], 59045)]
                    port = f"Fx_tourelle{n}_tir_01"
                    kind = "launcher"
                elif aid not in main and ammo.get(naval_salvos.PROJECTILE, 0) > 0:
                    assert mount.get("TirContinu") and turret["NbFX"] == 1
                    (key, effect), = events
                    assert key == ["tir_c", "1"]
                    fire, sound = db.read(effect)["SubHappenings"]
                    assert db.cls(sound["ref"]) == "TSoundHappening"
                    assert db.cls(fire["ref"]) == "TFiringHappening"
                    shot = db.read(fire["ref"])
                    assert shot["WaitBetweenShot"] == ammo["TempsEntreDeuxFx"]
                    assert all(shot[k] == turret[k] == v for k, v in track(n).items())
                    action = db.read(shot["ActionDescriptor"]["ref"])
                    port = action["SousMobile"]
                    assert port.lower() == ports.socket(hull, n).lower(), (uid, port)
                    if n in PROFILES.get(hull, {}):
                        donor = PROFILES[hull][n]
                        original, audio = db.read(donor)["SubHappenings"]
                        source = db.read(db.read(original["ref"])["ActionDescriptor"]["ref"])
                        assert sound == audio and action == dict(source, SousMobile=port)
                    kind = "gun"
                else:
                    continue
                assert tag not in seen
                seen.add(tag)
                rows.append(dict(uid=uid, hull=hull, turret=n, ammo=aid, tag=tag, kind=kind,
                                 port=port.lower(), stock=mount.get("SalvoStockIndex", 0)))
    assert sum(row["kind"] == "gun" for row in rows) == 88
    assert sum(row["kind"] == "launcher" for row in rows) == 4
    assert {uid for uid, *_ in cards} - {r["uid"] for r in rows} == {151681}
    return rows


def verify_bank(spk, rows, bank):
    files, read = apron.skeleton_index(spk)
    paths = defaultdict(list)
    for path in files:
        paths[ports.design(path)].append(path)
    ciws_ram.verify_bank(spk)
    ports.hhq10(spk, verify=True)
    checked = {}
    for row in rows:
        hull, key = row["hull"], row["port"]
        if hull in ("combat_boat_90", "lcu_1610", "sovremenny") and bank in ("common", "us"):
            assert not paths[hull]  # Retail assets live in all and ger.
            continue
        assert len(paths[hull]) == 3, (bank, hull, paths[hull])
        for path in paths[hull]:
            pos = fx.positions(read(files[path]))[key]
            assert all(map(math.isfinite, pos)) and pos[2] > 0
            assert math.dist(checked.setdefault((hull, key), pos), pos) < 1, (path, key)
            if hull in ports.FIXED and row["kind"] == "gun":
                expected = ports.point(*ports.FIXED[hull][row["turret"]])
                assert math.dist(pos, expected) < .002
    return checked
