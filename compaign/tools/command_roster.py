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
            visionRange=int(r["视野"]), defaultVisibilityLevel=1, moveCost=2, restCost=2,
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
    for p in designs.values():
        if p["category"] == "swim":
            model = next(u["transportId"] for u in p["units"] if u["transportId"] in (138835, 139246))
            p["appearance"] = dict(kind="unit", id=model, name={138835:"ZBD-05",139246:"ZBD-05A"}[model])
    result = list(designs.values())
    check_hierarchy(result)
    return result


def audit(designs):
    from campaign_catalog import active_files, cards, editor, Edat, GFX, symbols

    ndf, loc = active_files()
    raw = Edat(ndf).get(GFX)
    graph = editor(raw).template
    available = cards(graph, Edat(loc))
    exports = set(symbols(raw, "EXPR").values())
    checked = set()
    for p in designs:
        for u in p["units"]:
            uid, tid, level = u["unitId"], u["transportId"], u["level"]
            where = f'{p["id"]} {u["unit"]}'
            for i in (uid, tid):
                if i is None:
                    continue
                c = available[i]
                require(c["country"] == p["nation"] and c["playable"] and c["price"]
                        and i in exports, f"无可用兵牌 {where} #{i}")
                obj = graph.read(i)[0]
                require(any(obj["ShowInMenu"]) and obj["MaxDeployableAmount"][level] > 0,
                        f"兵牌或经验档无效 {where} #{i}")
                checked.add(i)
            name = available[uid]["name"]
            if tid:
                require(tid in available[uid]["transports"], "不支持搭乘 " + where)
                name += " ＋ " + available[tid]["name"]
            require(name == u["unit"], "兵牌名称已变更 " + where)
    print(ndf, len(checked), "种主单位及载具核对通过")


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
