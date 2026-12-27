"""Materialise the Day 0 scenario from the local editor's command tree."""
import csv
import json
from copy import deepcopy
from collections import Counter
from campaign_editor import SAVE, save, revision, atomic
from project import check
from business import WORK

OUT = WORK.parent / "day0"
# Board sectors, including approximations for abstract and off-map formations.
TW = {
    "桃园": "B269 B584 I109 ART21 EN53 CB33 UAS6 RC6 AV0 AV-AAS0 LOG3",
    "新竹": "B542 I206 W2 HF1",
    "新北西": "I153 D0 M0 MU1",
    "新北东": "I249",
    "宜兰": "D1",
    "台北": "MP0 AA791",
    "基隆": "M3",
    "台中": "B234 B586 I302 ART58 EN52 CB36 UAS10 RC10 AV1 AV-AAS1 SO1 SO2 LOG5 MP1 AA792 W3",
    "彰化": "I104",
    "云林": "I257",
    "嘉义": "I101 I117 W4",
    "台南": "I203 I137 AV4 W1",
    "高雄": "B564 ART43 EN54 CB39 UAS8 RC8 M1 M2 M4 M6 MS LOG4 MP2 AA793 MU2 NA-1",
    "屏东": "B333 HF2 W6",
    "花莲": "D2-INF LOG2 MP3 AA794 W5 HF3 NA-2",
    "台东": "D3 W7",
    "绿岛": "TI07", "兰屿": "TI08",
    "澎湖": "D4-INF UAS0 LOG1 AA795",
    "金门": "GD1 GD2 AV3 M5",
    "TAIWAN SOUTHWEST": "NS242 NS262 LPD NSG0 NSG1 NREP",
    "TAIWAN NORTH": "NS212 NS232 NS252 NS231 NS251",
    "STRAIT 2C": "NS226 NS268",
}
RESERVE = "台北 新北西 基隆 桃园 新竹 苗栗 台中 彰化 南投 云林 嘉义 台南 高雄 屏东 宜兰 花莲 台东 澎湖".split()
OMIT = {"TW-GD0", "TW-GD3", "TW-GD4", "TW-GD5", "TW-D7-INF"}
STRAIT = ["STRAIT 1A", "STRAIT 1B", "STRAIT 1C"]
ALERT = ("DAY 0 - STRAIT ALERT. The opening deployment is complete. Check reinforcements and available entry points.",
         "開局警報　海峽局勢升級，首批部隊已就位。請確認增援名單與可用出場區。")
MENU_LIMIT = 7
SECTIONS = {
    "CN-AB": [
        ("Airborne Brigades", "空降兵军主力", "AB-127 AB-128 AB-130 AB-131 AB-133 AB-134"),
        ("Airborne SOF", "空降兵军特战", "AB-SOF AB-LS"),
    ],
    "CN-GA71": [
        ("71 Combined", "71军合成旅", "B2 B35 B160 B178 B179 B235"),
        ("71 Support", "71军火力保障", "GA71S1 GA71S2 GA71S5 GA71S6 GA71-LOG GA71-SUP"),
        ("71 Assault & ISR", "71军突击侦察", "GA71S3 GA71S4 LT71 AH71 RC71 GA71-LIFT GA71-REC"),
    ],
    "CN-GA74": [
        ("74 Maneuver", "74军机动登陆", "B1 B16 B125 B132 B154 B163 GA74-LIFT"),
        ("74 Support", "74军火力保障", "GA74S1 GA74S2 GA74S5 GA74S6 GA74-SUP"),
        ("74 Assault & ISR", "74军突击侦察", "GA74S3 GA74S4 GA74-REC"),
    ],
    "CN-GA72": [
        ("72 Maneuver", "72军机动登陆", "B10 B34 B85 B90 GA72-LIFT"),
        ("72 Support", "72军火力保障", "GA72S1 GA72S2 GA72S5 GA72S6 GA72-SUP"),
    ],
}
MENU_NAMES = {cn:en for sections in SECTIONS.values() for en,cn,_ in sections}


def regroup(p):
    """Count even locked offers so later unlocks cannot overflow a menu."""
    groups = {g["id"]:g for g in p["groups"]}
    parents = {t["id"]:t.get("parentId") for t in p["formationTemplates"]}
    by_parent = {}
    for offer in p["shop"]:
        g = groups[offer["group"]]
        key = g["origin"]
        if g.get("fallbackFor"):continue
        parent = groups[g["carrier"]]["origin"] if g.get("carrier") else parents[key] or key
        by_parent.setdefault(parent, []).append((offer,key))
    for parent, rows in by_parent.items():
        if len(rows) <= MENU_LIMIT:
            for offer,_ in rows:
                offer["division"] = parent
            continue
        for offer,key in rows:
            section, = [cn for _,cn,keys in SECTIONS[parent] if key.removeprefix("CN-") in keys.split()]
            offer["division"] = section
    counts = Counter(o["division"] for o in p["shop"])
    assert max(counts.values(),default=0) <= MENU_LIMIT, counts
    return counts


def taiwan(key):
    short = key[3:]
    if short.startswith("TR"):
        return RESERVE[int(short[2:4])-1]
    zone, = [z for z, keys in TW.items()
             for prefix in keys.split() if short == prefix or short.startswith(prefix + "-")]
    return zone


def prepare(p):
    assert not p["events"] and not p["shop"] and len(p["groups"]) == 3
    p["groups"] = []
    p["day0"] = 1
    zones = {z["name"]:z for z in p["zones"]}
    templates = {t["id"]:t for t in p["formationTemplates"]}
    # The pre-opening snapshot predates the command library's vision update.
    from command_roster import read_designs
    for design in read_designs():
        t = templates.get(design["id"])
        if t and t.get("visionRange")==4 and design["visionRange"]==3:
            t["visionRange"] = 3
    groups = {}

    def deploy(key, zone, *others, buy=False, number=1, carrier=None, price=None):
        t = templates[key]
        assert not t["virtual"] and t["units"]
        g = deepcopy(t)
        for attr in ("parentId", "virtual", "airWingId", "convoyId"):
            g.pop(attr, None)
        code = key if number == 1 else key + "-" + str(number)
        assert code not in groups
        if number > 1:
            g["name"] += " " + str(number)
        groups[code] = g
        g.update(id="d0-" + code, origin=key, zone=zones[zone]["id"],
                 arrival="reserve" if buy else "start", ai=dict(mode=None, targets=[], purchases=[]))
        mode = g["category"]
        if mode == "ground" and g["nation"] in ("US", "CHI"):
            g["transport"].update(mode="sea", initial="base", loadAP="yes", unloadAP="yes")
        if mode == "amphibious":
            if key.startswith("CN-"):
                g.update(category="swim", appearance=dict(kind="unit", id=138835, name="ZBD-05"))
                g["transport"].update(mode="none", initial="base", loadCost=None, unloadCost=None)
            else:
                g["transport"]["initial"] = "base"
        if key in ("US-AD1-B1", "US-AD1-LOG"):
            g["defaultVisibilityLevel"] = 2
        if t["parentId"] == "CN-GA71" and mode == "ground":
            g.update(ap=0, day0Airlift=True)
            # The offer points to the arriving aircraft. After landing the
            # ordinary ground unit has the same port option as its peers.
            g["notes"] += " 浙江空运到达，落地后可在港口装船。"
        if carrier:
            g["carrier"] = groups[carrier]["id"]
        p["groups"].append(g)
        if buy:
            division = carrier or t["parentId"] or key
            points = price or {"fleet":20, "swim":20, "helicopter":15,
                               "air":10, "amphibious":20}.get(mode, 20 if g["role"] in ("装甲","机步") else 10)
            locations = [] if carrier else [zones[name]["id"] for name in (zone,*others)]
            locked = carrier and groups[carrier]["arrival"] == "reserve"
            p["shop"].append(dict(id="buy-"+code, name=g["name"], group=g["id"], zone=g["zone"],
                zones=locations, state="locked" if locked else "open", price=points, turn=0, stock=1,
                slot=1, order=len(p["shop"])+1, country="CHI", category=g["category"], division=division))
        return g

    def many(keys, *places, **kwargs):
        for key in keys.split():
            deploy(key, *places, **kwargs)

    for key, t in templates.items():
        if t.get("nation") == "TW" and not t["virtual"] and key not in OMIT:
            deploy(key, taiwan(key))
        parent = t.get("parentId")
        if parent == "CN-GA73":
            if key.endswith("-LIFT"):
                place = STRAIT[0]
            elif t["category"] == "amphibious":
                place = STRAIT[1]
            elif key in ("CN-GA73S3","CN-GA73S4"):
                place = "福州"
            elif key.startswith("CN-B") or key == "CN-GA73S5":
                place = "厦门"
            else:
                place = "泉州"
            deploy(key, place)
        if parent == "CN-GA72":
            if t["category"] == "amphibious":
                deploy(key, "温州海域")
            elif key in ("CN-GA72S3","CN-GA72S4","CN-GA72-REC"):
                deploy(key, "浙江")
            elif key.endswith("-LIFT"):
                deploy(key, "温州海域", "马祖列岛", buy=True)
            else:
                deploy(key, "浙江", buy=True)
        if parent == "CN-GA71":
            locations = {"helicopter":["浙江","温州海域"], "swim":["温州海域"],
                         "amphibious":["温州海域"]}.get(t["category"], ["浙江"])
            deploy(key, *locations, buy=True)

    many("CN-AF7 CN-AF78 CN-AF83 CN-AF86","厦门")
    many("CN-AF8 CN-AF9 CN-AF-SEAD CN-AF-EW","福州","厦门",buy=True)
    many("CN-AF28 CN-AF29 CN-AF77","江西")
    deploy("CN-AF30","江西","广东",buy=True)
    deploy("CN-AFR93","泉州")
    many("CN-AF75 CN-AF76","江西","浙江",buy=True)
    for key, count, zone in [("CN-U1",1,"东沙群岛"),("CN-U2",3,"福州")]:
        deploy(key,zone)
        for n in range(2, count+2):
            deploy(key,"东沙群岛","厦门","福州","浙江",buy=True,number=n)
    many("CN-DD3 CN-FF13",STRAIT[0])
    many("CN-DD6 CN-FF15",STRAIT[1])
    many("CN-FF14 CN-FF16 CN-AX2 CN-NAV1-ISR",*STRAIT,buy=True)
    deploy("CN-NAS1-H","马祖列岛","温州海域","浙江",buy=True)
    many("CN-NAS1-MP CN-NA14","浙江",buy=True)
    deploy("CN-FF11","温州海域")
    deploy("CN-DD9","东沙群岛")
    for key, zone in [("CN-CV0","温州海域"),("CN-CV1","东沙群岛"),("CN-CV2","东沙群岛"),
                      ("CN-LHD75",STRAIT[2]),("US-CSG5","日本方向")]:
        deploy(key, zone, buy=key=="CN-CV1", price=30)
        for uid, t in templates.items():
            if t.get("parentId")==templates[key]["airWingId"]:
                deploy(uid,zone,carrier=key,buy=key in ("CN-CV0","CN-CV1"))
    deploy("CN-U3",STRAIT[2],carrier="CN-LHD75")
    deploy("CN-U4","东沙群岛",carrier="CN-CV2")
    many("US-AD1-B1 US-AD1-LOG US-SOFN-NS2","花莲")
    many("US-SOFA-RR75 US-SOFN-NS1","高雄")
    many("US-AF18 US-FW35 US-AF-ISR US-AF-UAV US-AF-EW US-AF-AEW","冲绳")
    for key,t in templates.items():
        if t.get("parentId")=="US-MD3" and not t["virtual"]:
            deploy(key,"日本海" if key=="US-MD3-LIFT" else "冲绳")
    many("US-BW509 US-BW2 US-BW5","夏威夷")
    many("US-BW7 US-BW28","关岛")
    deploy("US-TF73","关岛方向")
    p["events"].append(dict(id="d0Alert",name="开局警报",action="message",message=ALERT[1],side="red",
        when="turn",turn=0,zone="z44",target="z44",requires="",group="",order=0,points=0,threshold=0))
    for o in p["shop"]:
        if o["state"] == "locked":
            p["events"].append(dict(id="unlock-"+o["id"],name="山东舰到场开放"+o["name"],
                when="onMap",watch=groups["CN-CV1"]["id"],side="red",zone=o["zone"],target=o["zone"],
                action="unlock",offer=o["id"],turn=0,order=len(p["events"]),group="",requires="",threshold=0,points=0))
    # Keep every hand-drawn facility. Add only missing fixed-wing bases and sea producers.
    from shapely.geometry import shape
    import shapely as sh
    for kind, names in [("navalRefit",[STRAIT[0],"马祖列岛"]),("airport",["新竹","嘉义","花莲","屏东"])]:
        for name in names:
            z = zones[name]
            if any(r["kind"]==kind and r["zone"]==z["id"] for r in p["sites"]):
                continue
            c = sh.maximum_inscribed_circle(shape(z["geometry"]), tolerance=500)
            x,y = c.coords[0]
            p["sites"].append(dict(id="d0site-"+z["id"],zone=z["id"],kind=kind,
                                   xy=[x+.42*c.length,y+.26*c.length]))
    assert set(groups) >= {k for k,t in templates.items() if t.get("nation")=="TW" and not t["virtual"]} - OMIT
    regroup(p)
    return check(p)


def report(p):
    zones = {z["id"]:z["name"] for z in p["zones"]}
    shop = {o["group"]:o for o in p["shop"]}
    with (OUT/"deployment.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.writer(f)
        w.writerow(["编号","名称","状态","部署区或出生点","配属","政治点","初始行动力","视野","可见等级","单位数","购买分组"])
        for g in p["groups"]:
            o = shop.get(g["id"],{})
            places = " / ".join(zones[i] for i in o.get("zones",[g["zone"]]))
            w.writerow([g["id"],g["name"],{"open":"可购买","locked":"待解锁",None:"已部署"}[o.get("state")] if o or g["arrival"]=="start" else "剧情增援",
                        places or "母舰",g.get("carrier",""),o.get("price",""),g["ap"],g["visionRange"],
                        g["defaultVisibilityLevel"],sum(row["count"] for row in g["units"]),o.get("division","")])
    print(Counter((g["nation"],g["arrival"]) for g in p["groups"]),Counter(o["state"] for o in p["shop"]))


def materialize(source, folder):
    """Build the opening from the pre-Day 0 editor snapshot and installed cards."""
    import business as ub
    import campaign_catalog
    import day0_board
    import day0_models
    import taipei

    from strait_stage import extend
    p = extend(prepare(source))
    day0_board.migrate(p, folder)
    archive = ub.Edat(ub.TARGET / ub.TIER / "NDF_Win.dat")
    graph = ub.editor(archive.get(taipei.GFX)).template
    labels = ub.Edat(ub.TARGET / ub.TIER / "ZZ_Win.dat")
    day0_models.assign(p, campaign_catalog.cards(graph, labels), folder)
    return check(p)


if __name__ == "__main__":
    import sys
    OUT.mkdir(parents=True,exist_ok=True)
    rev = revision(SAVE)
    raw = SAVE.read_bytes()
    p = materialize(json.loads(raw), OUT)
    report(p)
    if "--save" in sys.argv:
        atomic(OUT/("before-"+rev+".json"), raw)
        save(SAVE,p,rev)
