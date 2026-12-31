"""Private amphibious movement for the deployed Zubr. The naval ticket stays at sea."""

import argparse
import json
import math
from pathlib import Path
import shutil

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets import water_speed

SEA = "Unit_RD_SPECIAL_ZUBR_Sea"
TICKET = "Unit_RD_SPECIAL_ZUBR"
MOVE = "MouvementHandler"
YUQING = 20290
BARGE = 20260
SCALE = 52.


def modules(db, uid):
    return dict(db.read(uid)["Modules"])


def controller(db, uid, slot):
    return db.read(body(db, modules(db, uid)[slot]))


def craft(db):
    wanted = {SEA, TICKET}
    found = {}
    for uid in range(len(db.o)):
        if db.cls(uid) != "TUniteAuSolDescriptor":
            continue
        name = db.read(uid).get("ClassNameForDebug")
        if name in wanted:
            assert name not in found
            found[name] = uid
    assert found.keys() == wanted
    return found[SEA], found[TICKET]


def profile(db, record):
    uid = record["unit"]
    unit = db.read(uid)
    motion = controller(db, uid, MOVE)
    assert unit["ClassNameForDebug"] == SEA and unit["Factory"] == 12
    assert unit["UnitMovingType"] == motion["UnitMovingType"] == 8
    assert motion["VehicleSubType"] == 3 and not motion.get("TerrainsToIgnoreMask")
    land = motion["Maxspeed"] / SCALE
    assert unit["VitesseCombat"] == motion["Maxspeed"]
    assert land == record["land_kmh"] > 0
    assert math.isclose(land * (1 + motion["SpeedBonusOnRoad"]), record["road_kmh"], abs_tol=1e-4)
    for i in water_speed.SURFACES:
        terrain = db.read(i)
        normal = controller(db, YUQING, MOVE)["Maxspeed"] * terrain["SpeedModifierBoats"]
        assert math.isclose(normal, record["water_kmh"] * SCALE, rel_tol=1e-6)
    return dict(unit=uid, name="ZUBR", guid=unit["DescriptorId"], moving=8,
                land=land, water=record["water_kmh"])


def build(packed, report, spec):
    if not __debug__:
        raise RuntimeError("Assertions are required for NDF edits")
    editor = APSEditor(packed)
    db = editor.db
    uid, ticket = craft(db)
    company = controller(db, uid, "CompanyUnit")["CompanyDescriptor"]["ref"]
    assert db.read(company)["ClassNameForDebug"] == "Company_RD_SPECIAL_ZUBR_Sea"
    data = modules(db, uid)
    assert data[MOVE] == modules(db, YUQING)[MOVE] == modules(db, ticket)[MOVE]
    assert db.read(uid)["UnitMovingType"] == db.read(company)["UnitMovingType"] == 9
    assert db.read(BARGE)["ClassNameForDebug"] == "Unit_Barge_PACT"
    barge = controller(db, BARGE, MOVE)
    assert (barge["UnitMovingType"], barge["VehicleSubType"]) == (8, 3)
    assert controller(db, BARGE, "Transporter") == controller(db, uid, "Transporter")
    assert 0 < spec["land_kmh"] <= spec["road_kmh"]
    speed = spec["land_kmh"] * SCALE
    # Keep turn time, acceleration, terrain gates and small-vessel damage.
    selector, motion = editor.selector(data[MOVE]["ref"], "zubr/amphibious",
        UnitMovingType=8, VehicleSubType=3, Maxspeed=speed,
        SpeedBonusOnRoad=spec["road_kmh"] / spec["land_kmh"] - 1.)
    data[MOVE] = editor.ref(selector)
    editor.patch(uid, Modules=list(data.items()), UnitMovingType=8, VitesseCombat=speed)
    editor.patch(company, UnitMovingType=8)
    record = dict(unit=uid, ticket=ticket, company=company, selector=selector,
                  motion=motion, **spec)
    revised = editor.finish()[0]
    verify(packed, revised, record, spec)
    report["zubr_motion"] = record
    report["components"].append("zubr-motion")
    report["combat_tested"] = False
    return revised


def verify(packed, revised, record, spec):
    a, b = (APSEditor(raw).db for raw in (packed, revised))
    uid, ticket = craft(a)
    assert (uid, ticket) == (record["unit"], record["ticket"])
    assert all(record[k] == v for k, v in spec.items())
    company = controller(a, uid, "CompanyUnit")["CompanyDescriptor"]["ref"]
    assert company == record["company"] and b.read(company) == dict(a.read(company), UnitMovingType=8)
    assert len(b.o) == len(a.o) + 2
    assert {i for i, obj in enumerate(a.o) if b.o[i] != obj} == {uid, company}
    selector, motion = record["selector"], record["motion"]
    assert {selector, motion} == {len(a.o), len(a.o)+1}
    mods = modules(a, uid)
    assert b.read(selector) == dict(a.read(mods[MOVE]["ref"]), Default={"ref": motion})
    mods[MOVE] = {"ref": selector}
    speed = spec["land_kmh"] * SCALE
    assert b.read(uid) == dict(a.read(uid), Modules=[[k, v] for k, v in mods.items()],
                               UnitMovingType=8, VitesseCombat=speed)
    m = controller(b, uid, MOVE)
    assert m == dict(controller(a, uid, MOVE), UnitMovingType=8, VehicleSubType=3,
                     Maxspeed=speed, SpeedBonusOnRoad=m["SpeedBonusOnRoad"])
    profile(b, record)
    assert b.read(ticket)["Factory"] == 12 and b.read(ticket)["UnitMovingType"] == 9
    assert controller(b, uid, "Transporter")["Categories"] == ["barge"]
    assert controller(b, uid, "ScannerConfiguration")["UnitType"] == 6
    assert "Transportable" not in mods
    assert {57, 110}.issubset(controller(b, uid, "Flags")["InitialFlagSet"])
    assert controller(b, company, "ModernWarfareOrderable")["CanLoadUnit"]


def stage(source, out, installed=False):
    """Derive an incremental candidate from a matched unit archive and runtime headers."""
    from weapon_targets.balance_overlay import CONFIG, NDF, META, Edat, MEMBER, STAGE, digest
    from weapon_targets import small_craft, strike_vision, zubr_guns
    from weapon_targets.kinmen_repair import write_checked

    if not __debug__ or not out.resolve().is_relative_to(STAGE.resolve().parent):
        raise ValueError("Use validation and a new folder under development/build")
    base, meta = source / NDF.name, source / META.name
    assert digest(base) == "aad54f9aa3159c1c8f2c945a523f1cf7aee5bc08f9188c207575630ead2007b7"
    assert digest(meta) == "d2e11cfcc235e8c415fd5f577dd83f469b165299b03bb4179030b10c146e47b8"
    spec = json.loads(CONFIG.read_bytes())["zubr_motion"]
    report = json.loads(meta.read_bytes())
    archive = Edat(base)
    raw = archive.get(MEMBER)
    before = APSEditor(raw).db
    water = "water_speed_data.h"
    assert (source / water).read_text() == water_speed.header(water_speed.profiles(before, report))
    assert (source / "weapon_targets_data.h").read_text().endswith(strike_vision.header(before, report))
    packed = build(raw, report, spec)
    assert small_craft.repair(packed)[0] == packed
    if not installed:
        assert digest(NDF) == digest(base) and digest(META) == digest(meta)
        assert digest(META.parent / "smoke_capture.wrgp.dll") == digest(source / "runtime/smoke_capture.wrgp.dll")
        out.mkdir(parents=True, exist_ok=False)
        for header in source.glob("*.h"):
            if header.name != water:
                shutil.copyfile(header, out / header.name)
        write_checked(archive, out / NDF.name, {MEMBER: packed})
        (out / META.name).write_text(json.dumps(report, indent=2))
        rows = water_speed.profiles(APSEditor(packed).db, report)
        (out / water).write_text(water_speed.header(rows))
    else:
        assert digest(NDF) == digest(out / NDF.name) and digest(META) == digest(out / META.name)
        assert digest(META.parent / "smoke_capture.wrgp.dll") == digest(out / "runtime/smoke_capture.wrgp.dll")
    actual = Edat(NDF if installed else out / NDF.name)
    assert actual.entries.keys() == archive.entries.keys()
    for k in archive.entries:
        assert actual.get(k) == (packed if k == MEMBER else archive.get(k)), k
    assert json.loads((out / META.name).read_bytes()) == report
    db = APSEditor(actual.get(MEMBER)).db
    zubr_guns.verify(db)
    assert (out / water).read_text() == water_speed.header(water_speed.profiles(db, report))
    for f in source.glob("*.h"):
        if f.name != water:
            assert digest(f) == digest(out / f.name)
    print("PASS naval ticket, amphibious hull, dual guns, transport, speed and isolation",
          report["zubr_motion"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check-installed", action="store_true")
    args = parser.parse_args()
    stage(args.source, args.output, args.check_installed)
