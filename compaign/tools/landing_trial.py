"""Three player starts for a fresh UB game. No changes to the gameplay cards."""
import copy
import json

from campaign_editor import SAVE, revision, save
from project import check, require

TRIALS = {
    "trialWZ8": ("148", "无侦8侦察中队", "WZ-8 Recon Sqn.", "air", "z43", 135020,
                 [(135020, 4, 2, None)]),
    "trialHeli": ("178", "直升机试验群", "Helicopter Trial", "helicopter", "z46", 140669,
                  [(140669, 6, 3, None), (139048, 2, 3, None)]),
    "trialSwim": ("145", "两栖突击试验旅", "ZBD-05 Swim Trial", "swim", "z885defc8ac", 138835,
                  [(139566, 2, 1, None), (135268, 16, 2, 138835), (136041, 8, 2, None)]),
}
LEGACY_NOTE = "海面车形走空中线。上岸卸载后走地面线。港口装船再卸载，切换为机场待装。各形态共用库存。"


def prepare(doc, cards):
    links = [r for r in doc["links"] if "z23" in (r["a"], r["b"]) and r["kind"] == "coast"]
    require(len(links) == 2 and {next(i for i in (r["a"], r["b"]) if i != "z23") for r in links}
            == {"za0f4d79618", "z7ebf119feb"}, "请核对澎湖两条通路")
    for link in links:
        link["ground"] = True
    base = next(g for g in doc["groups"] if g["id"] == "g152")
    for key, (slot, name, _, category, zone, model, rows) in TRIALS.items():
        g = copy.deepcopy(base)
        g.update(id=key, name=name, template=slot, category=category, zone=zone, arrival="start", side="red",
                 ap=20, maxAP=20, morale=7, maxMorale=8, cohesion=0 if category == "air" else 4,
                 maxCohesion=0 if category == "air" else 4, minUnitPoints=1, minUnitPercent=None,
                 canSurviveWithoutUC=True, visionRange=1 if key == "trialSwim" else 2, defaultVisibilityLevel=1,
                 appearance=dict(kind="unit", id=model, name=cards[model]["name"]),
                 units=[], ai=dict(mode=None, targets=[], purchases=[]), notes="战略视野及移动测试")
        if key == "trialSwim":
            g["transport"].update(mode="air", initial="base", loadAP="yes", unloadAP="yes")
            g["notes"] = "车形可沿空中岸线上岸。试验旅单独启用机场空运，只在陆区降落。"
        for uid, count, level, tid in rows:
            label = cards[uid]["name"]
            if tid:
                require(tid in cards[uid]["transports"], label)
                label += " ＋ " + cards[tid]["name"]
            g["units"].append(dict(unitId=uid, transportId=tid, unit=label, count=count, level=level))
        old = next((p for p in doc["groups"] if p["id"] == key), None)
        if old:
            if key == "trialSwim" and old.get("notes") in (LEGACY_NOTE, "车形海上可沿空中岸线上岸。EMBARK 点本区上运输机，点相邻海区上运输船。卸载回到车形。", "独立两栖棋子，陆海双通路试验。构建时可选港口或机场转换，车形出场。"):
                old["notes"] = g["notes"]
                old["category"] = "swim"
                old["transport"].update(initial="base", mode="air")
            require(old == g, "已有试验编制被编辑，保留本地数据")
        else:
            doc["groups"].append(g)
    # Library copies must not inherit the test slot, its AP or its airport permission.
    if not any(p["id"] == "swimAssault" for p in doc.setdefault("formationTemplates", [])):
        preset = copy.deepcopy(next(p for p in doc["groups"] if p["id"] == "trialSwim"))
        for field in ("arrival", "zone", "ai"):
            del preset[field]
        preset.update(id="swimAssault", name="两栖突击师（车形登陆）", template="", ap=3, maxAP=3,
                      notes="海面保持车形，可沿空中岸线上岸。默认不换乘，载荷可编辑。")
        preset["transport"].update(mode="none", loadAP="default", unloadAP="default")
        doc["formationTemplates"].append(preset)
    return check(doc)


if __name__ == "__main__":
    from campaign_catalog import read_catalog

    rev = revision(SAVE)
    plan = prepare(json.loads(SAVE.read_bytes()), {u["id"]: u for u in read_catalog()["units"]})
    if json.loads(SAVE.read_bytes()) != plan:
        save(SAVE, plan, rev)
    print(len(plan["groups"]), "个开局编制，澎湖两条通路已开启地面移动")
