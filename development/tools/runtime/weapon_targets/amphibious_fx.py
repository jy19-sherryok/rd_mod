"""Bind land dust and the two native water effects for deployed amphibious vehicles."""
from collections import defaultdict
from dataclasses import dataclass
import math
import re
import struct

from airborne_ew.build_data import digest
from awacs.build_data import body
from fpv.build_data import Edat
from weapon_targets import apron, naval_cycle, road_speed, zsl_motion_fx, zubr_motion
from weapon_targets.aps import APSEditor
from weapon_targets.naval_cycle import template
from weapon_targets.zsl_motion_fx import MOVE, WAKE, SPLASH, SKELETONS

BANK = "130278/131544/ZZ_1.dat"
BANKS = {"116084/130278/ZZ_1.dat": ("common", "ger"), BANK: ("all", "us")}
WATER = {SPLASH: 59088, WAKE: 59089}
DUST = {"wheeled": 59010, "tracked": 59046}


@dataclass(frozen=True)
class Vehicle:
    uid: int
    name: str
    tid: int
    paths: tuple
    kind: str


def vehicles(db, spec):
    """Use the actual movement handler, not the category of the purchase card."""
    exceptions = {name: k for k in DUST for name in spec.get(k + "_models", [])}
    owners = defaultdict(set)
    rows = []
    for uid in range(len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(uid)
        modules = dict(unit["Modules"])
        if "ApparenceModel" not in modules:
            continue
        tid = template(db, uid)
        owners[tid].add(uid)
        mode = unit.get("UnitMovingType")
        if mode not in (7, 8):
            continue
        motion = db.read(body(db, modules["MouvementHandler"]))
        assert motion["UnitMovingType"] == mode
        debug = unit["ClassNameForDebug"]
        name = unit.get("AliasName", debug)
        kind = exceptions.get(name, road_speed.MOVEMENT[mode])
        if debug in road_speed.BOATS:
            kind = "internal"
        elif debug == zubr_motion.SEA:
            kind = "hovercraft"
        alternatives = [db.read(v["ref"]) for v in db.read(tid)["DepictionAlternatives"]]
        # Keep the original distant and wreck LOD suppression.
        for i, alt in enumerate(alternatives):
            disabled = alt.get("DisabledOperators", [])
            assert (MOVE in disabled) == (WAKE in disabled) == (i >= 2), uid
        paths = tuple(dict.fromkeys(db.read(a["MeshDescriptor"]["ref"])["FileName"].lower()
                                    for a in alternatives if a.get("MeshDescriptor")))
        assert paths and len(alternatives) >= 2
        rows.append(Vehicle(uid, name, tid, paths, kind))
    assert {r.name for r in rows if r.kind == "internal"} == road_speed.BOATS
    return rows, owners


def actions(art):
    events = [(k[0], v["ref"]) for k, v in art["Actions"] if k in ([MOVE], [WAKE], [SPLASH])]
    assert len(dict(events)) == len(events)
    return dict(events)


def launch(db, event):
    return db.read(db.read(event)["ActionDescriptor"]["ref"])


def ports(db, event):
    action = launch(db, event)
    group = [db.read(v["ref"]) for v in action["Actions"]] if "Actions" in action else [action]
    return tuple(a["SousMobile"].lower() for a in group)


def gameplay(raw, spec):
    edit = APSEditor(raw)
    db = edit.db
    rows, owners = vehicles(db, spec)
    sea, ticket = zubr_motion.craft(db)
    permitted = {r.uid for r in rows if r.kind != "internal"} | {ticket}
    assert template(db, sea) == template(db, ticket)
    updates = {}
    for r in rows:
        if r.kind == "internal":
            continue
        art = db.read(r.tid)
        events = actions(art)
        desired = WATER.copy()
        if r.kind == "hovercraft" or r.name in zsl_motion_fx.MODELS:
            desired[MOVE] = events[MOVE]  # Keep private dust on the skirt / rear axle.
        else:
            desired[MOVE] = DUST[r.kind]
            assert events[MOVE] in DUST.values()
        for key, donor in WATER.items():
            if key in events and events[key] != donor:
                assert r.name in zsl_motion_fx.MODELS
                assert launch(db, events[key]) == dict(launch(db, donor), SousMobile="Chassis")
        ops = list(art["Operators"])
        assert ops.count({"ref": 58997}) == 1
        if {"ref": 59084} not in ops:
            ops.insert(ops.index({"ref": 58997}), {"ref": 59084})
        bindings = [[k, {"ref": desired[k[0]]} if len(k) == 1 and k[0] in desired else v]
                    for k, v in art["Actions"]]
        bindings.extend([[key], {"ref": donor}] for key, donor in WATER.items() if key not in events)
        changes = {k: v for k, v in dict(Operators=ops, Actions=bindings).items() if art[k] != v}
        assert updates.setdefault(r.tid, changes) == changes
    for tid, changes in updates.items():
        if changes:
            assert owners[tid] <= permitted, (tid, owners[tid] - permitted)
            edit.patch(tid, **changes)
    if not edit.changes:
        return raw
    packed, after = edit.finish()
    assert len(db.o) == len(after.o)
    assert {i for i, b in enumerate(db.o) if b != after.o[i]} == edit.changes.keys()
    for tid, changes in edit.changes.items():
        assert after.read(tid) == dict(db.read(tid), **changes)
    return packed


def positions(block):
    # World matrices are indexed by bone ID. The traversal order is not a
    # permutation of the name table on stock rigs.
    _, n, matrix, _, _, pos = struct.unpack_from("<6I", block)
    result = {}
    for i, size in enumerate(struct.unpack_from(f"<{n}H", block, 36)):
        label = block[pos:pos+size].decode("latin1").lower()
        result[label] = struct.unpack_from("<12f", block, matrix + 48*(2*n+i))[3::4]
        pos += size
    return result


def point(x, y, z):
    def translate(s):
        return (1, 0, 0, s*x, 0, 1, 0, s*y, 0, 0, 1, s*z)
    return translate(-1), translate(1), translate(1)


def locate(name, box, markers):
    left, bottom, _, right, top, height = box
    assert left < 0 < right and bottom < 0 < top and height > 0
    if name == "fx_eau":
        # Stock medians: 96% of the forward extent, height 223. Limit
        # protruding barrels by the aft extent and scale down on small UGVs.
        return point(.96 * min(right, -left), 0, min(223, .4 * height))
    side, = re.fullmatch(r"fx_fumee_(?:roue|chenille)_([gd])1", name).groups()
    sign = 1 if side == "d" else -1
    wheels = [(x, y) for key, (x, y, _) in markers.items()
              if re.fullmatch(r"roue_" + side + r"_?[0-9]+", key)
              and left < x < 0 and bottom < y < top and y*sign > 0]
    # Absent wheel markers, use the rear part of each track, within the hull.
    x, y = min(wheels) if wheels else (.75 * left, sign * .83 * min(top, -bottom))
    return point(x, y, 0)


def required(db, r):
    art = db.read(r.tid)
    events = actions(art)
    assert art["Operators"].count({"ref": 58997}) == art["Operators"].count({"ref": 59084}) == 1
    assert all(events[k] == v for k, v in WATER.items())
    dust = events[MOVE]
    if r.kind == "hovercraft":
        naval_cycle.verify_dust(db, r.uid)
    elif r.name in zsl_motion_fx.MODELS:
        original = launch(db, DUST["wheeled"])["Actions"]
        for a, b, label in zip(launch(db, dust)["Actions"], original, zsl_motion_fx.REAR, strict=True):
            assert db.read(a["ref"]) == dict(db.read(b["ref"]), SousMobile=label)
    else:
        assert dust == DUST[r.kind]
    return set(ports(db, dust)) | {"fx_eau"}


def plan(db, rows, archive):
    """Fit to the high-detail body once and reuse its positions across LODs."""
    files, block = apron.skeleton_index(archive.get(SKELETONS))
    boxes = apron.mesh_bounds(archive.get(SKELETONS.replace("skeleton", "mesh")))
    edits = defaultdict(dict)
    needs = defaultdict(set)
    for r in rows:
        if r.kind == "internal":
            continue
        sockets = required(db, r)
        main = r.paths[0]
        markers = positions(block(files[main]))
        for path in r.paths:
            needs[path].update(sockets)
            missing = sockets - positions(block(files[path])).keys()
            for name in missing:
                # Some stock variants deliberately share the same skeleton.
                edits[files[path]].setdefault(name.encode(), locate(name, boxes[main], markers))
    assert not any(files[p] in edits for r in rows if r.kind == "internal" for p in r.paths)
    return {p: edits[files[p]] for p in needs if files[p] in edits}, needs


def update_bank(spk, additions):
    files, block = apron.skeleton_index(spk)
    edits = {}
    for p, add in additions.items():
        if p in files:
            assert edits.setdefault(files[p], add) == add
    if not edits:
        return spk
    out = apron.append_locators(spk, edits)
    new_files, read = apron.skeleton_index(out)
    assert new_files == files
    for i in set(files.values()):
        if i not in edits:
            assert read(i) == block(i)
            continue
        old = positions(block(i))
        new = positions(read(i))
        assert old.items() <= new.items()
        assert new.keys() - old.keys() == {k.decode() for k in edits[i]}
        for name, (_, _, matrix) in edits[i].items():
            assert math.dist(new[name.decode()], matrix[3::4]) < .001
    return out


def build(raw, spec, report, source, dest):
    """Update only gameplay bindings and active skeleton banks, never a mesh."""
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    data = gameplay(raw, spec)
    db = APSEditor(data).db
    rows, _ = vehicles(db, spec)
    additions, _ = plan(db, rows, Edat(source / BANK))
    for rel, banks in BANKS.items():
        resource = report["c625"]["resources"][rel]
        assert digest(source / rel) == resource["sha256"]
        archive = Edat(source / rel)
        updates = {}
        for bank in banks:
            key = SKELETONS.replace("_all", "_" + bank)
            updates[key] = update_bank(archive.get(key), additions)
        path = dest / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        archive.write(path, updates)
        check = Edat(path)
        assert archive.entries.keys() == check.entries.keys()
        for key in archive.entries:
            assert check.get(key) == (updates[key] if key in updates else archive.get(key)), key
        resource["sha256"] = digest(path)
    verify(data, spec, dest)
    return data


def verify(raw, spec, root):
    db = APSEditor(raw).db
    rows, _ = vehicles(db, spec)
    assert db.read(58997) == dict(OperatorId=MOVE, FXName=MOVE)
    assert db.read(59084) == dict(OperatorId=WAKE, FXName=WAKE, OnWater=True)
    for event, index in zip(WATER.values(), (106, 107), strict=True):
        a = launch(db, event)
        assert a["SousMobile"] == "Fx_Eau"
        assert db.read(a["EffetToLaunch"]["ref"])["Action"] == {"import": index}
    for kind, particle in (("wheeled", 102849), ("tracked", 102863)):
        assert [db.read(a["ref"])["EffetToLaunch"]["ref"]
                for a in launch(db, DUST[kind])["Actions"]] == [particle, particle]
    additions, needs = plan(db, rows, Edat(root / BANK))
    assert not additions, tuple(additions)[:3]
    expected = {}
    for rel, banks in reversed(BANKS.items()):
        archive = Edat(root / rel)
        for bank in banks:
            files, block = apron.skeleton_index(archive.get(SKELETONS.replace("_all", "_" + bank)))
            for path in needs.keys() & files.keys():
                labels = positions(block(files[path]))
                points = {k: labels[k] for k in needs[path]}
                assert points["fx_eau"][0] > 0 and points["fx_eau"][2] > 0, path
                assert expected.setdefault(path, points) == points, (bank, path)
    assert expected.keys() == needs.keys()
    return rows
