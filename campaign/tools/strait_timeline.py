"""Project the campaign script into the editor's event and AI timelines."""
from day0_build import airlift, entry, symbol
from strait_stage import TEXT, ALERT
from strait_endings import EPILOGUE, EXPAND, CLOCK, FAIL14, LOSS, RESULTS, objectives

RULES = {
    "northernAir":"红方控制日本方向并关闭日军出生点，浙江开放北部战区空军",
    "airborneCab":"第82师运输机群出场后开放，关岛或冲绳购买，跟随伞兵旅，后备目标西表机场",
    "assaultConvoy":"首次控制本岛地块后2日，随101师出场，初始行动力为0，船团跟随空突旅",
    "mechanized7":"第7日 · 太平洋方向或关岛方向开放第4机步师",
    "taipeiSupport":"台北四邻任一转红，冲绳增援",
    "recover":"原出生点恢复可用且尚未出场", "fallback":"原出生点全部失守且尚未出场，启用应急出生点",
    "open":"开局", "ab2":"第2日 · 空降兵军后续", "central":"第2日 · 中部战区",
    "naval5":"第5日 · 海航二师", "naval6":"第6日 · 海航12旅",
    "bomber":"轰-6首次与蓝方作战棋子同区或被摧毁（近似）",
    "stealth":"歼-20首次与蓝方作战棋子同区或被摧毁（近似）",
    "trials":"美军首次损失带战略舰体的舰队",
    "mobilizeTW":"记录任一开局蓝方陆区首次转红，最早第2日动员并开启阶段二",
    "japan":"首次登岛后1日，日本方向未曾被红方控制",
    "stryker":"首次控制本岛地块，花莲未被红方控制",
    "strykerAlt":"首次控制本岛地块，花莲已被红方控制",
    "assault":"首次控制本岛地块后2日，初始行动力为0，次日指向台北",
    "mountain":"首次控制本岛地块后2日，立即指向台东",
    "airborne":"首次摧毁台军舰队，满行动力空运抵达冲绳，目标花莲",
    "south":"新发现本岛开局美军，排除两支始终暴露的编制，最早第1日开放，独立于阶段二",
    "america":"台北四邻任一转红，美利坚号编队",
    "escape":"台北从未转红且四邻任一转红，东线未封且北侧未双向受阻",
    "detour":"台北从未转红且四邻任一转红，东线未封且北侧两区均有红军",
    "marines":"台北转红，陆战一师增援",
    "rapid":"台北转红，71集团军未购空运增援切换批次，行动力仍为7",
    "mass":"台北转红后1日，间隔0.5秒，东海舰队已购或阵亡不重刷",
    "north":"台北转红后1日，北海舰队",
    "wasp":"台北转红后1日，黄蜂号编队",
    "final":"本岛19区全红，若触发换边则等移交结束",
    "fleet":"本岛全红且福特号到场",
    "armorK":"第10日，基隆未转红",
    "armorH":"第10日，基隆已红且花莲未转红",
    "armorO":"第10日，基隆与花莲均已转红",
}
NOTICE = dict(expand=EXPAND, evacEnd=EPILOGUE,
    phase=RULES["mobilizeTW"],landing="首次登岛或控制本岛地块",south=RULES["south"],
    flight=RULES["escape"],detour=RULES["detour"],stay="台北从未转红且四邻任一转红，东线已封",
    escaped="撤离直升机抵达冲绳或经兰屿抵达关岛，记录成功",
    peace="台北四邻全红、城内无美军陆战队，撤销城内台军后移交台北",
    armed="武力攻占台北（仅通报，保留战损）",
    unity="和平移交时岛内无美军地面或直升机，之后美军先于本岛全红登岛，撤销27支动员旅并原地移交台军",
    md1=RULES["marines"],mobilize=RULES["mass"],final=RULES["final"],
    day2="第2日增援",day5="第5日增援",day6="第6日增援",armor="第10日第一装甲师后续增援",
    bomber=RULES["bomber"],stealth=RULES["stealth"],loss=RULES["trials"])
PHASE={"airborneCab","assaultConvoy","taipeiSupport","japan","stryker","strykerAlt","assault","mountain","airborne","america","escape",
       "detour","marines","rapid","mass","north","wasp","final","fleet"}


def timeline(p):
    import stage_events
    objectives(p)
    from strait_revision import DAYS, GUAM
    gs={g["id"]:g for g in p["groups"]}
    names={entry(g):g for g in gs.values()}
    rapid={symbol(g)+"_Rapid":g for g in gs.values() if g.get("rapidAir")}
    offers={o["group"]:o for o in p["shop"]}
    zones={z["name"]:z["id"] for z in p["zones"]}
    graph=stage_events.compose(p,{z:(i,0,0,0) for i,z in enumerate(zones)})
    areas={v:k for k,v in graph.tags.items()}
    rows=[e for e in p["events"] if not e.get("scriptRule") and e["id"]!="d0Alert"
          and not e["id"].startswith("unlock-buy-CN-CVA1-")]
    def add(rule,action,*,g=None,zone=None,turn=0,offer=None,watch=None,msg="",phase=False):
        loc=zones[zone] if zone else g["zone"] if g else zones["台北"]
        title={"spawn":"出场","unlock":"开放","lock":"关闭","message":"通报","settle":"结算","check":"判定"}[action]
        notes=rule
        if phase:notes="任一开局蓝方陆区曾转红，最早第2日开启阶段二后生效。"+rule
        if g and action=="spawn":
            notes+="。出场于"+zone
            if g["ai"]["targets"]:
                reverse={v:k for k,v in zones.items()}
                notes+="。目标为"+" → ".join(reverse[t["ref"]] if t["kind"]=="zone" else
                    "跟随"+gs[t["ref"]]["name"] for t in g["ai"]["targets"])
        row=dict(id="script-"+str(len(rows)),name=title+" · "+(g["name"] if g else rule),
            when="onMap" if watch else "turn" if not phase and (rule=="开局" or rule.startswith("第") and "日，" not in rule) else "flag",
            side=g["side"] if g else "red",zone=loc,target=loc,action=action,turn=turn,
            order=len(rows),group=g["id"] if action=="spawn" else "",requires="",threshold=0,points=0,
            scriptRule=notes,notes=msg or notes,flag=rule)
        if offer:row["offer"]=offer["id"]
        if msg:row["message"]=msg
        if watch:row["watch"]=watch
        rows.append(row)
    add("开局","message",msg=ALERT[1])
    rows[-1].update(id="d0Alert",name="开局警报")
    messages={stage_events.text_id(k):k for k in TEXT}
    for node,(cls,data) in graph.rows.items():
        if cls.endswith(".DynamicCampaignDialogLine") and data["Line"] in messages:
            k=messages[data["Line"]]
            add(NOTICE[k],"message",turn=dict(south=1,phase=2,day2=2,day5=5,day6=6,armor=10).get(k,0),
                msg=TEXT[k][1],phase=k in "landing flight detour stay escaped peace armed unity md1 mobilize final".split())
        if cls==stage_events.SPAWN:
            g=names[data["PawnName"]]
            w=g["wave"]
            z=areas[data["SectorName"]]
            rule=RULES.get(w)
            turn=10 if w.startswith("armor") else 2 if w=="mobilizeTW" else 0
            if w in ("america","wasp") or w.startswith("armor"):
                rule+="，原出场区"+("已转红，改由关岛方向增援" if z==GUAM else "未转红")
            if w=="intercept":
                rule=RULES["trials"]+("，冲绳已红" if z=="夏威夷" else "，冲绳未红")
                if g["origin"]!="US-FW3":
                    rule+="，须先于歼-20事件或同时发生"
                    if z=="夏威夷":
                        # Two distinct paths end at this airfield.
                        if any(r["group"]==g["id"] and r["target"]==zones[z] for r in rows):
                            rule=RULES["stealth"]+"，早于美舰损失"
            if w=="open":rule=RULES["stealth"]+"，第4远征中队未购且未损失"
            add(rule,"spawn",g=g,zone=z,turn=turn,phase=w in PHASE)
        if "BattleGroupName" in data:
            key=data["BattleGroupName"]
            g=rapid.get(key) or names[key]
            o=offers[g["id"]]
            action="unlock" if cls.endswith("UnlockPurchasableBattleGroup") else "lock"
            w="open" if o["state"]=="open" else g.get("wave")
            watch=None
            if key in rapid or (action=="lock" and g.get("rapidAir")):w="rapid"
            elif action=="lock":w="stealth" if g["origin"]=="US-EFS4" else "mass"
            elif g.get("carrier") and w!="open":watch=g["carrier"]
            w=graph.rules.get(node,w)
            rule=gs[watch]["name"]+"到场" if watch else RULES[w]
            if w in ("fallback","recover") and g["origin"]=="CN-AF-X":rule="美舰损失解锁后，"+rule
            add(rule,action,g=g,turn=1 if w=='south' else DAYS.get(w,0),offer=o,watch=watch,phase=w in PHASE)
    for rule,turn in [(LOSS,0),(FAIL14,14),(CLOCK,21)]:
        add(rule,"check",turn=turn)
    for cls,data in graph.rows.values():
        if "VictoryType" not in data:continue
        rating=data["VictoryType"].split(".")[-1]
        title,note=RESULTS[rating]
        add(title+" "+rating,"settle",turn=0 if rating.startswith("Total") else 21)
        rows[-1].update(scriptRule=note,notes=note,rating=rating)
    p["events"]=rows
    for g in gs.values():
        if g.get("day0Airlift"):
            g["airliftStats"]=airlift(g)
        w=g.get("wave")
        if g.get("waitLanding"):g["scriptOrder"]="首次登岛后解除待命，按目标序列行动。"
        elif g.get("regroup"):g["scriptOrder"]="本岛集结。按开局位置选择最近据点，被迫进入南投后停止。"
        elif w in RULES:g["scriptOrder"]=RULES[w]
    from fleet_policy import describe
    describe(p)
    return p
