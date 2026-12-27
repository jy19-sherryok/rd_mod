"""Check the 2030 editor library against local cards. --install only updates the plan."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from campaign_editor import SAVE, revision, save
from project import check, check_hierarchy, require

STORY = Path(__file__).resolve().parents[1] / "story"
NATIONS = {"US": "US", "TW": "TW", "CN": "CHI", "JP": "JAP"}


def rows(name):
    with (STORY / f"command_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def read_designs():
    designs = {}
    for r in rows("roster"):
        key = r["编号"]
        require(key not in designs and r["虚拟"] in ("0", "1"), f"编制编号或虚拟标记错误 {key}")
        nation = NATIONS[key.split("-")[0]]
        mode = {"amphibious": "sea", "airborne": "air"}.get(r["大类"], "none")
        cost = 1 if mode == "sea" else None
        ap = "yes" if mode == "sea" else "default"
        designs[key] = dict(
            id=key, name=r["名称"], parentId=r["上级"], nation=nation, virtual=r["虚拟"] == "1",
            role=r["职能"], category=r["大类"], side="red" if nation == "CHI" else "blue",
            morale=int(r["士气"]), maxMorale=int(r["士气上限"]),
            cohesion=int(r["凝聚"]), maxCohesion=int(r["凝聚上限"]),
            ap=int(r["行动力"]), maxAP=int(r["行动力"]), health=3, maxHealth=3,
            visionRange=int(r["视野"]), defaultVisibilityLevel=int(r["默认可见"]), moveCost=2, restCost=2,
            minUnitPoints=1, minUnitPercent=None, survivalBase="total", canSurviveWithoutUC=True,
            template="", appearance=None, notes=r["说明"], units=[], plannedUnits=[],
            transport=dict(mode=mode, initial="loaded" if mode != "none" else "base",
                           loadCost=cost, unloadCost=cost, loadAP=ap, unloadAP=ap,
                           loadAlamo="default", unloadAlamo="default", deck="shared",
                           transportTemplate="", returnGroup=""),
        )
    for r in rows("units"):
        u = dict(unitId=int(r["主单位编号"]), unit=r["兵牌"], transportId=None,
                 count=int(r["数量"]), level=int(r["经验"]))
        if r["载具编号"]:
            u.update(transportId=int(r["载具编号"]), unit=u["unit"] + " ＋ " + r["搭乘"])
        designs[r["编制"]]["units"].append(u)
    for r in rows("proposals"):
        designs[r["编制"]]["plannedUnits"].append(
            dict(code=r["代号"], name=r["拟增兵牌"], count=int(r["数量"]),
                 price=int(r["暂定单价"]), notes=r["游戏定位"]))
    for r in rows("ships"):
        ship = designs[r["编制"]]
        require("strategicHull" not in ship, "重复战略舰体")
        ship["strategicHull"] = dict(name=r["战略舰体"], count=int(r["艘数"]))
        ship["convoyId"] = r["关联船团"]
        if r["舰载机群"]:
            ship["airWingId"] = r["舰载机群"]
    for p in designs.values():
        if p["category"] == "swim":
            model = next(u["transportId"] for u in p["units"] if u["transportId"] in (138835, 139246, 151963))
            p["appearance"] = dict(kind="unit", id=model, name={138835:"ZBD-05",139246:"ZBD-05A",151963:"ACV-P"}[model])
    result = list(designs.values())
    from fleet_supply import equip
    equip({"formationTemplates": result, "groups": []})
    check_hierarchy(result)
    return result


def check_inventories(archive, exports, designs):
    """Round-trip each leaf and each combined inventory in memory, without changing a start."""
    from business import editor, emit
    from campaign_catalog import deck_rows
    from formation_build import unit_deck
    from korea_guide import imports
    import taipei as tp

    script = next(k for k in archive.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    data = archive.get(script)
    b = editor(data)
    names = tp.symbols(data, "IMPR")
    extra = {}
    first = max(imports(b.template)) + 1
    by_unit = {i: name for name, i in exports.items()}

    def reference(uid):
        name = by_unit[uid]
        if name not in names:
            extra.setdefault(name, first + len(extra))
        return 9, {"import": names.get(name, extra.get(name))}

    def inventory(p):
        if not p["virtual"]:
            return p["units"]
        return [u for child in designs if child["parentId"] == p["id"] for u in inventory(child)]

    expected = {}
    for p in designs:
        units = inventory(p)
        deck = unit_deck(b, units, tp.token("check/" + p["id"]), reference)
        totals = Counter()
        for u in units:
            totals[u["unitId"], u["transportId"], u["level"]] += u["count"]
        expected[deck] = totals
    graph = editor(tp.symbols(emit(b), "IMPR", additions=extra)).template
    external = {i: exports[name] for i, name in imports(graph).items() if name in exports}
    for deck, totals in expected.items():
        actual = {(uid, ride, level): count for uid, ride, levels in deck_rows(graph, deck, external)
                  for level, count in enumerate(levels) if count}
        require(actual == totals, f"编制库存回读不一致 #{deck}")
    print(len(expected), "份独立及合编库存回读通过")


def audit(designs):
    from campaign_catalog import active_files, cards, editor, Edat, GFX, symbols

    ndf, loc = active_files()
    archive = Edat(ndf)
    raw = archive.get(GFX)
    graph = editor(raw).template
    available = cards(graph, Edat(loc))
    names = symbols(raw, "EXPR")
    exports = set(names.values())
    registry, = [graph.read(i)[0] for i in range(len(graph.objects)) if graph.cls(i) == "TShowRoomDeckSerializer"]
    serial = {}
    for side, field in (("red", "PactUnitIds"), ("blue", "OtanUnitIds")):
        pairs = registry[field]
        require(len(dict(pairs)) == len(pairs), "组卡序号重复 " + side)
        serial[side] = {v["ref"] for _, v in pairs}
    def categories(uid, module):
        link = dict(graph.read(uid)[0]["Modules"])[module]
        record = graph.read(link["ref"])[0]
        if "Default" in record:
            record = graph.read(record["Default"]["ref"])[0]
        return set(record["Categories"])

    checked, purchases = set(), set()
    for p in designs:
        for u in p["units"]:
            uid, tid, level = u["unitId"], u["transportId"], u["level"]
            where = f'{p["id"]} {u["unit"]}'
            for i in (uid, tid):
                if i is None:
                    continue
                c = available[i]
                require(c["country"] == p["nation"] and c["playable"] and c["price"]
                        and i in exports and i in serial[p["side"]], f"无可用兵牌 {where} #{i}")
                obj = graph.read(i)[0]
                require(any(obj["ShowInMenu"]) and obj["MaxDeployableAmount"][level] > 0,
                        f"兵牌或经验档无效 {where} #{i}")
                checked.add(i)
            name = available[uid]["name"]
            if tid:
                purchases.add((uid, tid))
                require(tid in available[uid]["transports"], "不支持搭乘 " + where)
                require(categories(uid, "Transportable") & categories(tid, "Transporter"),
                        "无兼容搭乘类别 " + where)
                name += " ＋ " + available[tid]["name"]
            require(name == u["unit"], "兵牌名称已变更 " + where)
    if any(k.endswith(r"\campdyn_ub\ndfscripting.ndfbin") for k in archive.entries):
        check_inventories(archive, names, designs)
    print(ndf, len(checked), "种主单位及载具，", len(purchases), "种搭乘组合核对通过")


def install(path, designs, write=False):
    before = revision(path)
    doc = json.loads(path.read_bytes())
    existing = {p["id"]: p for p in doc.get("formationTemplates", [])}
    for p in designs:
        if p["id"] in existing:
            require(existing[p["id"]] == p, "保留本地修改，未覆盖 " + p["name"])
        else:
            doc.setdefault("formationTemplates", []).append(p)
    check(doc)
    if write and len(existing) != len(doc["formationTemplates"]):
        save(path, doc, before)
        require(json.loads(path.read_bytes()) == doc, "编辑器项目回读失败")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    presets = read_designs()
    print(Counter((p["nation"], p["virtual"]) for p in presets))
    audit(presets)
    result = install(SAVE, presets, args.install)
    print("项目模板总计" if args.install else "仅预检，合并后模板总计", len(result["formationTemplates"]))
