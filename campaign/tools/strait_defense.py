"""Migrate the existing fixed-node UB project and audit compiled Chinese pawn labels."""

import argparse
from copy import deepcopy
import csv
import json

import business as ub
from campaign_editor import SAVE, atomic, revision, save
from formation_build import red_swim_cover
from project import check


NAMES = ub.ROOT / "campaign/story/pawn_names.csv"
ASSAULT = "两栖突击"


def names():
    with NAMES.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows) or any(not r["display"].strip() for r in rows):
        raise ValueError("棋子名称表有重复编号或空名")
    return result


def rename(plan):
    """Apply names to instances, keeping template, deck, producer and event identities."""
    rows = names()
    groups = {g["id"]: g for g in plan["groups"]}
    if groups.keys() != rows.keys() or len(plan["groups"]) != len(rows):
        raise ValueError(f"棋子与名称表编号不符 {groups.keys() ^ rows.keys()}")
    for gid, g in groups.items():
        row = rows[gid]
        if row["carrier"] != g.get("carrier", ""):
            raise ValueError(f"{gid} 的配属已变化")
        if (ASSAULT in row["display"]) != red_swim_cover(g):
            raise ValueError(f"{gid} 的两栖突击标记与底座不符")
    edits = []
    for item in plan["groups"] + plan["shop"]:
        row = rows[item.get("group") or item["id"]]
        if item["name"] not in (row["previous"], row["display"]):
            raise ValueError(f'保留手动改名，请核对 {item["id"]} {item["name"]}')
        edits.append((item, row["display"]))
    for item, label in edits:
        item["name"] = label


def migrate(plan):
    import fleet_supply
    import island_defense
    import taipei
    import us_escorts
    from strait_timeline import timeline

    if plan.get("fixedNodes") != 2:
        raise ValueError("需要海峡战役固定节点项目")
    island_defense.apply(plan)
    us_escorts.apply(plan)
    rename(plan)
    gfx = ub.Edat(next(iter(ub.SOURCES))).get(taipei.GFX)
    changed = fleet_supply.equip_land(plan, ub.editor(gfx).template)
    if changed["groups"]:
        print("Supply boats", {k: len(v) for k, v in changed.items()})
    return check(timeline(plan))


def audit(folder, plan):
    """Follow native module, mesh and dictionary references, including transported forms."""
    import day0_build
    import fleet_supply
    import sea_escorts
    import swim_trial
    import taipei

    ndf = ub.Edat(folder / ub.TIER / "NDF_Win.dat")
    script, = [k for k in ndf.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin")]
    raw = ndf.get(script)
    gfx = ndf.get(taipei.GFX)
    assert not any(fleet_supply.equip_land(deepcopy(plan), ub.editor(gfx).template).values())
    print(sea_escorts.verify_decks(plan, gfx, raw))
    graph = ub.editor(raw).template
    exports = taipei.symbols(raw, "EXPR")
    hex_mesh = taipei.symbols(raw, "IMPR")[taipei.mesh_alias(swim_trial.HEX)]
    labels = ub.Edat(folder / ub.TIER / "ZZ_Win.dat")
    words = [ub.dictionary(labels.get(rf"pc\localisation\{lang}\localisation\battlegroup.dic"))
             for lang in ("sc", "tc")]
    table = names()
    assert {g["id"] for g in plan["groups"]} == table.keys()
    for offer in plan["shop"]:
        assert offer["name"] == table[offer["group"]]["display"]

    def read(obj):
        return graph.read(obj["ref"])[0]

    def has_cover(model):
        template = read(read(model["Depiction"])["DepictionTemplate"])
        for child in template.get("SubDepictions", []):
            choices = read(read(child)["Depiction"]).get("DepictionAlternatives", [])
            matches = [read(v).get("MeshDescriptor") == {"import": hex_mesh} for v in choices]
            if any(matches):
                assert all(matches), "Inconsistent hex pedestal variants"
                return True
        return False

    covered = forms = 0
    for g in plan["groups"]:
        token = taipei.token("group/" + g["id"])
        assert g["name"] == table[g["id"]]["display"]
        for lang in words:
            assert lang[token].decode("utf-16le") == g["name"], g["id"]
        key = day0_build.symbol(g)
        for suffix in ("", "_Air", "_Ship", "_Rapid"):
            if suffix and key + suffix not in exports:
                continue
            modules = dict(graph.read(exports[key + suffix])[0]["Modules"])
            desc = read(modules["BattleGroup"])
            assert all(desc[k] == token.hex() for k in
                       ("BattleGroupName", "BattleGroupShortName", "TitleHint", "TexteHint")), key
            if not suffix:
                cover = has_cover(read(modules["ApparenceModel"]))
                assert cover == red_swim_cover(g) == (ASSAULT in g["name"]), key
                covered += cover
            forms += 1
    print(f"Verified {len(table)} labels in SC and TC, {forms} forms, {covered} hex bases")


def main():
    import day0
    import event_index

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "save", "candidate", "verify"))
    action = parser.parse_args().action
    if not __debug__:
        raise RuntimeError("Requires assertions")
    rev = revision(SAVE)
    raw = SAVE.read_bytes()
    plan = json.loads(raw)
    if action in ("candidate", "verify"):
        audit(ub.DIST if action == "candidate" else ub.TARGET, plan)
        return
    updated = migrate(plan)
    assert migrate(deepcopy(updated)) == updated, "Migration did not converge"
    event_index.render(updated)
    print(len(updated["groups"]), "groups,", len(updated["shop"]), "offers,",
          len(updated["events"]), "events")
    if action == "save":
        if updated != json.loads(raw):
            atomic(ub.WORK / ("before-strait-defense-" + rev + ".json"), raw)
            print(save(SAVE, updated, rev))
        day0.report(updated)
        event_index.generate(updated)


if __name__ == "__main__":
    main()
