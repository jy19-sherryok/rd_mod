"""Stage fixed-wing sensors and guided racks against the integrated game data.

From development/tools/runtime, pass the matching generated headers and a new
directory under development/build. The campaign overlay is assembled separately.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import shutil

from awacs.build_data import body
from airborne_ew.build_data import digest
from fpv.build_data import Edat, MEMBER
from weapon_targets import ammo_tags, strike_repair, weapon_icons
from weapon_targets.aps import APSEditor


WORLD = 520 / 7
CONSTANTS = r"pc\ndf\patchable\gfx\gdconstanteoriginal.ndfbin"
GUIDED_RACK = 141359  # GJ-11 LGB, a guided weapon on a fixed-wing turret.
YAW = math.radians(120)
DRONES = {"GJ-11", "GJ-2", "WING", "MQ-9", "MQ-1C"}


def select(d, meta, labels):
    """Trace stocked weapons. A LINK cluster bomb can also be guided."""
    owners = defaultdict(set)
    selected = {}
    kinds = {a["id"]: a["kind"] for a in meta["ammo_tags"]["ammo"]}
    for uid in range(len(d.o)):
        if d.cls(uid) not in ("TUniteDescriptor", "TUniteAuSolDescriptor"):
            continue
        unit = d.read(uid)
        modules = dict(unit.get("Modules", []))
        for key in ("ScannerConfiguration", "MouvementHandler", "WeaponManager"):
            if key not in modules:
                continue
            idx = body(d, modules[key])
            owners[idx].add(uid)
            if key == "WeaponManager":
                for ref in d.read(idx).get("TurretDescriptorList", []):
                    owners[ref["ref"]].add(uid)
        if not (unit.get("ClassNameForDebug", "").startswith("Unit_RD_")
                and unit.get("UnitMovingType") == 6 and "AttacheAeroport" in modules
                and "WeaponManager" in modules and any(unit.get("ShowInMenu", []))):
            continue
        manager = body(d, modules["WeaponManager"])
        wm = d.read(manager)
        for ref in wm.get("TurretDescriptorList", []):
            turret = ref["ref"]
            mounts = d.read(turret)["MountedWeaponDescriptorList"]
            for mount in mounts:
                weapon = d.read(mount["ref"])
                aid = weapon["Ammunition"]["ref"]
                ammo = d.read(aid)
                kind = kinds.get(aid)
                if (kind not in ("ATGM", "GUIDED_BOMB") or ammo.get("PorteeMaximale", 0) <= 0
                        or wm["Salves"][weapon.get("SalvoStockIndex", 0)] <= 0):
                    continue
                # These standoff cruise missiles reuse the guided bomb category.
                if labels[ammo["Name"]] == "AGM-158 JASSM":
                    continue
                assert ammo["ProjectileType"] == 5 and uid not in selected, uid
                if kind == "GUIDED_BOMB":
                    assert len(mounts) == 1, turret
                selected[uid] = dict(unit=uid, name=unit["AliasName"], kind=kind, ammo=aid,
                    manager=manager, turret=turret, scanner=body(d, modules["ScannerConfiguration"]),
                    motion=body(d, modules["MouvementHandler"]),
                    drone=unit["AliasName"].split()[0] in DRONES)
    for uid, item in selected.items():
        assert owners[item["scanner"]] == {uid}
        if item["drone"]:
            assert owners[item["motion"]] == {uid}
        if item["kind"] == "GUIDED_BOMB":
            for key in ("manager", "turret"):
                assert all(selected.get(other, {}).get("turret") == item["turret"]
                           for other in owners[item[key]]), item
    return selected


def sea_boost(entries):
    assert 6 in dict(entries)
    return [[k, round(v * 1.1) if k == 6 else v] for k, v in entries]


def apply(packed, cards, multiplier):
    editor = APSEditor(packed)
    d = editor.db
    assert d.cls(GUIDED_RACK) == "TTurretUnitDescriptor"
    assert d.read(115160)["DiscretionColorStep"][1] == 1.0
    racks = {}
    for uid, item in cards.items():
        motion = d.read(item["motion"])
        old = d.read(item["scanner"])
        distance = d.read(item["ammo"])["PorteeMaximale"] / WORLD
        altitude = motion["FlyingAltitude"] / WORLD
        # Budget a full slant range. The native open-ground threshold compares
        # horizontal distance times the target stealth and the global multiplier.
        scale = 1.1 if item["drone"] else 1.0
        reach = math.ceil(max(math.hypot(distance + 700, altitude), old["PorteeVision"] * scale / WORLD))
        optics = max(round(old["OpticalStrength"] * scale), math.ceil(reach * WORLD * multiplier))
        changes = dict(PorteeVision=reach * WORLD, OpticalStrength=optics)
        item.update(range_m=round(distance, 3), altitude_m=round(altitude, 3),
                    vision_m=reach, old_optics=old["OpticalStrength"], optics=optics)
        if item["drone"]:
            for key in ("SpecializedDetections", "SpecializedOpticalStrengths"):
                changes[key] = sea_boost(old[key])
            # The MQ variants share their source with a retail aircraft.
            source = motion["PhysicsConfiguration"]["ref"]
            radius = d.read(source)["AgilityRadiusInMeter"]
            private = editor.clone(source, f"strike-vision/{uid}/physics")
            editor.patch(private, AgilityRadiusInMeter=radius / 2)
            editor.patch(item["motion"], PhysicsConfiguration=editor.ref(private))
            item.update(old_radius_m=radius, radius_m=radius / 2,
                        sea_m=round(dict(changes["SpecializedDetections"])[6] / WORLD),
                        sea_optics=dict(changes["SpecializedOpticalStrengths"])[6])
        editor.patch(item["scanner"], **changes)
        if item["kind"] != "GUIDED_BOMB":
            continue
        old_id = item["turret"]
        if old_id not in racks:
            rack = old_id
            if d.cls(old_id) == strike_repair.BOMBER:
                # A gravity rack has no yaw limit. Keep the actual guided mount,
                # stock index and FX. F-15E and F-15SE share a manager.
                rack = editor.clone(GUIDED_RACK, f"strike-vision/{old_id}/rack")
                fields = ("MountedWeaponDescriptorList", "NbFX", "Tag", "TagIndex")
                editor.patch(rack, **{k: d.read(old_id)[k] for k in fields})
                refs = list(d.read(item["manager"])["TurretDescriptorList"])
                refs[refs.index(editor.ref(old_id))] = editor.ref(rack)
                editor.patch(item["manager"], TurretDescriptorList=refs)
            else:
                assert d.cls(old_id) == "TTurretUnitDescriptor"
            racks[old_id] = editor.patch(rack, AngleRotationMax=YAW)
        item.update(guided_rack=racks[old_id], yaw_deg=120)
    result, _ = editor.finish()
    return result


def verify(before, after, meta, labels, multiplier):
    rows = meta["strike_vision"]["cards"]
    found = select(after, meta, labels)
    assert sorted(found) == [r["unit"] for r in rows]
    assert Counter(r["kind"] for r in rows) == {"ATGM": 36, "GUIDED_BOMB": 69}
    assert sum(r["drone"] for r in rows) == 14
    assert meta["strike_vision"]["distance_factor"] == multiplier
    assert meta["strike_vision"]["ground_arc_deg"] == 120
    allowed = set()
    for r in rows:
        uid = r["unit"]
        item = found[uid]
        assert item == {k: r["guided_rack"] if k == "turret" and "guided_rack" in r else r[k]
                        for k in item}
        scan, motion = r["scanner"], r["motion"]
        allowed.add(scan)
        old, new = before.read(scan), after.read(scan)
        assert new["UnitType"] == 4
        needed = math.hypot(after.read(r["ammo"])["PorteeMaximale"] + 700 * WORLD,
                            after.read(motion)["FlyingAltitude"])
        assert new["PorteeVision"] >= needed and new["OpticalStrength"] >= needed * multiplier
        assert math.isclose(new["PorteeVision"] / WORLD, r["vision_m"], abs_tol=.001)
        expected = dict(old, PorteeVision=new["PorteeVision"], OpticalStrength=r["optics"])
        if r["drone"]:
            for key in ("SpecializedDetections", "SpecializedOpticalStrengths"):
                expected[key] = sea_boost(old[key])
            allowed.add(motion)
            src = before.read(motion)["PhysicsConfiguration"]["ref"]
            dest = after.read(motion)["PhysicsConfiguration"]["ref"]
            assert dest >= len(before.o)
            assert after.read(dest) == dict(before.read(src),
                AgilityRadiusInMeter=before.read(src)["AgilityRadiusInMeter"] / 2)
            assert after.read(motion) == dict(before.read(motion), PhysicsConfiguration={"ref": dest})
        assert expected == new
        if r["kind"] == "GUIDED_BOMB":
            old_id, rack = r["turret"], r["guided_rack"]
            turret = after.read(rack)
            assert after.cls(rack) == "TTurretUnitDescriptor" and math.isclose(
                turret["AngleRotationMax"], YAW, abs_tol=1e-6)
            original = before.read(old_id)
            if old_id == rack:
                allowed.add(old_id)
                assert turret == dict(original, AngleRotationMax=turret["AngleRotationMax"])
            else:
                assert before.cls(old_id) == strike_repair.BOMBER and rack >= len(before.o)
                allowed.add(r["manager"])
                manager = before.read(r["manager"])
                refs = [v if v["ref"] != old_id else {"ref": rack} for v in manager["TurretDescriptorList"]]
                assert after.read(r["manager"]) == dict(manager, TurretDescriptorList=refs)
                for k in ("MountedWeaponDescriptorList", "Tag", "TagIndex", "NbFX"):
                    assert turret[k] == original[k]
    assert {i for i, obj in enumerate(before.o) if after.o[i] != obj} == allowed
    if "strike_repair" in meta:
        assert not strike_repair._plan(after)["changed"]


def headers(previous, output, d, meta):
    from weapon_targets.balance_overlay import permissions, rounds
    src = previous / "weapon_targets_data.h"
    text = src.read_text()
    assert "RD_STRIKE_VISION" not in text and "RD_GROUND_CRUISE_ACCURACY" not in text
    assert text.count(permissions(d, meta)) == 1
    assert text.count("\n".join(ammo_tags.header(meta["ammo_tags"]))) == 1
    assert (previous / "spectrum_data.h").read_text().count(rounds(d, meta)) == 1
    verify_drones(d, meta, text)
    for f in previous.glob("*.h"):
        if f != src:
            shutil.copyfile(f, output / f.name)
    (output / src.name).write_text(text + "\n" + header(d, meta))


def guid_literal(d, uid):
    guid = bytes.fromhex(d.read(uid)["DescriptorId"])
    return "Guid{{" + ",".join(map(str, guid)) + "}}"


def verify_drones(d, meta, text):
    """Audit all UNMAN fixed wings, including ship-only and alternate weapons."""
    registry = text.split(" unman_units{{", 1)[1].split("}};", 1)[0]
    armed = set()
    for uid in range(len(d.o)):
        if d.cls(uid) != "TUniteAuSolDescriptor":
            continue
        unit = d.read(uid)
        modules = dict(unit.get("Modules", []))
        if "AttacheAeroport" not in modules or guid_literal(d, uid) not in registry:
            continue
        if unit.get("AliasName") in ("SWITCHBLADE 300", "SWITCHBLADE 600"):
            continue  # Single-use munitions.
        manager = d.read(body(d, modules["WeaponManager"]))
        for ref in manager.get("TurretDescriptorList", []):
            for mounted in d.read(ref["ref"])["MountedWeaponDescriptorList"]:
                mount = d.read(mounted["ref"])
                ammo = d.read(mount["Ammunition"]["ref"])
                if manager["Salves"][mount.get("SalvoStockIndex", 0)] > 0 and (
                        ammo.get("PorteeMaximale", 0) > 0 or ammo.get("PorteeMaximaleBateaux", 0) > 0):
                    armed.add(uid)
    assert armed == {r["unit"] for r in meta["strike_vision"]["cards"] if r["drone"]}


def header(d, meta):
    ids = sorted((r["unit"] for r in meta["strike_vision"]["cards"]),
                 key=lambda i: d.read(i)["DescriptorId"])
    assert len({d.read(i)["DescriptorId"] for i in ids}) == len(ids)
    extra = ["#define RD_STRIKE_VISION 1", "namespace rd::weapon_targets::data {",
             f"inline constexpr std::array<Guid,{len(ids)}> strike_aircraft{{{{"]
    extra.extend(guid_literal(d, uid) + "," for uid in ids)
    extra.extend(["}};", "}", ""])
    return "\n".join(extra)


def distance_factor(archive):
    return APSEditor(archive.get(CONSTANTS)).db.read(0)["MultiplicateurDistancePourBonusDissimulation"]


def build(packed, meta, labels, factor):
    assert "strike_vision" not in meta
    d = APSEditor(packed).db
    cards = select(d, meta, labels)
    result = apply(packed, cards, factor)
    meta.update(strike_vision=dict(ground_arc_deg=120, margin_m=700, poor_stealth=1,
                distance_factor=factor, cards=list(cards.values())), combat_tested=False)
    verify(d, APSEditor(result).db, meta, labels, factor)
    return result


def verify_build(folder, archive, meta, gameplay=None):
    before = (folder / "before-strike-vision.ndfbin").read_bytes()
    after = APSEditor(archive.get(MEMBER) if gameplay is None else gameplay).db
    verify(APSEditor(before).db, after, meta, weapon_icons.names(folder), distance_factor(archive))
    text = (folder / "weapon_targets_data.h").read_text()
    assert text.endswith(header(after, meta))
    verify_drones(after, meta, text)
    return before


def stage(previous, output, base_ndf=None, base_meta=None, check_installed=False):
    from weapon_targets.balance_overlay import LOC, META, NDF, STAGE
    from weapon_targets.kinmen_repair import write_checked
    if not __debug__ or not output.resolve().is_relative_to(STAGE.resolve().parent):
        raise ValueError("Enable assertions and use a fresh directory under development/build")
    base_ndf, base_meta = base_ndf or NDF, base_meta or META
    assert digest(base_ndf) == "698aff07af40a9419d914ea3740a38212b1ff255f3dbca092c9e16275a4c374d"
    assert digest(base_meta) == "b81f3c236e05a4d307b352067a10b750b3e3e8ce3bda42a2593404bc17050432"
    archive = Edat(base_ndf)
    packed = archive.get(MEMBER)
    d = APSEditor(packed).db
    meta = json.loads(base_meta.read_bytes())
    labels = weapon_icons.names(LOC.parent)
    factor = distance_factor(archive)
    result = build(packed, meta, labels, factor)
    cards = meta["strike_vision"]["cards"]
    if check_installed:
        live = Edat(NDF)
        assert live.get(MEMBER) == result and json.loads(META.read_bytes()) == meta
        assert live.entries.keys() == archive.entries.keys()
        assert all(archive.get(k) == live.get(k) for k in archive.entries if k != MEMBER)
        text = (output / "weapon_targets_data.h").read_text()
        assert text == (previous / "weapon_targets_data.h").read_text() + "\n" + header(d, meta)
        verify_drones(d, meta, text)
        dll = "smoke_capture.wrgp.dll"
        for src, installed in ((output / NDF.name, NDF), (output / META.name, META),
                               (output / "runtime" / dll, META.parent / dll)):
            assert digest(src) == digest(installed)
            print("PASS installed", installed.name, digest(installed))
        return
    output.mkdir(parents=True, exist_ok=False)
    headers(previous, output, d, meta)
    write_checked(archive, output / NDF.name, {MEMBER: result})
    (output / META.name).write_text(json.dumps(meta, indent=2))
    readback = APSEditor(Edat(output / NDF.name).get(MEMBER)).db
    verify(d, readback, json.loads((output / META.name).read_bytes()), labels, factor)
    with (output / "strike_vision.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in cards for k in r)))
        writer.writeheader()
        writer.writerows(cards)
    print(f"PASS {len(cards)} fixed-wing cards, 14 UCAVs, 69 guided racks, archive readback")
    print("NDF", digest(output / NDF.name), "metadata", digest(output / META.name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base-ndf", type=Path)
    parser.add_argument("--base-meta", type=Path)
    parser.add_argument("--check-installed", action="store_true")
    args = parser.parse_args()
    stage(args.headers, args.output, args.base_ndf, args.base_meta, args.check_installed)
