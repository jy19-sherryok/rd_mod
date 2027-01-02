"""Stage the integrated post-RD0566 gameplay and tactical plugin offline.

From the repository root:
python -B development/tools/runtime/weapon_targets/small_arms_stage.py --compile
development/tools/runtime/weapon_targets/test.cmd catalog development/build/weapon-targets/small-arms
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets import ammo_tags, elite_fire, link_registry, ship_armament, ship_armament_icons, weapon_icons
from weapon_targets.balance_overlay import (
    AircraftEditor, Edat, LOC, MEMBER, META, NDF, STAGE, briefings, digest, permissions, taipei, ub,
)
from weapon_targets.kinmen_repair import write_checked

RUNTIME = Path(__file__).resolve().parents[1]
OUT = STAGE / "small-arms"
HEADERS = STAGE.parent / "hud-repair"
CAMPAIGN = ub.TARGET / ub.TIER
TABLE = "weapon_targets_data.h"
DLL = "smoke_capture.wrgp.dll"
# Installed development metadata retains local references removed from the player package.
BASE = {
    NDF: "791ecf4d18fa4c85c9cb9dec9616b2678be19e0e7096f550603e033a0df8fa25",
    LOC: "622131fb4fcd145a9a5141cc244d79ad90936e2acf79a57cda8071c4985e3fc1",
    META: "0ed80bf1d7ffac21f844b65d057dd32eda9b34dde9f2768f744cac262689473d",
    META.parent / DLL: "3b6057c81e5bfa70a5c52db88472f5030a9763fe302fec8dfba249c84358856d",
    CAMPAIGN / NDF.name: "04d51b083fc303c7e764444c1f5f8d533965554db3f5c75f34431293bbe65730",
    CAMPAIGN / LOC.name: "54aeb70da78f5c6e25a6bdd04d325e82b90aad1825bfa1b7ed8d75e2d63cf547",
}


def sources():
    for path, expected in BASE.items():
        if digest(path) != expected:
            raise ValueError(f"Expected the installed RD0566 baseline at {path}")
    assert digest(HEADERS / "runtime" / DLL) == BASE[META.parent / DLL]
    # previous_ship.h is a diagnostic fixture, not an input to the deployed runtime.
    files = [p for p in sorted(HEADERS.glob("*.h")) if p.name != "previous_ship.h"]
    inventory = "".join(f"{p.name} {digest(p)}\n" for p in files)
    assert hashlib.sha256(inventory.encode()).hexdigest() == (
        "1450b1237c76814fdb56aeebed481d32fd872c8841f30d6e54e3ad80a1345a59"
    ), "Unexpected RD0566 runtime headers"
    return files


def sections(db, meta):
    rows = meta["ammo_tags"]["ammo"]
    assert len({row["guid"] for row in rows}) == len(rows)
    assert all(db.read(row["id"])["DescriptorId"] == row["guid"] for row in rows)
    return permissions(db, meta), "\n".join(ammo_tags.header(meta["ammo_tags"]))


def retail_profiles(original, recipe):
    dev = RUNTIME.parents[1]
    manifest = json.loads((dev / "config/game_sources.json").read_bytes())
    source, = [f for f in manifest["files"] if Path(f["path"]).name == NDF.name]
    retail = dev / "build/source-game" / source["path"]
    assert digest(retail) == source["sha256"]
    baseline = AircraftEditor(Edat(retail).get(MEMBER)).db
    cfg = json.loads(recipe.read_bytes())
    primary = cfg["primary"]
    pairs = [p for group in primary["profiles"].values() for p in group.values()]
    pairs.extend(row["pair"] for row in primary["overrides"].values())
    controls = {a for pair in pairs for a in pair} | {cfg[k]["donor"] for k in ("precision", "grenades")}
    for aid in controls:
        assert baseline.read(aid) == original.read(aid), aid
        hit = baseline.read(aid)["HitRollRule"]["ref"]
        assert baseline.read(hit) == original.read(hit), aid


def headers(out, files, original, revised, before, after):
    text = (HEADERS / TABLE).read_text()
    parts = sections(revised, after)
    for old, new in zip(sections(original, before), parts, strict=True):
        assert text.count(old) == 1, "Runtime tables disagree with the installed ammunition"
        text = text.replace(old, new)
    (out / TABLE).write_text(text)
    assert (out / TABLE).read_text() == text and all(text.count(p) == 1 for p in parts)
    for path in files:
        if path.name == "datalink_data.h":
            target = out / path.name
            target.write_text(link_registry.refresh(path.read_text(), revised, after))
            link_registry.verify(target.read_text(), revised, after)
        elif path.name != TABLE:
            shutil.copyfile(path, out / path.name)
            assert digest(out / path.name) == digest(path)
    ops = elite_fire.operators(HEADERS)
    assert ops == elite_fire.operators(out)
    pairs = list(elite_fire.candidates(original, ops))
    assert pairs == list(elite_fire.candidates(revised, ops))
    assert len(pairs) == 61 and not any(p["split"] for p in pairs)


def archives(out, archive, packed):
    write_checked(archive, out / NDF.name, {MEMBER: packed})
    # This tier shadows the entire unit table. Preserve the campaign's own exports,
    # carrier tags, briefing artwork, unit dictionaries and battle roster.
    target = out / "campaign" / ub.TIER
    target.mkdir(parents=True)
    campaign = Edat(CAMPAIGN / NDF.name)
    key, = [k for k in campaign.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin")]
    gfx = taipei.pawn_exports(taipei.gameplay(packed), campaign.get(key))
    if briefings.enabled(campaign.get(MEMBER)):
        gfx = briefings.register(gfx)
    write_checked(campaign, target / NDF.name, {MEMBER: gfx})
    units = Edat(LOC)
    updates = {k: ship_armament.labels(units.get(k)) for k in units.entries
               if k.endswith(r"\unites.dic") and "deprecated" not in k}
    write_checked(units, out / LOC.name, updates)
    local = Edat(CAMPAIGN / LOC.name)
    updates = {}
    taipei.add_labels(updates, Edat(out / LOC.name))
    sc = r"pc\localisation\sc\localisation\unites.dic"
    updates[sc] = ship_armament.labels(local.get(sc))
    write_checked(local, target / LOC.name, updates)
    ub.check_unit_overlay(out / "campaign", out / NDF.name, out / LOC.name)


def stage(compile_plugin=False):
    from weapon_targets import projectile_visuals, squad_arms

    if not __debug__ or OUT.resolve() != STAGE.resolve() / "small-arms":
        raise ValueError("Enable assertions and use the local small-arms build directory")
    if not compile_plugin and (OUT / "runtime" / DLL).exists():
        raise ValueError("Use --compile to refresh the existing candidate plugin")
    files = sources()
    ub.check_unit_overlay(ub.TARGET, NDF, LOC)
    archive = Edat(NDF)
    raw = archive.get(MEMBER)
    original = AircraftEditor(raw).db
    retail_profiles(original, squad_arms.CONFIG)
    before = json.loads(META.read_bytes())
    assert before["ndf_sha256"] == BASE[NDF]
    after = deepcopy(before)
    packed = squad_arms.build(raw, after, weapon_icons.names(LOC.parent))
    packed = projectile_visuals.build(packed, after)
    packed = ship_armament.build(packed, after)
    assert packed != raw
    OUT.mkdir(exist_ok=True)
    # Retry only within this stage. A rejected candidate never replaces the last
    # verified files, even if the compiler fails after archive generation.
    with TemporaryDirectory(dir=OUT) as temp:
        out = Path(temp)
        archives(out, archive, packed)
        ship_armament_icons.archives(out, after)
        ship_armament.phalanx.archives(out, after)
        after.update(ndf_sha256=digest(out / NDF.name), combat_tested=False)
        after["components"].extend(["small-arms", "projectile-visuals", "ship-armament", "link-targets"])
        (out / META.name).write_text(json.dumps(after, indent=2), encoding="utf-8")
        check = json.loads((out / META.name).read_bytes())
        assert check == after
        revised = AircraftEditor(Edat(out / NDF.name).get(MEMBER)).db
        projectile_visuals.verify(revised, check)
        ship_armament.verify(revised, check)
        headers(out, files, original, revised, before, check)
        if compile_plugin:
            # combat-update selects the compiler's staged-header mode. All generated
            # tables and compiler outputs come from the candidate directory.
            subprocess.run([str(RUNTIME / "smoke_self/build-capture.cmd"),
                            "weapon-targets", "combat-update", str(out)], check=True)
            binary = (out / "runtime" / DLL).read_bytes()
            assert binary[:2] == b"MZ"
            link_registry.verify_plugin(binary, revised, check)
        hashes = {p.relative_to(out).as_posix(): digest(p) for p in out.rglob("*")
                  if p.is_file() and p.suffix in (".h", ".dat", ".json", ".dll")}
        for name in hashes:
            dest = OUT / name
            if not dest.parent.resolve().is_relative_to(OUT.resolve()):
                raise ValueError(f"Unexpected candidate directory for {name}")
            dest.parent.mkdir(exist_ok=True, parents=True)
            (out / name).replace(dest)
            assert digest(dest) == hashes[name]
        print("PASS main and campaign, shared shooters, operator stocks, tags and permissions")
        for name, sha in hashes.items():
            if not name.endswith(".h"):
                print(name, sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile", action="store_true", help="Rebuild the candidate tactical plugin")
    stage(parser.parse_args().compile)
