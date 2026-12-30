"""Build or check the paired UB/weapon-targets overlay. Never starts the game."""
import argparse
import json
from pathlib import Path
import shutil

from weapon_targets import small_craft, zubr_guns, zubr_rig
from weapon_targets.balance_overlay import Edat, MEMBER, LOC, META, NDF, briefings, taipei, ub
from weapon_targets.kinmen_repair import write_checked
from weapon_targets.aps import APSEditor
from fpv.deploy import ACTIVE
from campaign_editor import SAVE
from sea_escorts import command_ships, equip, patch_decks, verify_decks

CARRIER = {
    "116084/130278/ZZ_1.dat": ("skeleton_common", "skeleton_ger"),
    "130278/131544/ZZ_1.dat": ("mesh_all", "skeleton_all", "skeleton_us"),
}
FOLDER = "pc\\mesh\\pack\\gfxdescriptor\\"
CAMPAIGN = Path(ub.TIER)/NDF.name
UNIT = NDF.relative_to(ACTIVE)
SCRIPT = r"\campdyn_ub\ndfscripting.ndfbin"


def read(p):
    return json.loads(p.read_bytes())


def rigs(base, out=None):
    for rel, names in CARRIER.items():
        pack = Edat(base / rel)
        changes = {}
        for name in names:
            member = FOLDER + name + ".spk"
            patch = zubr_rig.meshes if name == "mesh_all" else zubr_rig.skeletons
            changes[member] = patch(pack.get(member), verify=out is None)
        if out:
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            write_checked(pack, dest, changes)
        print("PASS", rel, names, flush=True)


def verify(base=ACTIVE, campaign=ub.TARGET):
    if not __debug__:
        raise RuntimeError("Run without -O")
    ub.check_unit_overlay(campaign, base / UNIT, LOC)
    primary = Edat(base / UNIT).get(MEMBER)
    tactical = Edat(campaign / CAMPAIGN)
    gfx = tactical.get(MEMBER)
    key, = [k for k in tactical.entries if k.endswith(SCRIPT)]
    script = tactical.get(key)
    plan = read(SAVE)
    results = verify_decks(plan, gfx, script)
    for raw in (primary, gfx):
        zubr_guns.verify(APSEditor(raw).db)
        assert small_craft.repair(raw)[0] == raw
    meta = read(base / META.name)
    for rel in CARRIER:
        assert ub.sha(base / rel) == meta["c625"]["resources"][rel]["sha256"]
    rigs(base)
    print("PASS campaign & units", results, flush=True)
    return results


def stage(dst):
    if not __debug__:
        raise RuntimeError("Run without -O")
    dst.mkdir(parents=True, exist_ok=False)
    units, campaign = dst / "units", dst / "campaign"
    (units / UNIT).parent.mkdir(parents=True)
    (campaign / ub.TIER).mkdir(parents=True)
    ub.check_unit_overlay(ub.TARGET, NDF, LOC)
    plan = read(SAVE)
    previous = read(ub.WORK / "built-project.json")
    live = Edat(ub.TARGET / CAMPAIGN)
    old_gfx = live.get(MEMBER)
    changes = equip(previous, command_ships(ub.editor(old_gfx).template, previous["groups"]))
    assert previous == plan, "Build any unrelated strategic edits separately"
    primary = Edat(NDF)
    armed = zubr_guns.repair(primary.get(MEMBER))
    revised, targeting = small_craft.repair(armed)
    small_craft.verify(armed, revised, targeting)
    assert zubr_guns.repair(revised) == revised
    write_checked(primary, units / UNIT, {MEMBER: revised})
    key, = [k for k in live.entries if k.endswith(SCRIPT)]
    script, report = patch_decks(plan, old_gfx, live.get(key))
    assert patch_decks(plan, old_gfx, script)[0] == script
    gfx = taipei.pawn_exports(taipei.gameplay(revised), script)
    if briefings.enabled(old_gfx):
        gfx = briefings.register(gfx)
    write_checked(live, campaign / CAMPAIGN, {MEMBER: gfx, key: script})
    # For the regular overlay validator only. No dictionaries are installed.
    shutil.copyfile(ub.TARGET / ub.TIER / LOC.name, campaign / ub.TIER / LOC.name)
    print("Staged", changes, report, flush=True)
    rigs(ACTIVE, units)
    meta = read(META)
    for rel in CARRIER:
        row = meta["c625"]["resources"][rel]
        assert row["sha256"] == ub.sha(ACTIVE / rel)
        row["sha256"] = ub.sha(units / rel)
    meta["small_craft"] = targeting
    meta["zubr_guns"] = dict(ammo=zubr_guns.AMMO, salvos_per_mount=zubr_guns.STOCK,
                             mounts=zubr_rig.MOUNTS, verified_in_game=False)
    (units / META.name).write_text(json.dumps(meta, indent=2), encoding="utf8")
    assert verify(units, campaign) == report
    (dst / "audit.json").write_text(json.dumps(dict(
        changes=changes, installed_decks=report, project=ub.sha(SAVE),
        targeting=targeting, base=ub.sha(NDF), script=ub.sha(ub.TARGET / CAMPAIGN),
        new_base=ub.sha(units / UNIT), new_campaign=ub.sha(campaign / CAMPAIGN)
    ), indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="fresh output path; omit to verify installed data")
    args = parser.parse_args()
    if args.stage:
        stage(args.stage.resolve())
    else:
        verify()
