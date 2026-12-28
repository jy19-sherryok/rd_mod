"""Index player-facing briefings, with one art directory per story beat."""

import json
from pathlib import Path

from campaign_editor import SAVE, atomic
from strait_timeline import NOTICE, RULES

ROOT = Path(__file__).resolve().parents[1] / "events"

# Keep existing art codes even when the editor renumbers its actions. Alternative
# dialogue lines at one decision share a folder. A later report is a new beat.
BRIEFINGS = {
    "开局与定日通报": (
        ("E001_开局警报", ("open",), "控制金门、澎湖，第14日结束时须控制台北。大陆失地即全败。"),
        ("E034_第2日增援", ("day2",), "空降兵军后续部队抵达江西，中部战区空军开放增援。"),
        ("E036_第5日海航二师增援", ("day5",), "浙江开放巡逻机和反潜直升机。"),
        ("E038_第6日海航第12旅增援", ("day6",), "海航第12旅在浙江开放购买。"),
        ("E053_第10日美军第一装甲师增援", ("armor",), "发现美军第一装甲师后续部队，第3旅装备 AbramsX。"),
    ),
    "首次参战与战损": (
        ("E059_轰-6首次参战", ("bomber",), "美军 F-15EX 多用途中队和第67战斗机中队获准在冲绳部署。"),
        ("E063_歼-20首次参战", ("stealth",), "美军向夏威夷和冲绳方向增派 F-22、F-35。"),
        ("E065_美军首次损失大型舰队", ("loss",), "美军战机增援，厦门开放远程试训分队。"),
    ),
    "本岛战事": (
        ("E068_金门澎湖与台岛动员", ("phase",), "任一开局蓝方陆区首次转红后，最早第2日动员预备役并开启阶段二。海区和开局中立陆区不计。"),
        ("E015_首次登岛", ("landing",), "通报美军介入和日军可能参战。"),
        ("E012_发现驻岛美军", ("south",), "新发现驻岛美军后，最早第1日开放第74集团军、南部战区海空军及076编队，独立于阶段二。"),
        ("E020_台北高层撤离决策", ("flight", "detour", "stay"), "台北四邻任一转红时决定直飞、绕行或留守。台北先转红或同时转红则撤离失败，永久跳过本事件。"),
        ("E023_台北高层撤离成功", ("escaped",), "救援直升机抵达最终目的地，确认撤离成功。"),
        ("E026_控制台北", ("peace", "armed"), "和平移交与武力攻占共用本目录。"),
        ("E069_追加第21日目标", ("expand",), "首次控制台北后，追加冲绳、花莲、高雄、西表·石垣和宫古岛。"),
        ("E029_发现美军陆战一师", ("md1",), "太平洋方向发现陆战一师，第71集团军后续空运增援以满行动力到场。"),
        ("E028_解放军动员", ("mobilize",), "控制台北次日，第82集团军和东海舰队增援，北海舰队开放购买。"),
        ("E024_兄弟阋墙外御其侮", ("unity",), "和平接管台北后触发隐藏支线，台军整建制移交。"),
    ),
    "决战与终报": (
        ("E031_总体决战", ("final",), "本岛全境转红，福特号从太平洋方向出场，004航母部署至东沙。"),
        ("E073_战役终报", ("evacEnd",), "若台北高层成功撤离，结算时补充通报。"),
    ),
}


def render(p):
    by_flag = {flag: key for key, flag in dict(NOTICE, open=RULES["open"]).items()}
    active = set()
    for event in p["events"]:
        if event["action"] == "message":
            active.add(by_flag[event["flag"]])

    folders, lines = [], []
    seen = set()
    for heading, entries in BRIEFINGS.items():
        section = []
        for folder, keys, summary in entries:
            if seen.intersection(keys):
                raise ValueError(f"通报重复归档 {folder}")
            seen.update(keys)
            if active.intersection(keys):
                folders.append(folder)
                section.append(f"{folder}　{summary}")
        if section:
            lines.extend(["", f"【{heading}】", *section])
    if active - seen:
        raise ValueError(f"通报缺少素材目录 {sorted(active - seen)}")
    if len({name.split('_')[0] for name in folders}) != len(folders):
        raise ValueError("通报编号重复")
    title = f"海峡战役通报　共 {len(folders)} 项"
    return folders, "\n".join([title, *lines, ""])


def generate(p, root=ROOT):
    folders, body = render(p)
    root.mkdir(parents=True, exist_ok=True)
    for name in folders:
        (root / name).mkdir(exist_ok=True)
    atomic(root / "触发器.txt", body.encode("utf-8-sig"))
    return len(folders)


if __name__ == "__main__":
    print(generate(json.loads(SAVE.read_bytes())))
