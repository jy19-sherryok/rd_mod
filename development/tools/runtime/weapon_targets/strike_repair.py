"""Repair bomb racks and Winchester stocks in the integrated gameplay NDF."""

from collections import defaultdict

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.classification import GUIDED_BOMB_TOKEN


# Q-5IA's original gravity-bomb turret. Its mount belongs to the donor.
DONOR = 58476
BOMBER = "TTurretBombardierDescriptor"
SPECIAL = {
    "Unit_RD_US053_1",  # AC-130J retains the guns as its primary mission
    "Unit_RD_CHI_L_AADB9EB83D4D",  # AG600 firefighting
}


def _bomb(a, cluster):
    # Linked CLU has the Q-5's weapon category but uses a guided entity.
    kind = a.get("ProjectileType")
    return kind == 4 or (
        kind == 5 and (a.get("TypeArme") == GUIDED_BOMB_TOKEN
                       or (a.get("TypeArme") == cluster and a.get("IsSubAmmunition")))
    )


def _plan(d):
    if d.cls(DONOR) != BOMBER:
        raise ValueError("Expected the retail Q-5IA gravity-bomb turret")
    donor, = d.read(DONOR)["MountedWeaponDescriptorList"]
    assert d.read(donor["ref"])["Ammunition"]["ref"] == 93496
    cluster = d.read(93496)["TypeArme"]
    owners = defaultdict(list)
    targets = defaultdict(list)
    for uid in range(len(d.o)):
        if d.cls(uid) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        unit = d.read(uid)
        modules = dict(unit.get("Modules", []))
        if "WeaponManager" not in modules:
            continue
        manager = body(d, modules["WeaponManager"])
        owners[manager].append(uid)
        name = unit.get("ClassNameForDebug", "")
        if (uid >= 134000 and name.startswith("Unit_RD_") and name not in SPECIAL
                and unit.get("UnitMovingType") == 6 and "AttacheAeroport" in modules):
            targets[manager].append(uid)

    racks, winchester = [], []
    for manager, units in targets.items():
        wm = d.read(manager)
        flags = wm.get("SalvoIsMainSalvo", [])
        if not wm.get("HasMainSalvo") or not any(flags):
            continue
        bombs = []
        other_strike = False
        for ref in wm.get("TurretDescriptorList", []):
            turret = ref["ref"]
            for m in d.read(turret)["MountedWeaponDescriptorList"]:
                mount = d.read(m["ref"])
                aid = mount["Ammunition"]["ref"]
                ammo = d.read(aid)
                if _bomb(ammo, cluster):
                    bombs.append((turret, m["ref"], aid, mount.get("SalvoStockIndex", 0)))
                elif ammo.get("ProjectileType") and ammo.get("PorteeMaximale", 0) > 0:
                    other_strike = True
        if not bombs or other_strike:
            continue

        # F-15E and F-15SE deliberately share one manager. Refuse changes
        # that would also reach a retail unit or an unrelated mission.
        if manager < 134000 or owners[manager] != units:
            raise ValueError(f"Shared strike manager {manager}: {owners[manager]}")
        slots = {s for _, _, _, s in bombs}
        for turret, mount, aid, slot in bombs:
            assert 0 <= slot < len(flags) and wm["Salves"][slot] > 0
            if d.read(aid)["ProjectileType"] != 4:
                continue
            uid, = units
            motion = dict(d.read(uid)["Modules"])["MouvementHandler"]
            aircraft = d.read(body(d, motion))
            altitude, speed = aircraft["FlyingAltitude"], aircraft["Maxspeed"]
            old = d.read(turret)
            if d.cls(turret) == BOMBER:
                assert old["FlyingAltitude"] == altitude and old["FlyingSpeed"] == speed
                continue
            assert d.cls(turret) == "TTurretUnitDescriptor"
            assert old["MountedWeaponDescriptorList"] == [{"ref": mount}]
            assert altitude > 0 and speed > 0
            racks.append(dict(unit=uid, manager=manager, original=turret, mount=mount,
                              ammo=aid, slot=slot, altitude=altitude, speed=speed,
                              replacement=len(d.o) + len(racks)))
        desired = [i in slots for i in range(len(flags))]
        if flags != desired:
            winchester.append(dict(units=units, manager=manager, original=flags, replacement=desired))

    changed = sorted({row["manager"] for row in racks + winchester})
    return dict(objects_before=len(d.o), objects_after=len(d.o) + len(racks),
                changed=changed, bombardiers=racks, winchester=winchester)


def _rack(d, row):
    old = d.read(row["original"])
    fields = {key: old[key] for key in ("NbFX", "Tag", "TagIndex", "MountedWeaponDescriptorList")}
    return dict(fields, FlyingAltitude=row["altitude"], FlyingSpeed=row["speed"])


def _edits(d, report):
    changes = defaultdict(dict)
    for row in report["winchester"]:
        changes[row["manager"]]["SalvoIsMainSalvo"] = row["replacement"]
    for row in report["bombardiers"]:
        manager = row["manager"]
        key = "TurretDescriptorList"
        turrets = changes[manager].setdefault(key, list(d.read(manager)[key]))
        index = turrets.index({"ref": row["original"]})
        turrets[index] = {"ref": row["replacement"]}
    return changes


def repair(packed: bytes) -> tuple[bytes, dict]:
    """Append private gravity racks, retaining each native mount and stock index."""
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    editor = APSEditor(packed)
    report = _plan(editor.db)
    if not report["changed"]:
        return packed, report
    for row in report["bombardiers"]:
        new = editor.clone(DONOR, f"strike/ballistic/{row['unit']}")
        assert new == row["replacement"]
        editor.patch(new, **_rack(editor.db, row))
    for manager, fields in _edits(editor.db, report).items():
        editor.patch(manager, **fields)
    result, _ = editor.finish()
    return result, report


def verify(before_bytes: bytes, after_bytes: bytes, report: dict):
    """Check the exact before/after pair, including all non-target objects."""
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    before, after = APSEditor(before_bytes), APSEditor(after_bytes)
    d, out = before.db, after.db
    assert report == _plan(d)
    assert len(out.o) == report["objects_after"]
    changes = _edits(d, report)
    assert sorted(changes) == report["changed"]
    for i, original in enumerate(d.o):
        if i in changes:
            assert out.cls(i) == d.cls(i) == "TWeaponManagerModuleDescriptor"
            assert out.read(i) == dict(d.read(i), **changes[i]), i
        else:
            assert out.o[i] == original, i
    for row in report["bombardiers"]:
        new = row["replacement"]
        assert out.cls(new) == BOMBER
        assert out.read(new) == _rack(d, row)
    assert before.sections.keys() == after.sections.keys()
    for key, (start, size) in before.sections.items():
        if key in ("OBJE", "CHNK"):
            continue
        offset, length = after.sections[key]
        assert before.raw[start:start + size] == after.raw[offset:offset + length], key
    assert not _plan(out)["changed"]
