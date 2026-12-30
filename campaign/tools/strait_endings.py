"""Objective and end-of-campaign policy shared by the script, editor and art index."""
COAST = "广东 三明 浙江 江西 福州 厦门 莆田 泉州 漳州 南平 龙岩 宁德".split()
OUTER = ["冲绳", "西表·石垣", "宫古岛"]
TARGETS = ["冲绳", "花莲", "高雄", "西表·石垣", "宫古岛"]
FLEET = {"US-CSG5", "US-CVN79", "US-CSG1", "US-CSG3", "US-CSG9", "US-CSG11", "US-CSG-N"}
RESULTS = {
    "TotalDefeat": ("完全失败", "任一大陆陆区转蓝立即结算，或第14日结束时红方未控制台北。"),
    "MajorDefeat": ("重大失败", "第21日结束，未触发全败且台北未由红方控制。"),
    "Draw": ("平局", "第21日结束，台北为红，本岛、绿岛、兰屿尚未全部转红。"),
    "MinorVictory": ("小胜", "第21日结束，本岛、绿岛、兰屿全红，冲绳、西表、宫古尚未全部转红。"),
    "MajorVictory": ("重大胜利", "第21日结束，本岛、绿岛、兰屿、冲绳、西表、宫古全红，仍有美军航母在场。"),
    "TotalVictory": ("完全胜利", "本岛、绿岛、兰屿、冲绳、西表、宫古全红且无美军航母在场，立即结算。大陆失地优先。"),
}
EPILOGUE = "台北高层成功出逃后的结算对话"
EXPAND = "台北首次转红，追加第21日控制目标"
CLOCK = "第21日蓝方回合结束，强制按当时局势结算"
FAIL14 = "第14日蓝方回合结束时未控制台北，立即完全失败"
LOSS = "任一大陆陆区转蓝，立即完全失败"
MENU = ("Control Kinmen and Penghu. Taipei by Day 14. Final assessment at the end of Day 21.",
        "控制金門、澎湖。第14日結束前控制台北，第21日結束時結算。")


def objectives(p):
    keys = {z["name"]: z["id"] for z in p["zones"]}
    records = [("islands","金门",0), ("penghu","澎湖",0), ("capital","台北",14)]
    records += [("final-"+keys[z], z, 21) for z in TARGETS]
    ids = {k for k,_,_ in records}
    other = [v for v in p["objectives"] if v["id"] not in ids]
    p["objectives"]=[]
    for key, place, day in records:
        name = (f"第{day}日结束前" if day else "")+"控制"+place
        note = "台北首次转红后追加。" if day==21 else "开局显示。"
        if day==14:
            note += "第14日结束时未控制台北，直接完全失败。"
        if day==21:
            note += "第21日结束按当时归属结算。"
        p["objectives"].append(dict(id=key,name=name,kind="main",parent="capital" if day==21 else "",
            requires="",side="red",when="control",zone=keys[place],zones=[keys[place]],deadline=day,
            turn=0,threshold=0,result="none",reward=0,notes=note))
    p["objectives"].extend(other)


if __name__ == "__main__":
    import json
    from copy import deepcopy
    from campaign_editor import SAVE, save, atomic, revision
    from strait_timeline import timeline
    from event_index import generate, render
    import business as ub
    rev=revision(SAVE)
    raw=SAVE.read_bytes()
    p=json.loads(raw)
    assert p["fixedNodes"]==2
    timeline(p)
    assert timeline(deepcopy(p))==p
    render(p)
    atomic(ub.WORK/("before-endings-"+rev+".json"),raw)
    print(save(SAVE,p,rev))
    print(len(p["objectives"]),len(p["events"]),generate(p))
