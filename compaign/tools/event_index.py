"""Rebuild the event art/text index. Existing resource directories are never renamed or emptied."""
from collections import defaultdict
from pathlib import Path
import json
import re

from fleet_policy import ORDERS, FREE, RANK
from strait_endings import RESULTS, EPILOGUE, EXPAND, CLOCK, FAIL14, LOSS
from campaign_editor import SAVE, atomic

ROOT = Path(__file__).resolve().parents[1] / "events"
EXTRA = {
    "首次控制本岛任一区": "记录首次夺地，启动斯崔克分支和两日增援计时。乔治·华盛顿号前往东海。",
    "本岛部队解除待命": "红方登岛且台军已动员时，开放开局待命美军的行动。",
    "本岛守军重新集结": "动员后红方在本岛建立立足点，台军向集结点移动，进入南投后停止。",
    "撤离机抵达兰屿": "绕行分支抵达当日休整，次日前往关岛。",
    "陆战一师登陆西表": "陆战一师各部首次进入西表·石垣陆区的当日休整，次日继续向宜兰。",
    "第71集团军已出场记录": "逐支记忆地面、海运、已损失状态，防止台北转红后重复发放。",
    "台北和平移交后支线关闭": "移交时已有美军在岛内，或岛内全红先于或同时发生，关闭整建制移交支线。",
    "福特号选择目标": ORDERS["US-CVN79"][1],
    "美利坚号选择目标": ORDERS["US-LHA6"][1],
    "黄蜂号选择目标": ORDERS["US-LHD1"][1],
    "舰载航空兵出动": "直升机随舰。固定翼优先母舰争夺区，其次冲绳争夺区，之后按距红军远近选择护航对象。",
    "非舰载固定翼出动": "先防守本场。" + FREE + RANK + "重轰炸机不得转场，非舰载 F-22 或 F-35 可增选本岛机场。",
}


def render(p):
    grouped = defaultdict(list)
    for e in p["events"]:
        grouped[e["flag"]].append(e)
    zones = {v["id"]:v["name"] for v in p["zones"]}
    offers = {o["id"]:o for o in p["shop"]}
    folders = []
    lines = ["海峡战役　事件与素材目录", "",
             "同一条件的消息、购买开关和增援共用一个目录，互斥分支分别列出。目录为空时表示尚未配置素材。",
             "编号对应素材文件夹。方括号内是编辑器动作编号。末尾另列观察条件和回合行动规则。",
             "开局控制金门、澎湖，台北限第14日结束。台北首次转红后追加冲绳、花莲、高雄、西表、宫古，期限第21日结束。",
             "结算独立于阶段二。大陆任一陆区转蓝立即全败。第14日结束未控制台北也全败。仅检查在场美军航母，不含两栖攻击舰。",
             "开局即记录侦获、台舰损失、登岛和首次夺地。阶段二剧情在同时控制金门、澎湖后放行。",
             "台北四邻为淡水河口、基隆、新北东和新北西。东线为 TAIWAN EAST，北侧为 TAIWAN NORTH 和 TAIWAN NORTH 2。",
             f"剧情条件 {len(grouped)} 组，编辑器动作 {len(p['events'])} 项，补充条件与行动 {len(EXTRA)} 组。", ""]
    for rule, events in grouped.items():
        prefix = IDS[rule]
        label = prefix+"_"+re.sub(r'[\\/:*?"<>|，、。·\s]+', '_', rule).strip('_')[:38]
        folders.append(label)
        lines.extend([label,"触发条件　"+rule])
        if rule.startswith("和平移交时岛内无美军"):
            lines.append("  先逐支移除仍在场的27支动员守备旅，确认全部离场，再移交幸存台军和地块。动员旅不留残骸。")
        if rule.startswith("同时控制金门与澎湖"):
            lines.append("  动员旅按凝聚力1／1出场，未配置战略残骸。")
        for e in events:
            detail = e["name"]
            if e["action"]=="settle":
                detail+="　"+e["scriptRule"]
            if "offer" in e:
                detail += "　" + "、".join(zones[z] for z in offers[e["offer"]]["zones"])
            elif e["action"]=="spawn":
                detail += "　" + zones[e["target"]]
            if e.get("message"):
                detail += "　" + e["message"].replace("\n"," ")
            lines.append(f"  [{e['id']}] {detail}")
        lines.append("")
    for i,(key,rule) in enumerate(EXTRA.items(),1):
        label = f"A{i:02d}_{key}"
        folders.append(label)
        lines.extend([label,rule,""])
    assert len(folders)==len(set(folders))
    return folders, "\n".join(lines)


def generate(p, root=ROOT):
    folders, body = render(p)
    root.mkdir(parents=True, exist_ok=True)
    for name in folders:
        (root/name).mkdir(exist_ok=True)
    atomic(root/"触发器.txt", body.encode("utf-8-sig"))
    return len(folders)


# Persistent codes. Append new rules without reassigning artists' directories.
IDS = {
    "开局": "E001",
    EXPAND: "E069",
    LOSS: "E070",
    FAIL14: "E071",
    CLOCK: "E072",
    EPILOGUE: "E073",
    **{title+" "+key:"V%02d"%i for i,(key,(title,_)) in enumerate(RESULTS.items(),1)},
    "山东舰编队到场": "E004",
    "076型两栖攻击舰编队到场": "E005",
    "004型航空母舰编队到场": "E006",
    "第1航母打击群到场": "E007",
    "第3航母打击群到场": "E008",
    "第9航母打击群到场": "E009",
    "第11航母打击群到场": "E010",
    "红方控制日本方向并关闭日军出生点，浙江开放北部战区空军": "E011",
    "新发现本岛开局美军，排除两支始终暴露的编制": "E012",
    "首次摧毁台军舰队，空运到场，初始行动力为0，次日指向花莲": "E013",
    "第82师运输机群出场后开放，关岛或冲绳购买，跟随伞兵旅，后备目标西表机场": "E014",
    "首次登岛或控制本岛地块": "E015",
    "首次登岛后1日，日本方向未曾被红方控制": "E016",
    "首次控制本岛地块后2日，初始行动力为0，次日指向台北": "E017",
    "首次控制本岛地块后2日，立即指向台东": "E018",
    "首次控制本岛地块后2日，随101师出场，初始行动力为0，船团跟随空突旅": "E019",
    "台北四邻任一转红且东线已封": "E020",
    "台北四邻任一转红，东线未封且北侧两区均有红军": "E021",
    "台北四邻任一转红，东线未封且北侧未双向受阻": "E022",
    "撤离直升机抵达冲绳或经兰屿抵达关岛，记录成功": "E023",
    "和平移交时岛内无美军地面或直升机，之后美军先于本岛全红登岛，撤销27支动员旅并原地移交台军": "E024",
    "台北四邻全红、城内无美军陆战队，撤销城内台军后移交台北": "E025",
    "武力攻占台北（仅通报，保留战损）": "E026",
    "台北转红，71集团军未购地面增援切换为满行动力空运": "E027",
    "台北转红后1日，间隔0.5秒，东海舰队已购或阵亡不重刷": "E028",
    "台北转红，陆战一师增援": "E029",
    "台北转红后1日，北海舰队": "E030",
    "本岛19区全红，若触发换边则等移交结束": "E031",
    "第2日 · 空降兵军后续": "E032",
    "第2日 · 中部战区": "E033",
    "第2日增援": "E034",
    "第5日 · 海航二师": "E035",
    "第5日增援": "E036",
    "第6日 · 海航12旅": "E037",
    "第6日增援": "E038",
    "第7日 · 太平洋方向或关岛方向开放第4机步师": "E039",
    "台北四邻任一转红，冲绳增援": "E040",
    "首次控制本岛地块，花莲已被红方控制": "E041",
    "首次控制本岛地块，花莲未被红方控制": "E042",
    "台北四邻任一转红，美利坚号编队，原出场区已转红，改由关岛方向增援": "E043",
    "台北四邻任一转红，美利坚号编队，原出场区未转红": "E044",
    "台北转红后1日，黄蜂号编队，原出场区已转红，改由关岛方向增援": "E045",
    "台北转红后1日，黄蜂号编队，原出场区未转红": "E046",
    "第10日，基隆未转红，原出场区已转红，改由关岛方向增援": "E047",
    "第10日，基隆已红且花莲未转红，原出场区已转红，改由关岛方向增援": "E048",
    "第10日，基隆与花莲均已转红，原出场区已转红，改由关岛方向增援": "E049",
    "第10日，基隆未转红，原出场区未转红": "E050",
    "第10日，基隆已红且花莲未转红，原出场区未转红": "E051",
    "第10日，基隆与花莲均已转红，原出场区未转红": "E052",
    "第10日第一装甲师后续增援": "E053",
    "本岛全红且福特号到场": "E054",
    "原出生点全部失守且尚未出场，启用应急出生点": "E055",
    "原出生点恢复可用且尚未出场": "E056",
    "美舰损失解锁后，原出生点全部失守且尚未出场，启用应急出生点": "E057",
    "美舰损失解锁后，原出生点恢复可用且尚未出场": "E058",
    "轰-6首次与蓝方作战棋子同区或被摧毁（近似）": "E059",
    "美军首次损失带战略舰体的舰队，冲绳已红，须先于歼-20事件或同时发生": "E060",
    "美军首次损失带战略舰体的舰队，冲绳未红，须先于歼-20事件或同时发生": "E061",
    "歼-20首次与蓝方作战棋子同区或被摧毁（近似），早于美舰损失": "E062",
    "歼-20首次与蓝方作战棋子同区或被摧毁（近似）": "E063",
    "歼-20首次与蓝方作战棋子同区或被摧毁（近似），第4远征中队未购且未损失": "E064",
    "美军首次损失带战略舰体的舰队": "E065",
    "美军首次损失带战略舰体的舰队，冲绳已红": "E066",
    "美军首次损失带战略舰体的舰队，冲绳未红": "E067",
    "同时控制金门与澎湖，触发台岛动员": "E068",
}

if __name__ == "__main__":
    print(generate(json.loads(SAVE.read_bytes())))
