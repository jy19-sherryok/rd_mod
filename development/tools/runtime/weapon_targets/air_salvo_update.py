"""Set the ATGM Winchester mask and the shared fixed-wing AAM launch arc.

Build after strike_vision. No modifications to rounds, the Full Salvo command,
the missile seeker, stock, range, pitch of existing mounts, or player settings.
"""
from collections import defaultdict
import math
import struct

from awacs.build_data import body
from weapon_targets.aps import APSEditor


AAM = {"IR_AA", "RADAR_AAM"}
FIXED = "TTurretUnitDescriptor"
BOMBER = "TTurretBombardierDescriptor"
DONOR = 127427  # Fixed-wing PL-10 turret, supplied by the hidden J-20 prototype.
YAW = struct.unpack("<f", struct.pack("<f", math.radians(120)))[0]
COMMON = ("MountedWeaponDescriptorList", "NbFX", "Tag", "TagIndex")


def scan(d, meta):
    """Resolve real inventory indices, including LINK and campaign aliases."""
    kinds = {a["id"]: a["kind"] for a in meta["ammo_tags"]["ammo"]}
    info = meta["full_salvo"]
    planes = {p["unit"]: p for p in info["planes"]}
    owners = defaultdict(set)
    managers = defaultdict(set)
    modern = set()
    atgm, racks, salvo = {}, {}, []
    for uid in range(len(d.o)):
        if d.cls(uid) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        unit = d.read(uid)
        mods = dict(unit.get("Modules", []))
        if "WeaponManager" not in mods:
            continue
        wm = body(d, mods["WeaponManager"])
        managers[wm].add(uid)
        weapons = d.read(wm)
        turrets = [t["ref"] for t in weapons.get("TurretDescriptorList", [])]
        for tid in turrets:
            owners[tid].add(uid)
        if not (unit.get("ClassNameForDebug", "").startswith("Unit_RD_")
                and unit.get("UnitMovingType") == 6 and "AttacheAeroport" in mods
                and any(unit.get("ShowInMenu", []))):
            continue
        modern.add(uid)
        slots = set()
        for tid in turrets:
            mounts = d.read(tid)["MountedWeaponDescriptorList"]
            air = []
            for ref in mounts:
                mount = d.read(ref["ref"])
                aid = mount["Ammunition"]["ref"]
                slot = mount.get("SalvoStockIndex", 0)
                kind = kinds.get(aid)
                if weapons["Salves"][slot] <= 0:
                    continue
                if kind == "ATGM" and d.read(aid).get("PorteeMaximale", 0) > 0:
                    slots.add(slot)
                if kind in AAM:
                    ammo = d.read(aid)
                    assert ammo.get("ProjectileType") == 5 and ammo.get("PorteeMaximaleHA", 0) > 0
                    air.append((aid, slot))
                if aid == info["command"]:
                    # The hidden point cursor follows the real LINK cursor
                    # on the very same turret and spends its stock.
                    p = planes[uid]
                    assert tid == p["turret"] and len(mounts) == 2 and mounts[1] == ref
                    assert ref["ref"] == p["mount"] and air == [(p["ammo"], p["stock"])]
                    assert slot == p["stock"] and weapons["Salves"][slot] == p["capacity"]
                    salvo.append(uid)
            if air:
                assert len(air) + int(uid in planes and planes[uid]["turret"] == tid) == len(mounts)
                racks[tid] = [a for a, _ in air]
        if slots:
            assert weapons["HasMainSalvo"] and max(slots) < len(weapons["SalvoIsMainSalvo"])
            assert atgm.setdefault(wm, sorted(slots)) == sorted(slots)

    assert set(salvo) == planes.keys() & modern and len(salvo) == len(set(salvo))
    assert atgm and racks and salvo
    for wm in atgm:
        assert managers[wm] <= modern, (wm, managers[wm])
    return modern, owners, managers, atgm, racks, salvo


def arc_fields(d, source):
    original = d.read(source)
    if d.cls(source) == BOMBER:
        # Two F-15 CAP variants inherited gravity racks without a yaw field.
        assert d.cls(DONOR) == FIXED and "AngleRotationMax" in d.read(DONOR)
        return dict({k: original[k] for k in COMMON}, AngleRotationMax=YAW)
    assert d.cls(source) == FIXED
    return dict(AngleRotationMax=YAW)


def plan(d, meta):
    modern, owners, managers, atgm, racks, salvo = scan(d, meta)
    edits, clones, masks, arcs = defaultdict(dict), [], [], []
    for wm, slots in atgm.items():
        old = d.read(wm)["SalvoIsMainSalvo"]
        desired = [i in slots for i in range(len(old))]
        if old != desired:
            edits[wm]["SalvoIsMainSalvo"] = desired
        masks.append(dict(manager=wm, units=sorted(managers[wm]), slots=slots, changed=old != desired))
    for tid, ammo in racks.items():
        units = owners[tid] & modern
        fields = arc_fields(d, tid)
        actual = tid
        if d.read(tid).get("AngleRotationMax") != YAW:
            if d.cls(tid) == BOMBER or owners[tid] - modern:
                actual = len(d.o) + len(clones)
                clones.append((actual, DONOR if d.cls(tid) == BOMBER else tid, fields))
                for uid in units:
                    wm = body(d, dict(d.read(uid)["Modules"])["WeaponManager"])
                    assert managers[wm] <= modern
                    key = "TurretDescriptorList"
                    refs = edits[wm].setdefault(key, list(d.read(wm)[key]))
                    refs[:] = [{"ref": actual} if t["ref"] == tid else t for t in refs]
            else:
                edits[tid] = fields
        arcs.append(dict(source=tid, turret=actual, units=sorted(units), ammo=ammo))
    report = dict(total_yaw_deg=120, full_salvo=salvo, atgm=masks, racks=arcs,
                  changed=sorted(edits), added=len(clones))
    return edits, clones, report


def verify(before: bytes, after: bytes, meta: dict):
    """Read the exact pair back. All off-scope records must be byte-identical."""
    if not __debug__:
        raise RuntimeError("Enable assertions for archive verification")
    src, dst = APSEditor(before), APSEditor(after)
    d, out = src.db, dst.db
    edits, clones, report = plan(d, meta)
    assert report == meta["air_salvo_update"]
    assert len(out.o) == len(d.o) + len(clones)
    assert {i for i, obj in enumerate(d.o) if out.o[i] != obj} == edits.keys()
    for oid, changes in edits.items():
        assert d.cls(oid) == out.cls(oid) and out.read(oid) == dict(d.read(oid), **changes), oid
    for oid, source, fields in clones:
        assert out.cls(oid) == FIXED and out.read(oid) == dict(d.read(source), **fields)
    for name, (offset, length) in src.sections.items():
        if name not in ("OBJE", "CHNK"):
            start, size = dst.sections[name]
            assert src.raw[offset:offset + length] == dst.raw[start:start + size], name
    changes, extra, final = plan(out, meta)
    assert not changes and not extra and final["full_salvo"] == report["full_salvo"]
    assert [(r["turret"], r["units"], r["ammo"]) for r in final["racks"]] == [
        (r["turret"], r["units"], r["ammo"]) for r in report["racks"]]
    assert final["atgm"] == [dict(r, changed=False) for r in report["atgm"]]


def build(packed: bytes, meta: dict) -> bytes:
    if not __debug__:
        raise RuntimeError("Enable assertions for archive verification")
    e = APSEditor(packed)
    edits, clones, report = plan(e.db, meta)
    if not edits and not clones:
        meta.setdefault("air_salvo_update", report)
        return packed
    for oid, donor, fields in clones:
        created = e.clone(donor, f"air-salvo/{oid}/rack")
        assert created == oid
        e.patch(created, **fields)
    for oid, fields in edits.items():
        e.patch(oid, **fields)
    result, _ = e.finish()
    meta["air_salvo_update"] = report
    verify(packed, result, meta)
    return result
