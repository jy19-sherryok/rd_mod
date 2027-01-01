"""Bind the two ZSL-10 variants' movement effects to their existing sockets."""
import struct

from weapon_targets.apron import directory
from weapon_targets.aps import APSEditor
from weapon_targets.naval_cycle import MOVE, template

MODELS = {"ZSL-10": "zsl10", "ZSL-10 CMD": "z10cmd"}
SPLASH = "fx_Amphibious_Splash"
WAKE = "fx_deplacement_Amphibious"
ORIGINAL = {MOVE: 59010, SPLASH: 59088, WAKE: 59089}
# These are stationary ground-level markers behind the rear axle. The
# misleading socket names do not select the particle effect (still wheeled).
REAR = ("FX_Fumee_Chenille_G", "FX_Fumee_Chenille_D")
SKELETONS = r"pc\mesh\pack\gfxdescriptor\skeleton_all.spk"


def targets(db):
    owners, found = {}, {}
    for uid in range(len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        unit = db.read(uid)
        if "ApparenceModel" not in dict(unit["Modules"]):
            continue
        tid = template(db, uid)
        owners.setdefault(tid, set()).add(uid)
        name = unit.get("AliasName", "")
        if name.startswith("ZSL-10"):
            assert name in MODELS and name not in found and unit["UnitMovingType"] == 7
            found[name] = tid
    assert found.keys() == MODELS.keys() and len(set(found.values())) == len(MODELS)
    assert all(len(owners[tid]) == 1 for tid in found.values())
    return found


def verify_sockets(db, spk):
    """Read the shipped high, medium and low rigs without rewriting any of them."""
    start, size, count = struct.unpack_from("<3I", spk, 52)
    files = dict(directory(spk, start, start + size))
    assert len(files) == count
    table, _, total, base = struct.unpack_from("<4I", spk, 176)
    for name, tid in targets(db).items():
        paths = {db.read(db.read(v["ref"])["MeshDescriptor"]["ref"])["FileName"].lower()
                 for v in db.read(tid)["DepictionAlternatives"]}
        assert len(paths) == 3
        for path in paths:
            assert "zz_xju9_" + MODELS[name] + "_chi" in path
            index, = struct.unpack_from("<H", spk, files[path] + 38)
            assert index < total
            offset, length = struct.unpack_from("<2I", spk, table + index * 8)
            block = spk[base + offset:base + offset + length]
            _, n, matrix, _, order, pos = struct.unpack_from("<6I", block)
            labels = {}
            for length, i in zip(struct.unpack_from(f"<{n}H", block, 36),
                                 struct.unpack_from(f"<{n}I", block, order)):
                label = block[pos:pos + length].decode("latin1")
                labels[label] = struct.unpack_from("<12f", block, matrix + 48 * (2*n + i))[3::4]
                pos += length
            for label, y in zip(REAR, (-200, 200)):
                x, lateral, z = labels[label.lower()]
                assert abs(x + 600) < .01 and abs(lateral - y) < .01 and abs(z) < .01
            assert max(map(abs, labels["chassis"])) < .01


def events(db, tid):
    art = db.read(tid)
    assert db.read(58997) == dict(OperatorId=MOVE, FXName=MOVE)
    assert db.read(59084) == dict(OperatorId=WAKE, FXName=WAKE, OnWater=True)
    for op in (58997, 59084):
        assert art["Operators"].count({"ref": op}) == 1
    out = {}
    for key in ORIGINAL:
        event, = [v["ref"] for k, v in art["Actions"] if k == [key]]
        out[key] = event
    return out


def verify(db):
    native_water = set()
    for tid in targets(db).values():
        for key, event in events(db, tid).items():
            action = db.read(event)["ActionDescriptor"]["ref"]
            donor = db.read(ORIGINAL[key])["ActionDescriptor"]["ref"]
            assert db.cls(event) == db.cls(ORIGINAL[key]) and db.cls(action) == db.cls(donor)
            if key == MOVE:
                for ref, src, socket in zip(db.read(action)["Actions"], db.read(donor)["Actions"],
                                            REAR, strict=True):
                    assert db.read(ref["ref"]) == dict(db.read(src["ref"]), SousMobile=socket)
            else:
                # The subsequent amphibious pass restores both stock events
                # once the rigs have their own waterline locator.
                native_water.add(event == ORIGINAL[key])
                if event != ORIGINAL[key]:
                    assert db.read(action) == dict(db.read(donor), SousMobile="Chassis")
    assert len(native_water) == 1


def build(raw):
    if not __debug__:
        raise RuntimeError("Enable assertions for ZSL-10 effect verification")
    edit = APSEditor(raw)
    db = edit.db
    ids = set(targets(db).values())
    if not all(events(db, tid) == ORIGINAL for tid in ids):
        verify(db)
        return raw

    def private(src, **fields):
        return edit.ref(edit.patch(edit.clone(src, f"zsl-motion/{src}"), **fields))

    # Keep the original operators and vehicle width/length parameters. Change
    # only the three bindings on each private template, never the donor graph.
    wheels = db.read(81193)["Actions"]
    dust = [private(v["ref"], SousMobile=socket) for v, socket in zip(wheels, REAR, strict=True)]
    launches = {MOVE: private(81193, Actions=dust), SPLASH: private(81248, SousMobile="Chassis"),
                WAKE: private(81249, SousMobile="Chassis")}
    replacements = {key: private(ORIGINAL[key], ActionDescriptor=v) for key, v in launches.items()}
    for tid in ids:
        actions = [[k, replacements[k[0]] if len(k) == 1 and k[0] in replacements else v]
                   for k, v in db.read(tid)["Actions"]]
        edit.patch(tid, Actions=actions)
    packed, out = edit.finish()
    assert len(out.o) == len(db.o) + 8
    assert {i for i, old in enumerate(db.o) if old != out.o[i]} == ids
    for tid in ids:
        assert out.read(tid) == dict(db.read(tid), **edit.changes[tid])
    verify(out)
    return packed
