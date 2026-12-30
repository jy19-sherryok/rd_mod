"""Select an existing armory mesh for each strategic counter. No asset imports."""
import csv

# Use the strategic-only hull where the game has no tactical card.
HULL = {**{k:(114319,"尼米兹号") for k in ("US-CSG1","US-CSG3","US-CSG9","US-CSG11","US-CSG-N")},
        "US-LHA6":(114322,"贝劳伍德号"),"US-LHD1":(114322,"贝劳伍德号"),
        "CN-CV3":(114319,"尼米兹号"),"US-CVN79":(114319,"尼米兹号"),
        "CN-LHD76":(114322,"贝劳伍德号"),"JP-AM1":(114322,"贝劳伍德号"),"CN-CV0": (114318,"库兹涅佐夫号"), "CN-CV1": (114318,"库兹涅佐夫号"),
        "CN-CV2": (114319,"尼米兹号"), "US-CSG5": (114319,"尼米兹号"),
        "CN-LHD75": (114322,"贝劳伍德号")}
PREFER = {
    "装甲": ("ZTZ-", "M1A2", "CM-11", "M60A3"),
    "机步": ("ZBL-09", "ZSL-92", "CM-34", "CM-33"),
    "轻步": ("MENGSHI APC",), "特战": ("MENGSHI APC", "AAVP", "M998"),
    "两栖": ("ZBD-05", "AAV7", "CM-33"), "滨海": ("ZBD-05","ACV-","AAV7"),
    "船团": ("ZBD-05","ROC LCU"), "空突": ("Z-20","MH-60M","UH-60M"),
    "侦察": ("M1127 RV","ZBL-09 REC","MENGSHI REC","CM-34","AAV7","M998 SCOUT","CHUNG SHYANG","CARDINAL"),
    "勤务": ("SX2300","SX2190","EQ2102","FMTV","CM-33","CM-21","M35A2","ZSD-89"),
    "补给": ("SX2300","SX2190","EQ2102"), "守备": ("CM-11","CM-12","M60A3","M41D","CM-21","V-150","M998"),
}
HELO = {"陆航":("Z-10", "AH-64", "AH-1", "Z-8L"),"补给":("Z-8L LOG","Z-20 LOG"),
        "侦察":("Z-19",), "空突":PREFER["空突"]}


def choose(group, cards):
    key = group["origin"]
    if key in HULL:
        uid,name = HULL[key]
        return dict(kind="mesh",id=uid,name=name)
    kind,role = group["category"],group["role"]
    candidates = [cards[uid] for row in group["units"] for uid in
                  (row["unitId"],row.get("transportId")) if uid and cards[uid]["category"]!="步兵"
                  and "ZHI HUI" not in cards[uid]["name"] and " CMD" not in cards[uid]["name"]]
    if key.startswith("US-MD3-"):
        prefs = {"滨海":("ACV-P","AAVP7"),"两栖":("ACV-30","ACV-P"),"船团":("ACV-P",),
                 "侦察":("LAV-25",),"火力":("M142",),"勤务":("MTVR",)}[role]
        card = next(c for prefix in prefs for c in candidates if c["name"].startswith(prefix))
        return dict(kind="unit",id=card["id"],name=card["name"])
    prefs={"US-SOFA-SFG1":"M1278 JLTV","US-MD1-MR1":"ACV-P","US-MD1-MR5":"ACV-P","US-MD1-MR7":"MV-22",
           "JP-OKI-INF":"KYU-ROKU","JP-OKI-ARM":"KYU-MARU","JP-OKI-AD":"TYPE 12 SSM",
           "US-MD1-ASSAULT":"M1A1","US-MD1-RECON":"LAV-25","US-MD1-MR11":"M142",
           "US-AD1-B3":"ABRAMSX","US-AB82-RC":"M1278","JP-AR1":"KYU-ROKU","JP-AR2":"HMV","JP-AR3":"HMV"}
    if key in prefs:
        card=next((c for c in candidates if c["name"].startswith(prefs[key])),None)
        if card:return dict(kind="unit",id=card["id"],name=card["name"])
    if key=="US-RS33":return dict(kind="unit",id=155010,name="HH-60W")
    if key=="TW-LPD":
        card, = [c for c in cards.values() if c["name"]=="YU SHAN"]
        candidates = [card]
    if kind in ("air","fleet","transportPlane"):
        prefs = ("B-21",) if key=="US-BW509" else ()
    elif kind=="helicopter":
        prefs = HELO.get(role,())
    else:
        prefs = PREFER.get(role,())
    card = next((c for prefix in prefs for c in candidates if c["name"].startswith(prefix)),None)
    if card is None:
        card = next(c for c in candidates if not any(
            word in c["name"] for word in (" CMD"," CV","FOB","CM-26","[DECK]")))
    return dict(kind="unit",id=card["id"],name=card["name"])


def assign(plan,cards,out):
    with (out/"counters.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.writer(f)
        w.writerow(["棋子","编制","类别","外形来源","外形","资源编号","空运入场"])
        for g in plan["groups"]:
            g["appearance"] = choose(g,cards)
            a = g["appearance"]
            w.writerow([g["id"],g["name"],g["category"],"战略专用" if a["kind"]=="mesh" else "军械库",
                        a["name"],a["id"],"Y-20" if g.get("day0Airlift") else ""])


def relative_scale(kind, name):
    """Compare to a native fighter, vehicle or destroyer on the same support."""
    if kind=="fleet":
        return 1.
    if kind in ("air","transportPlane"):
        if any(t in name for t in ("B-52","B-1B","B-21","Y-20","KJ-2000","KJ-3000","RQ-4")):
            return .46
        if any(t in name for t in ("H-6","KQ-200","KJ-500","Y-9","P-3C","E-7A","C-130")):
            return .62
    return 1.
