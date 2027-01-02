"""Restore the single Phalanx on both Kang Ding variants and Kee Lung."""
import math
import struct

from awacs.build_data import body
from weapon_targets import amphibious_fx as fx, apron, ciws, fleet, naval_salvos
from weapon_targets.balance_overlay import Edat, META, STAGE, digest
from weapon_targets.c625 import appearance
from weapon_targets.kinmen_repair import write_checked
from weapon_targets.strait_catalog import NAVY


# hull -> manager, active launcher, old mount, round, template, hull design
HULLS = {
    159708: (172423, 172421, 159750, 159749, 159739, "KANG"),
    159760: (172429, 172427, 159802, 159801, 159791, "KANG"),
    159602: (172412, 172410, 159644, 159643, 159633, "KIDD"),
}
TAG = "weapon_effet_tag3"
PORT = "Fx_tourelle3_tir_01"
TRACK = dict(TargetPositionPhysicalPropertyName="TargetPositionTurret3",
             FlyingTimeAndHitPhysicalPropertyName="FlyingTimeAndHit3")


def binding(db, uid):
    mods = dict(db.read(uid)["Modules"])
    return body(db, mods["WeaponManager"]), appearance(db, mods["ApparenceModel"])


def apply(e):
    db, ref = e.db, e.ref
    # Perry's continuous Phalanx sound and tracer, using the retail channel
    # three muzzle instead of the original channel two. No global FX edits.
    assert db.read(94432) == dict(db.read(94354), SousMobile=PORT)
    firing = e.patch(e.clone(81414, "phalanx/fire3"), ActionDescriptor=ref(94432), **TRACK)
    effect = e.patch(e.clone(74154, "phalanx/event3"), SubHappenings=[ref(firing), ref(89607)])
    for uid, (wm, old, mount, ammo, art, _) in HULLS.items():
        assert binding(db, uid) == (wm, art)
        for obj in (wm, art):
            key = struct.pack("<III", 9, 0xBBBBBBBB, obj) + db.o[obj][:4]
            assert sum(key in raw for raw in db.o) == 1
        original = db.read(old)
        assert original["MountedWeaponDescriptorList"] == [ref(mount)]
        assert math.isclose(original["AngleRotationMax"], math.pi/3, abs_tol=1e-6)
        assert db.read(mount)["Ammunition"] == ref(ammo)
        # Old mounts remain referenced by earlier loadouts. Clone the
        # single aft gun and mount rather than changing any shared object.
        new_mount = e.patch(e.clone(74158, f"phalanx/{uid}/mount"), EffectTag=TAG,
                            Ammunition=ref(ammo), SalvoStockIndex=2, SalvoStockIndex_ForInterface=2)
        turret = e.patch(e.clone(172199, f"phalanx/{uid}/turret"), Tag="tourelle3", TagIndex=3,
                         MountedWeaponDescriptorList=[ref(new_mount)], **TRACK)
        groups = list(db.read(wm)["TurretDescriptorList"])
        assert groups[2] == ref(old)
        groups[2] = ref(turret)
        e.patch(wm, TurretDescriptorList=groups)
        template = db.read(art)
        actions = list(template["Actions"])
        actions[actions.index([[TAG, "tir", "1"], ref(60087)])] = [[TAG, "tir_c", "1"], ref(effect)]
        # Neither static hull has the two moving bones of the donor's launcher.
        operators = list(template["Operators"])
        operators.remove(ref(73960))
        e.patch(art, Actions=actions, Operators=operators)


def verify(db, report):
    ref = lambda i: {"ref": i}
    permissions = {r["ammo"]: r for r in report["interceptors"]}
    for uid, (wm, _, old_mount, ammo, art, design) in HULLS.items():
        assert binding(db, uid) == (wm, art)
        rack, = [(t, m) for t, m, a in fleet.mounts(db, uid) if a == ammo]
        turret, mount = rack
        assert mount == dict(db.read(old_mount), TirContinu=True)
        assert mount["SalvoStockIndex"] == mount["SalvoStockIndex_ForInterface"] == 2
        mounts = db.read(turret)["MountedWeaponDescriptorList"]
        assert len(mounts) == 1 and db.read(mounts[0]["ref"]) == mount
        assert db.read(turret) == dict(db.read(172199), Tag="tourelle3", TagIndex=3,
                                       MountedWeaponDescriptorList=mounts, **TRACK)
        assert math.isclose(db.read(turret)["AngleRotationMax"], math.tau, abs_tol=1e-6)
        assert db.read(wm)["Salves"][2] == 31
        assert permissions[ammo]["role"] == "RADAR_GUN"
        assert permissions[ammo]["range"] == db.read(ammo)[naval_salvos.PROJECTILE] == naval_salvos.game(3150)
        template = db.read(art)
        for alt in template["DepictionAlternatives"]:
            mesh = db.read(alt["ref"])["MeshDescriptor"]["ref"]
            assert f"_BU{design}_CHI/" in db.read(mesh)["FileName"]
        key, = [(path, target) for path, target in template["Actions"] if path[0] == TAG]
        path, target = key
        assert path == [mount["EffectTag"], "tir_c", "1"]
        firing, sound = db.read(target["ref"])["SubHappenings"]
        assert sound == ref(89607)
        fire = db.read(firing["ref"])
        assert fire == dict(db.read(81414), ActionDescriptor=ref(94432), **TRACK)
        assert fire["WaitBetweenShot"] == db.read(ammo)["TempsEntreDeuxFx"]
        assert db.read(94432)["SousMobile"] == PORT


def sockets(archive):
    """Match the unobstructed housing in model_probe/strait_shapes.py across LODs."""
    files, block = apron.skeleton_index(archive.get(fx.SKELETONS))
    boxes = apron.mesh_bounds(archive.get(fx.SKELETONS.replace("skeleton", "mesh")))
    result = {}
    for design in sorted({row[-1] for row in HULLS.values()}):
        _, length, beam, _ = NAVY[design]
        stem = f"zz_xju9_bu{design.lower()}_chi"
        paths = [p for p in files if p.rsplit("/", 1)[-1] in
                 {stem + suffix + ".ase2ndfbin" for suffix in ("", "_mid", "_low")}]
        assert len(paths) == 3
        main, = [p for p in paths if p.endswith("/" + stem + ".ase2ndfbin")]
        markers = fx.positions(block(files[main]))
        scale = markers["axe_tourelle_01"][0] / (.332 * length)
        # A static effect origin just above the housing. No geometry, skin
        # weights, moving axes or existing marker indices are replaced.
        # On Kee Lung the second stack overlaps the aft housing. Use the
        # exposed forward pedestal above the two-storey bridge instead.
        offset, height = (.168, 2.86) if design == "KIDD" else (-.219, 1.64)
        x = offset * length * scale
        z = (.043 * length + height * min(.21 * beam, 3.35) + 3.50) * scale
        for p in paths:
            box = boxes[p]
            assert math.isclose(box[3] - box[0], length * scale, rel_tol=.005)
            assert box[0] < x < box[3] and 0 < z < box[5]
            result[p] = {PORT.lower().encode(): fx.point(x, 0, z)}
    return result


def archives(out, report):
    if not __debug__ or not out.resolve().is_relative_to(STAGE.resolve()):
        raise ValueError("Build Phalanx effects only inside the candidate stage")
    archive = Edat(META.parent / fx.BANK)
    additions = sockets(archive)
    more = ciws.ports.additions(archive)
    assert additions.keys().isdisjoint(more)
    additions.update(more)
    checked = {}
    for rel, banks in fx.BANKS.items():
        resource = report["c625"]["resources"][rel]
        assert digest(META.parent / rel) == resource["sha256"]
        source = Edat(META.parent / rel)
        updates = {}
        for bank in banks:
            key = fx.SKELETONS.replace("_all", "_" + bank)
            spk = source.get(key)
            files, _ = apron.skeleton_index(spk)
            missing = additions.keys() - files.keys()
            assert len(missing) == (3 if bank in ("common", "us") else 0)
            assert all(ciws.ports.design(p) == "lcu_1610" for p in missing)
            revised = ciws.ports.hhq10(fx.update_bank(spk, additions))
            updates[key] = ciws.ciws_ram.update_bank(revised)
            positions = ciws.verify_bank(updates[key], report["ship_armament"]["ciws"], bank)
            for k, v in positions.items():
                assert math.dist(checked.setdefault(k, v), v) < .002
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        write_checked(source, target, updates)
        resource["sha256"] = digest(target)
    print("PASS 43 ship cards, 88 gun channels, four point-defence launchers, four banks, three LODs")
