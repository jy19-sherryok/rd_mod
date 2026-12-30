"""Update an installed UB strategic campaign without reverting units or tactical maps."""

import json
import shutil
import subprocess
import sys
import time
import zlib

import numpy as np

import business as ub
import taipei
from campaign_catalog import cards
from campaign_editor import SAVE, atomic
from formation_build import apply_groups
from project import check
from spatial import spatial_index


STAGE = ub.WORK.parent / "strategic-update"
INDEX = ub.WORK / "installed.json"
SCRIPTS = (r"\ndfscripting.ndfbin", r"\ndfscriptingforalternative1.ndfbin")


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2).encode())


def validate_cards(plan, graph, labels):
    """Object IDs can shift when the gameplay archive is regenerated."""
    catalog = cards(graph, labels)
    for group in plan["groups"]:
        if group["arrival"] != "start" and not plan.get("day0"):
            continue
        model = group.get("appearance")
        if model and model["kind"] == "unit":
            if catalog.get(model["id"], {}).get("name") != model["name"]:
                raise ValueError("请核对棋子外形 " + model["name"])
        for row in group["units"]:
            pair = [row.get("unitId"), row.get("transportId")]
            name = " ＋ ".join(catalog.get(i, {}).get("name", "") for i in pair if i)
            if name != row["unit"]:
                raise ValueError(f"单位编号已改变，请核对 {row['unit']} ({name})")


def patch(target, edits):
    original = ub.Edat(target)
    assert edits.keys() <= original.entries.keys()
    original.write(target, edits)
    actual = ub.Edat(target)
    assert original.entries.keys() == actual.entries.keys()
    for key in actual.entries:
        assert actual.get(key) == (edits[key] if key in edits else original.get(key)), key


def build():
    if not __debug__:
        raise RuntimeError("Campaign synchronisation requires validation")
    STAGE.mkdir(parents=True, exist_ok=True)
    source = ub.sha(SAVE)
    plan = check(load(SAVE))
    if ub.sha(ub.GAME / "WarGame3.exe") != ub.ENGINE:
        raise ValueError("Unrecognized game version")
    for path, digest in ub.SOURCES.items():
        if path.is_relative_to(ub.PC) and ub.sha(path) != digest:
            raise ValueError(f"Unexpected original archive: {path}")
    expected = load(INDEX)
    before = STAGE / f"before-{time.time_ns()}"
    before.mkdir()
    for name in expected:
        src = ub.TARGET / name
        dst = ub.DIST / name
        assert src.resolve().is_relative_to(ub.TARGET.resolve())
        assert ub.sha(src) == expected[name], name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        assert ub.sha(dst) == expected[name]
    save(before / "installed.json", expected)
    import day0_build
    tier = ub.DIST / ub.TIER
    ub.check_unit_overlay(ub.DIST, next(iter(ub.SOURCES)), ub.UNITS)
    ndf, data, labels = (ub.Edat(tier / name) for name in ("NDF_Win.dat", "DataMap.dat", "ZZ_Win.dat"))
    base = ub.Edat(next(iter(ub.SOURCES)))
    files = {taipei.GFX: taipei.gameplay(base.get(taipei.GFX))}
    validate_cards(plan, ub.editor(files[taipei.GFX]).template, labels)
    for key in base.entries:
        if ub.OLD.lower() in key and key.endswith(SCRIPTS):
            files[ub.rename(key)] = ub.branch(base.get(key))
    assert len(files) == 3
    files[ub.MENU] = ub.independent_campaign(ndf.get(ub.MENU))

    ub.prepare_terrain(plan)
    shutil.copy2(ub.WORK / ub.MAP.name, ub.DIST / ub.MAP)
    raw = ub.Edat(ub.DIST / ub.MAP).get(r"output\heightfieldhighdef.tgv_pc")
    field = np.frombuffer(zlib.decompress(raw[raw.index(b"ZIPO") + 8:]), "<u2").reshape(3840, 3840)
    scene = next(k for k in data.entries if ("\\" + ub.NEW.lower() + "\\") in k and k.endswith("leveldesign.scenario"))
    spatial = next(k for k in data.entries if ("\\" + ub.NEW.lower() + "\\") in k and "campagnedynamiquezone" in k)
    original = ub.Edat(ub.PC / "48574/DataMap.dat")
    stock = ub.Edat(ub.PC / "48574/ZZ_Win.dat")
    dev = next(k for k in stock.entries if ub.OLD.lower() in k and "\\dev\\" in k
               and k.endswith("leveldesignlocalisation.dic"))
    donor = "campdyn_2nd_korean_war"
    sectors = {}
    design, names = ub.opening(
        original.get(scene.replace(ub.NEW.lower(), ub.OLD.lower())), ub.WORK, stock.get(dev),
        original.get(scene.replace(ub.NEW.lower(), donor)), stock.get(dev.replace(ub.OLD.lower(), donor)),
        field, plan, sectors,
    )
    day0_build.counter_keys(plan, sectors)
    subprocess.run([str(ub.ROOT / "campaign/tools/camera.cmd")], check=True)
    index = spatial_index(original.get(spatial.replace(ub.NEW.lower(), ub.OLD.lower())),
                          design, ub.strategic_plan(plan)[1])
    patch(tier / "DataMap.dat", {scene: design, spatial: index})
    groups = apply_groups(files, plan, sectors)
    import briefings
    story = None
    if briefings.enabled(ndf.get(taipei.GFX)):
        files[taipei.GFX] = briefings.register(files[taipei.GFX])
        story = briefings.Script()
    files[taipei.UI] = taipei.patch_ui(base.get(taipei.UI))
    import shop_art
    if shop_art.PREFIX.encode() in ub.unpack_ndf(ndf.get(taipei.UI))[0]:
        script, = [k for k in files if k.endswith(shop_art.NDF)]
        files[script] = shop_art.bind(files[script], plan)
        files[taipei.UI] = shop_art.export_ui(files[taipei.UI])
        shop_art.validate(files[script], plan, files[taipei.UI])
    patch(tier / "NDF_Win.dat", files)
    edits = {}
    if plan.get("day0"):
        import day0_events
        from day0 import ALERT
        stage=None
        if plan.get("straitStage"):
            import stage_events, korea_guide
            # The two scripted ownership requests use the map's native sector
            # name. Refuse to ship a script/plugin mismatch after a map edit.
            signal,=[z for z in plan["zones"] if z["name"]==stage_events.UNITY_SIGNAL]
            assert sectors[signal["id"]]==stage_events.UNITY_NATIVE
            stage=stage_events.compose(plan,stage_events.sector_guids(design,plan),story)
            groups.update({bytes.fromhex(korea_guide.token(k)):v for k,v in stage_events.OBJECTIVES.items()})
        sources = ub.Edat(ub.PC / "49964/58710/ZZ_Win.dat")
        for key in sources.entries:
            if ub.OLD.lower() in key and key.endswith("effetmap.xyz"):
                edits[ub.rename(key)] = stage.pack(sources.get(key)) if stage else day0_events.build(sources.get(key),plan)
        assert len(edits)==2
    for key in labels.entries:
        if "deprecated" in key:
            continue
        if ("\\" + ub.NEW.lower() + "\\") in key and key.endswith("leveldesignlocalisation.dic"):
            values = names
        elif key.endswith(r"\battlegroup.dic"):
            values = groups
        elif plan.get("day0") and ("\\" + ub.NEW.lower() + "\\") in key and key.endswith(r"\localization.dic"):
            values = {day0_events.LINE.to_bytes(8,"little"): ALERT,
                      day0_events.BUTTON.to_bytes(8,"little"): ("Acknowledge","收到")}
            if stage: values=story.words if story else stage_events.dictionary()
        elif plan.get("straitStage") and key.endswith(r"localisation\maps.dic") and ub.TOKENS["Length"] in ub.dictionary(labels.get(key)):
            from strait_endings import MENU
            values={ub.TOKENS["Length"]:MENU}
        else:
            continue
        edits[key] = ub.localisation(labels.get(key), values, "\\tc\\" in key)
    if r"pc\localisation\sc\localisation\unites.dic" in labels.entries:
        sys.path.insert(0, str(ub.ROOT / "development/tools/localization"))
        from campaign_sc import refresh
        # simulate() discards and regenerates these private tactical copies
        # below. Retail scenarios need not have an SC dictionary of their own.
        current = {k: edits[k] if k in edits else labels.get(k) for k in labels.entries
                   if "\\wg3_campdyn_ubt_" not in k}
        edits.update(refresh(current, plan, files[taipei.GFX]))
    patch(tier / "ZZ_Win.dat", edits)
    import campaign_cover
    if campaign_cover.ALT in expected:
        campaign_cover.build(tier)
    else:
        patch(tier / "Data.dat", ub.briefing(ub.WORK))
    if any(z.get("battle") for z in plan["zones"]):
        from battle_export import simulate
        simulate(plan, tier)
    assert load(INDEX) == expected and ub.sha(SAVE) == source
    save(ub.WORK / "built-project.json", plan)
    hashes = {k: ub.sha(ub.DIST / k) for k in expected}
    save(ub.WORK / "build.json", hashes)
    save(STAGE / "candidate.json", dict(index=expected, project=source, files=hashes))
    print("Changes:", [k for k in expected if expected[k] != hashes[k]])
    audit(ub.DIST)


def audit(folder):
    if not __debug__:
        raise RuntimeError("Campaign synchronisation requires validation")
    state = load(STAGE / "candidate.json")
    if ub.sha(SAVE) != state["project"]:
        raise ValueError("Project changed. Rebuild the candidate.")
    manifest = load(folder / "mod.json")
    assert set(state["files"]) == set(manifest["packs"]) | {ub.PLUGIN, "mod.json"}
    for name, digest in state["files"].items():
        assert ub.sha(folder / name) == digest, name
    ub.check_unit_overlay(folder, next(iter(ub.SOURCES)), ub.UNITS)
    return manifest


if __name__ == "__main__":
    command, = sys.argv[1:]
    if command == "build":
        build()
    elif command == "install":
        sys.path.insert(0, str(ub.ROOT / "development/tools/maps/taipei"))
        from deploy import activate

        def publication(folder):
            # activate uses this list to back up, publish and roll back files.
            # The loader discovers the plugin separately from mod.json packs.
            manifest = audit(folder)
            return manifest | {"packs": [*manifest["packs"], ub.PLUGIN]}

        activate(ub.DIST, publication, STAGE, expected=load(STAGE / "candidate.json")["index"])
    elif command == "verify":
        audit(ub.TARGET)
        assert load(INDEX) == load(STAGE / "candidate.json")["files"]
        print("Verified installed campaign, unit overlay and all skirmish archives")
    else:
        raise ValueError(command)
