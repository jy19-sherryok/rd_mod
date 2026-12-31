"""Build and verify the post-Zubr combat revision. No game launch or installation."""
import argparse
import json
from pathlib import Path
import shutil

from weapon_targets import air_salvo_update, landing_smoke, naval_cycle, vls_maneuver
from weapon_targets.aps import APSEditor

TABLE = "weapon_targets_data.h"
PARTS = ("air_salvo_update", "naval_cycle", "vls_maneuver", "landing_smoke")


def build(raw, meta, text):
    if not __debug__ or any(k in meta for k in PARTS):
        raise ValueError("Use assertions and an unmodified input for this stage")
    packed = air_salvo_update.build(raw, meta)
    packed = naval_cycle.build(packed, meta)
    packed = vls_maneuver.build(packed, meta)
    packed = landing_smoke.build(packed, meta)
    text = landing_smoke.header(vls_maneuver.header(text, meta), meta)
    assert text == landing_smoke.header(vls_maneuver.header(text, meta), meta)
    if "combat-update" not in meta["components"]:
        meta["components"].append("combat-update")
    meta["combat_tested"] = False
    return packed, text


def verify_build(folder, meta, packed):
    import copy
    before = (folder / "before-combat-update.ndfbin").read_bytes()
    text = (folder / "before-combat-update.h").read_text()
    old = copy.deepcopy(meta)
    for key in PARTS:
        del old[key]
    old["components"] = [k for k in old["components"] if k not in
                         ("combat-update", "vls-maneuver", "landing-smoke")]
    expected, header = build(before, old, text)
    assert packed == expected and (folder / TABLE).read_text() == header
    assert all(old[k] == meta[k] for k in PARTS)
    return before


def stage(source, out, installed=False):
    from weapon_targets.balance_overlay import META, NDF, Edat, MEMBER, STAGE, digest
    from weapon_targets import small_craft, strike_vision, water_speed, zubr_guns
    from weapon_targets.kinmen_repair import write_checked

    if not __debug__ or not out.resolve().is_relative_to(STAGE.resolve().parent):
        raise ValueError("Use validation and a new folder under development/build")
    base = source / NDF.name
    meta = source / META.name
    dll = "runtime/smoke_capture.wrgp.dll"
    assert digest(base) == "09be7c9c347b92ffad020ab385b5ed288e217e855935a5d6dbaf41fea0e01986"
    assert digest(meta) == "577957d541c7069660f1a72be7adc31770d2ef4b06228ba90adbdf87284249e1"
    assert digest(source / dll) == "c4942fd38b0fb5d77bdd33be78472ac2f18045a90cd081ac8f5e3f562d5462c8"
    current = out if installed else source
    for dest, item in [(NDF, NDF.name), (META, META.name), (META.parent / Path(dll).name, dll)]:
        assert digest(dest) == digest(current / item), dest
    report = json.loads(meta.read_bytes())
    archive = Edat(base)
    raw = archive.get(MEMBER)
    header = (source / TABLE).read_text()
    packed, text = build(raw, report, header)
    if not installed:
        out.mkdir(parents=True, exist_ok=False)
        for path in source.glob("*.h"):
            if path.name != TABLE:
                shutil.copyfile(path, out / path.name)
        (out / TABLE).write_text(text)
        write_checked(archive, out / NDF.name, {MEMBER: packed})
        (out / META.name).write_text(json.dumps(report, indent=2))
    actual = Edat(NDF if installed else out / NDF.name)
    assert actual.entries.keys() == archive.entries.keys()
    for k in archive.entries:
        assert actual.get(k) == (packed if k == MEMBER else archive.get(k)), k
    assert json.loads((out / META.name).read_bytes()) == report
    for path in source.glob("*.h"):
        if path.name != TABLE:
            assert digest(path) == digest(out / path.name)
    assert (out / TABLE).read_text() == text
    db = APSEditor(actual.get(MEMBER)).db
    zubr_guns.verify(db)
    naval_cycle.verify_dust(db, report["zubr_motion"]["unit"])
    assert small_craft.repair(packed)[0] == packed
    assert (out / "water_speed_data.h").read_text() == water_speed.header(water_speed.profiles(db, report))
    assert text.endswith(strike_vision.header(db, report))
    strike_vision.verify_drones(db, report, text)
    print("PASS", "installed" if installed else "candidate", ", ".join(PARTS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check-installed", action="store_true")
    args = parser.parse_args()
    stage(args.source, args.output, args.check_installed)
