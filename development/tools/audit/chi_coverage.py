"""Cross-check active Chinese production cards and the last archived batch by platform ID."""

import json
import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "development/build"
STAGE = BUILD / "weapon-targets"
LEGACY = BUILD / "chi-preview-backup-0297/report.json"
OUTPUT = BUILD / "chi-coverage"


def read(path):
    return json.loads(path.read_bytes())


def keys(card):
    return [card[k] for k in ("mesh", "vehicle", "rotary", "truck", "hull") if card.get(k)]


def write(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    units = [
        u
        for u in read(ROOT / "modern data/data/brainstorm.json")["units"]
        if u["country"] == "CHI"
    ]
    report = read(STAGE / "report.json")
    plan = read(STAGE / "chi-plan.json")
    legacy = {c["id"]: c for c in read(LEGACY)["china"]["cards"]}
    active = defaultdict(list)
    for card in report["china"]["cards"]:
        active[plan[card["id"]]["platform"]].append(card)
    assert len(units) == len({u["id"] for u in units})
    folder = BUILD / "modeling/toolkit-workspace/mods/ztz99a_chi/assets/meshes"
    rows = []
    for u in units:
        uid = u["id"]
        cards = active.get(uid, [])
        loadouts = {a["id"]: a["name"] for a in u["loadouts"]}
        meshes = {k for c in cards for k in keys(c) + plan[c["id"]].get("soldiers", [])}
        # CH-901 has a projectile asset in the plan and no chassis on the card.
        meshes.update(plan[c["id"]]["asset46"] for c in cards if plan[c["id"]].get("asset46"))
        prior = {k for a in loadouts if a in legacy for k in keys(legacy[a])}
        previous = [folder / f"xju9_{k.lower()}_chi.fbx" for k in sorted(prior)]
        assert not cards or meshes, uid
        note = ""
        if cards:
            state = "正式版已有"
            if "CH901" in meshes and report["version"] == "0.46.0-chi":
                note = "已有正式兵牌，四旋翼为临时弹体，仍缺折叠翼外观。"
        elif uid == "CHI_533584e55c" and report.get("c625", {}).get("unit"):
            state = "仅测试版"
            note = "625E TEST 有实体模型，未计作正式版。"
        elif prior:
            state = "旧版有模型记录"
            note = "旧版含同族改型、近似自建或共享材质，需要复检。"
        else:
            state = "仅查到旧版供体或展示卡"
            if u["branch"] == "NAV":
                note = "旧版使用舰艇供体，未查到独立舰体注入记录。"
            elif "FPV" in u["base_name"]:
                note = "旧版为展示卡，班组放飞用 FPV 实体不等于该独立平台。"
            elif "FOB" in u["base_name"]:
                note = "旧版沿用补给站供体。"
        if u["base_name"] == "Z-20":
            note = "另有防空、对地两种武装版，未重复计数。"
        if u["base_name"] == "PCL-161":
            note = "实装普通与 LINK 两版，未另设草案的烟幕套装。"
        if u["base_name"] == "GJ-11":
            note = "已实装两种 LINK 方案，未另设无数据链版。"
        if u["base_name"] in ("WZ-7", "GJ-2") and not cards:
            note += "本轮翼龙 I 是独立新增平台，不抵扣本项。"
        missing = [
            name
            for key, name in loadouts.items()
            if not any(c["id"] == key for c in cards)
        ]
        rows.append(
            {
                "状态": state,
                "栏位": u["branch"],
                "单位": u["base_name"],
                "范围": "主表" if u["planning_roster"] else "候选",
                "正式兵牌数": len(cards),
                "正式兵牌": " / ".join(c["name"] for c in cards),
                "正式模型": " / ".join(sorted(meshes)),
                "旧版FBX文件": " / ".join(p.name for p in previous if p.is_file()),
                "旧版模型字段": " / ".join(sorted(prior)),
                "未匹配的草案挂载ID对应名称": " / ".join(missing),
                "说明": note,
                "平台ID": uid,
            }
        )
    rows.sort(key=lambda r: (r["栏位"], r["状态"], r["单位"]))
    pending = [r for r in rows if not r["正式兵牌数"]]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write(OUTPUT / "CHI-all.csv", rows)
    if pending:
        write(OUTPUT / "CHI-pending.csv", pending)
    print(len(rows), len(pending), Counter(r["状态"] for r in rows))
    print(Counter(r["栏位"] for r in pending))
    print("Outside draft", sorted(set(active) - {u["id"] for u in units}))


if __name__ == "__main__":
    main()
