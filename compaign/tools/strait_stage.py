"""Materialize the second phase on top of a saved opening, keeping map edits."""
from copy import deepcopy
from collections import deque

MAINLAND = "淡水河口 新北东 新北西 台北 基隆 桃园 新竹 苗栗 台中 彰化 南投 云林 嘉义 台南 高雄 屏东 宜兰 花莲 台东".split()
HUBS = "台北 新北西 新北东 基隆 桃园 新竹 台中 台南 高雄 花莲".split()
ALERT = ("DAY 0 | Secure Kinmen and Penghu by the end of Day 2. Check available reinforcements.",
         "開局警報　請於第 2 日結束前控制金門與澎湖。請確認增援名單與出場區。")
TEXT = {
    "late2": ("Day 2 has ended. The island objectives remain in effect.", "第 2 日已結束。金門、澎湖任務仍然有效。"),
    "late10": ("Day 10 has ended. The Taipei objective remains in effect.", "第 10 日已結束。台北任務仍然有效。"),
    "phase": ("Kinmen and Penghu secured. Reserves are mobilizing. Take Taipei by the end of Day 10. Encircling the city may secure a peaceful handover.",
              "金門、澎湖已控制。台灣本島動員後備部隊。請於第 10 日結束前控制台北。可考慮包圍台北，爭取和平解放。"),
    "landing": ("Landing confirmed. Japan may intervene tomorrow. US Marines are ordered to Keelung and 1st Armored to Tamsui.",
                "首批部隊已登島。日本可能於明日介入。美軍陸戰三師目標基隆，第一裝甲師目標淡水河口。"),
    "south": ("US presence exceeds estimates. 74th Group Army, southern air and naval forces and Type 076 are available.",
              "島內美軍規模超出預期。開放第 74 集團軍、南部戰區海空軍與 076 編隊增援。"),
    "flight": ("An evacuation flight is leaving Taipei for Okinawa.", "台北高層正乘美軍救援直升機撤往沖繩。"),
    "detour": ("Both northern approaches are contested. Evacuation rerouted via Orchid Island to Guam.",
               "北部兩條航線均有我軍活動。撤離直升機改經蘭嶼轉往關島。"),
    "stay": ("The eastern route is closed. The leadership will remain in Taipei.", "東部通道已封鎖。台北高層放棄撤離，留守台北。"),
    "escaped": ("The evacuation flight reached its destination.", "撤離直升機已抵達目的地，台北高層出逃成功。"),
    "peace": ("Taipei has accepted a peaceful handover.", "台北守軍接受和平解放。"),
    "armed": ("Taipei has fallen in battle.", "我軍已武力攻占台北。"),
    "unity": ("Brothers reunited against an outside threat.", "兄弟鬩牆，外禦其侮。"),
    "md1": ("1st Marine Division sighted in the Pacific. New 71st Group Army airlifts arrive at full initiative.",
            "太平洋方向發現美軍陸戰一師。第 71 集團軍後續空運增援將以滿行動力到場。"),
    "mobilize": ("Mobilization ordered. Reinforcements arriving at Zhejiang and Wenzhou. Northern Fleet available.",
                 "動員令下達。增援將陸續抵達浙江與溫州。北海艦隊開放購買。"),
    "final": ("Final engagement. Ford is approaching. Type 004 has deployed at Pratas.", "總體決戰。福特號自太平洋方向出現。004 航母已部署於東沙。"),
    "day2": ("Day 2. Remaining airborne brigades and Central Theater Air Force available.", "第 2 日　空降兵軍其餘部隊抵達江西，中部戰區空軍增援群開放購買。"),
    "day5": ("Day 5. 2nd Naval Air Division available.", "第 5 日　海軍航空兵第 2 師開放購買。"),
    "day6": ("Day 6. 12th Naval Air Brigade available.", "第 6 日　海軍航空兵第 12 旅開放購買。"),
    "armor": ("1st Armored reinforcements sighted, including the AbramsX brigade.", "發現美軍第一裝甲師後續增援，含配備 AbramsX 的第 3 旅。"),
    "bomber": ("F-15EX and 67th Fighter Squadron reinforcements authorized at Okinawa.", "美軍增援　F-15EX 多用途中隊及第 67 戰鬥機中隊獲准在沖繩部署。"),
    "stealth": ("F-22 and F-35 reinforcements authorized in Hawaii and Okinawa.", "美軍 F-22 和 F-35 增援，夏威夷、沖繩方向兵力增加。"),
    "loss": ("US fleet loss confirmed. Additional US fighters inbound. Trials detachment available at Xiamen.", "確認美軍大型艦隊損失，美軍戰機增援。遠程試訓分隊於廈門開放購買。"),
}
OBJECTIVES = {"UB_KP":("Secure Kinmen and Penghu by Day 2","第 2 日結束前控制金門與澎湖"),
              "UB_TPE":("Secure Taipei by Day 10","第 10 日結束前控制台北")}


def extend(p):
    from day0 import regroup
    from project import check
    if p.get("straitStage"):
        return check(p)
    zones = {z["name"]:z["id"] for z in p["zones"]}
    by_id = {v:k for k,v in zones.items()}
    templates = {t["id"]:t for t in p["formationTemplates"]}
    groups = {g["origin"]:g for g in p["groups"]}
    p["straitStage"] = 2
    for e in p["events"]:
        if e["id"]=="d0Alert":
            e["message"]=ALERT[1]
    for key,name,where,day,req in [
            ("islands","第2日结束前控制金门、澎湖",["金门","澎湖"],2,""),
            ("capital","第10日结束前控制台北",["台北"],10,"islands")]:
        p["objectives"].append(dict(id=key,name=name,kind="main",parent=req,requires="",side="red",
            when="control",zone=zones[where[0]],zones=[zones[z] for z in where],deadline=day,
            turn=0,threshold=0,result="none",reward=0))
    def route(g,*places):
        g["ai"]["targets"]=[dict(kind="zone",ref=zones[n]) for n in places]
    def add(key,zone,wave,*,code=None,buy=False,carrier=None,name=None,places=()):
        t=templates[key]
        assert not t["virtual"] and t["units"]
        g=deepcopy(t)
        for attr in ("parentId","virtual","airWingId","convoyId"):
            g.pop(attr,None)
        code=code or key
        assert code not in groups,code
        g.update(id="d0-"+code,origin=key,name=name or t["name"],zone=zones[zone],wave=wave,
                 arrival="start" if wave=="start" else "reserve",ai=dict(mode=None,targets=[],purchases=[]))
        if g["category"]=="ground" and g["nation"] in ("US","CHI","JAP"):
            g["transport"].update(mode="sea",initial="base",loadAP="yes",unloadAP="yes")
        if g["category"]=="amphibious" and g["nation"]=="CHI":
            g["category"]="swim"
            g["transport"].update(mode="none",initial="base",loadCost=None,unloadCost=None)
        if carrier:
            g["carrier"]=groups[carrier]["id"]
        p["groups"].append(g)
        groups[code]=g
        if buy:
            price=30 if g.get("strategicHull") else 20 if g["category"] in ("swim","fleet") or g["role"] in ("装甲","机步") else 15 if g["category"]=="helicopter" else 10
            p["shop"].append(dict(id="buy-"+code,name=g["name"],group=g["id"],zone=g["zone"],
                zones=[] if carrier else [zones[n] for n in (zone,*places)], state="locked",price=price,
                turn=0,stock=1,slot=1,order=len(p["shop"])+1,country="CHI",category=g["category"],
                division=carrier or t["parentId"] or key))
        return g
    def family(parent):
        return [k for k,t in templates.items() if t.get("parentId")==parent and not t.get("virtual")]

    add("US-SBCT-REC","淡水河口","start")
    for k in family("US-MD3")+["US-AD1-B1","US-AD1-LOG"]:
        g=groups[k]
        route(g,"基隆" if k.startswith("US-MD3") else "淡水河口")
        g["waitLanding"]=True
    # Nearest by number of ground links. Units already in a hub hold it.
    edges={n:[] for n in MAINLAND}
    for link in p["links"]:
        a,b=by_id[link["a"]],by_id[link["b"]]
        if a in edges and b in edges and link["ground"]:
            edges[a].append(b)
            edges[b].append(a)
    for g in p["groups"]:
        home=by_id[g["zone"]]
        if g["nation"]!="TW" or home not in edges or g["category"] not in ("ground","amphibious","helicopter"):
            continue
        frontier=deque([home])
        seen=set()
        while frontier:
            n=frontier.popleft()
            if n in HUBS:
                route(g,n)
                g["regroup"]=True
                break
            if n not in seen:
                seen.add(n)
                frontier.extend(edges[n])
    for n in MAINLAND:
        if n=="台北":continue
        for _ in range(2 if n in HUBS else 1):
            i=1+sum(g.get("wave")=="mobilizeTW" for g in groups.values())
            g=add("TW-GD0",n,"mobilizeTW",code=f"TW-RES{i:02d}",name=f"{n}预备役守备第{i}旅")
            g.update(ap=1,maxAP=1,morale=2,maxMorale=2,cohesion=1,maxCohesion=1,moveCost=2,role="守备")
            g["units"]=[row for row in g["units"] if "M60A3" not in row["unit"]]
    for k in family("JP-ARDB")+["JP-AM1"]:
        g=add(k,"日本海","japan")
        if k!="JP-AM1":
            g["embarked"]=True
            g["transport"].update(mode="sea",initial="loaded")
            route(g,"台北")
    for k in family("US-AB101"):
        if templates[k]["category"]=="helicopter":
            g=add(k,"太平洋方向","assault")
            g["ap"]=0
            route(g,"台北")
    for k in family("US-MT10"):
        g=add(k,"关岛方向","mountain")
        if g["category"]=="ground":
            g["embarked"]=True
            g["transport"]["initial"]="loaded"
        route(g,"台东")
    for k in family("US-AB82"):
        if templates[k]["category"]=="helicopter":continue
        g=add(k,"冲绳","airborne")
        g.update(day0Airlift=True,ap=0,category="ground")
        g["transport"].update(mode="none",initial="base")
        route(g,"花莲")
    for code,wave,targets in [("PJ","escape",["冲绳"]),("PJ-S","detour",["兰屿","兰屿","关岛"])]:
        g=add("US-RS33","台北",wave,code=code,name="美国空军 PJ 救援直升机")
        g["units"]=[dict(r,count=1) for r in g["units"] if r["unit"]=="HH-60W"]
        g.update(role="特战",defaultVisibilityLevel=0)
        route(g,*targets)
    for k in family("CN-GA74")+family("CN-AF-S")+family("CN-NAV3")+family("CN-NAS3"):
        if k in groups:continue
        naval=templates[k]["category"] in ("swim","fleet","amphibious")
        add(k,"东沙群岛" if naval else "广东","south",buy=True,places=() if naval else ("东沙群岛",) if templates[k]["category"]=="air" else ())
    for k in family("CN-NAV2"):
        if k not in groups:add(k,"温州海域","north",buy=True)
    for k in family("US-MD1"):
        g=add(k,"太平洋方向","marines")
        if g["category"] in ("ground","amphibious"):
            g["embarked"]=True
            g["transport"]["initial"]="loaded"
        route(g,"西表·石垣","西表·石垣","宜兰")
    for k in family("CN-GA82")+family("CN-NAV1"):
        if k in groups and groups[k]["arrival"]=="start":continue
        ground=templates[k]["category"]=="ground"
        g=add(k,"浙江" if ground else "温州海域","mass",code=k+"-MOB" if k in groups else k)
        if ground:g["day0Airlift"]=True
    for k,zone,wave,caption in [("CN-LHD76","东沙群岛","south","076型两栖攻击舰编队"),
                                ("CN-CV3","东沙群岛","final","004型航空母舰编队"),
                                ("US-CVN79","太平洋方向","final","福特号航母打击群")]:
        add(k,zone,wave,buy=wave=="south",name=caption)
        for w in family(templates[k]["airWingId"]):
            if w=="CN-LHA76-UCAV":w="CN-U4"
            g=add(w,zone,"deck" if k!="US-CVN79" else "final",carrier=k,buy=k!="US-CVN79",
                  code=w+"-076" if w=="CN-U4" else w)
            if k=="US-CVN79":g["name"]=g["name"].replace("肯尼迪号","福特号")
    # A second transport descriptor for as-yet unpurchased 71st Army offers.
    # The ordinary on-map version always points to the original ground group.
    for g in p["groups"]:
        if g.get("day0Airlift") and g["ap"]==0 and g["side"]=="red":
            g["rapidAir"]=True
    regroup(p)
    return check(p)


def migrate():
    import campaign_catalog,day0,day0_models,taipei,business as ub,json
    from campaign_editor import SAVE,save,revision,atomic
    rev=revision(SAVE)
    raw=SAVE.read_bytes()
    p=extend(json.loads(raw))
    a=ub.Edat(ub.TARGET/ub.TIER/"NDF_Win.dat")
    cards=campaign_catalog.cards(ub.editor(a.get(taipei.GFX)).template,ub.Edat(ub.TARGET/ub.TIER/"ZZ_Win.dat"))
    day0_models.assign(p,cards,day0.OUT)
    day0.report(p)
    atomic(day0.OUT/("before-stage-"+rev+".json"),raw)
    save(SAVE,p,rev)


if __name__=="__main__":
    migrate()
