"""UB order metadata shared by the editor and the offline strategic module."""
import json
import re

ORDERS = {
    "US-CSG5": ("Washington", "红方首次控制台湾本岛任一区后前往东海。"),
    "US-CVN79": ("Ford", "携舰载固定翼追踪最近的中国航母或两栖攻击舰，无目标前往 STRAIT 1C。"),
    "US-LHA6": ("America", "关岛方向接应南线美军船团，先行清理敌舰，护送至登陆口。"),
    "US-CSG-N": ("Reagan", "出日本海接应冲绳及太平洋方向美军船团，护送至登陆口。"),
    "US-LHD1": ("Wasp", "关岛方向出场前往 TAIWAN EAST，其余出场点前往 TAIWAN NORTH。"),
}
FREE = "争夺区友军优先，其次允许转场至蓝控且有友军的西表或巴丹机场，最后护航非争夺区友军。"
RANK = "直飞可达的同档目标优先陆战一师、第一装甲师、其他。"
ROTOR = "保留母舰编制和原有出场方式，直升机独立移动，不自动随舰。"


def refresh_deck_notes(p):
    """Upgrade generated notes on editor load, preserving player-written orders."""
    for g in p["groups"]:
        old = g.get("scriptOrder", "")
        prior, sep, action = old.partition("【行动】")
        if g.get("carrier") and g["category"] == "helicopter":
            if not sep or action == "留驻母舰，随本体移动。":
                g["scriptOrder"] = prior + "【行动】" + ROTOR
        elif g.get("origin") == "US-CVN79" and action.startswith("携全载荷"):
            g["scriptOrder"] = prior + sep + action.replace("携全载荷", "携舰载固定翼", 1)


def traits(g):
    units = " ".join(i["unit"] for i in g["units"])
    bomber = bool(re.search(r"\bB-?(?:1B|2A?|21|52H?)\b", units))
    extra = not (g.get("carrier") or bomber) and bool(re.search(r"\bF-?(22|35)", units))
    fighter = g["role"] == "战机" and not bomber
    return fighter, bomber, extra


def describe(p):
    refresh_deck_notes(p)
    for g in p["groups"]:
        if g["side"] != "blue":
            continue
        key = g.get("origin")
        note = ""
        if key in ORDERS:
            note = ORDERS[key][1]
        elif g.get("carrier"):
            if g["category"] == "air":
                note = "母舰遇敌优先回防，其次支援争夺中的冲绳。自由护航选距红军最近的友军，驻舰不转场。"
                if traits(g)[0]:
                    note += RANK
            elif g["carrier"] in ("d0-US-LHA6", "d0-US-CSG-N"):
                note = ROTOR + "行动力允许时优先支援本群和受护船团。"
        elif g["category"] == "air":
            fighter, bomber, extra = traits(g)
            note = "先保卫本场，同档支援最远友军。"
            note += "先争夺区再非争夺区，重轰炸机禁止转场。" if bomber else FREE
            if extra:
                note += "可增选蓝控有友军的本岛机场。"
            if fighter:
                note += RANK
        elif g["id"] == "d0-PJ-S" or g.get("wave") == "marines":
            where = "兰屿" if g["id"] == "d0-PJ-S" else "西表·石垣"
            steps = g["ai"]["targets"]
            if len(steps) == 3 and steps[0] == steps[1]:
                del steps[1]
            note = "首次抵达" + where + "陆区后当日休整，次日继续。"
        if note:
            g["scriptOrder"] = g.get("scriptOrder", "").split("【行动】")[0] + "【行动】" + note


def saved_orders(forms, idx):
    """Match day0_build target order, including both forms of a transported leader."""
    from day0_build import entry, symbol
    by_name = {symbol(g)+suffix:i for i,(g,suffix,_) in enumerate(forms)}
    groups = {g["id"]:g for g,_,_ in forms}
    for i,(g,_,_) in enumerate(forms):
        steps = []
        for step in g["ai"]["targets"]:
            if step["kind"] == "zone":
                steps.append((idx[step["ref"]], -1))
            else:
                leader = groups[step["ref"]]
                for key in dict.fromkeys([entry(leader), symbol(leader)]):
                    steps.append((-1, by_name[key]))
        for j,(zone,leader) in enumerate(steps):
            yield i,j,len(steps),zone,leader


def escort_metadata(forms, idx, ids):
    """One identity across embarkations. Only US sea transports need guards."""
    for g,suffix,kind in forms:
        key=g["origin"]
        us=g["side"]=="blue" and g["nation"]=="US"
        sea=us and (kind=="swim" or suffix=="_Ship")
        base=sea or (us and not suffix and g["transport"]["mode"]=="sea")
        standby=us and key.startswith(("US-CSG","US-DD")) and key not in ORDERS
        lane="Unassigned"
        ports=[]
        if base:
            if g.get("wave") in ("stryker","strykerAlt","mountain"):
                lane="Southern"
            elif key.startswith(("US-MD1-","US-MD3-")) or g.get("wave")=="assaultConvoy":
                lane="Northern"
            steps=g["ai"]["targets"]
            # Follow orders and unassigned purchases must retain their native
            # choice of next sector. Do not target a helicopter with a fleet.
            if steps and steps[0]["kind"]=="zone":
                ports=[idx[s["ref"]] for s in steps if s["kind"]=="zone"]
        first,second=(ports+[-1,-1])[:2]
        yield "{%d,%s,%d,%d,%d,%d}," % (ids[g["id"]] if base else -1,lane,
                                           first,second,sea,standby)


def emit(plan, forms, sectors):
    if not sectors or plan.get("fixedNodes") != 2:
        return ""
    zones = plan["zones"]
    idx = {v["id"]:i for i,v in enumerate(zones)}
    names = {v["name"]:i for i,v in enumerate(zones)}
    ids = {g["id"]:i for i,(g,suffix,_) in enumerate(forms) if not suffix}
    areas = ["东海","STRAIT 1C","TAIWAN EAST","TAIWAN NORTH","关岛方向","关岛","冲绳","西表·石垣","巴丹北岛","巴丹南岛","兰屿",
             "日本海","日本方向","太平洋方向","宫古北","宫古南","TAIWAN NORTH 2","TAIWAN EAST 2","宜兰","花莲","基隆"]
    ports = {s["zone"] for s in plan["sites"] if s["kind"]=="airport"}
    lines = ["#define UB_FLEET 1", "static constexpr int landmarks[]={" +
             ",".join(str(names[name]) for name in areas)+"};",
             "static constexpr Area mapAreas[]={"]
    for v in zones:
        lines.append("{%s,%d,%d,%d}," % (json.dumps(sectors[v["id"]]),v["access"]=="blueBlocked",v["id"] in ports,v["terrain"]=="sea"))
    lines += ["};","static constexpr Link routes[]={"]
    for e in plan["links"]:
        lines.append("{%d,%d,%d,%d}," % (idx[e["a"]],idx[e["b"]],e["kind"]=="sea",e["kind"]=="coast" and e["ground"]))
    lines += ["};","static constexpr EscortForm escorts[]={"]
    lines.extend(escort_metadata(forms,idx,ids))
    lines += ["};","static constexpr Mission missions[]={"]
    for g,suffix,kind in forms:
        key = g["origin"]
        # HeloWing records the original deck for old-save recovery on both
        # sides. Its movement is left to the player or the native AI.
        mode = "HeloWing" if kind == "helicopter" and g.get("carrier") else "Passive"
        if g["side"] == "blue":
            if key in ORDERS:
                mode = ORDERS[key][0]
            elif kind == "air":
                mode = "DeckWing" if g.get("carrier") else "Wing"
        rank = 2 if key.startswith("US-MD1-") else int(key.startswith("US-AD1-"))
        hull = bool(g.get("strategicHull")) and key.startswith(("CN-CV","CN-LHD"))
        convoy = suffix == "_Ship" or kind == "swim" or key in ("TW-LPD","JP-AM1")
        rest = -1
        if g["id"] == "d0-PJ-S":
            rest = names["兰屿"]
        elif g.get("wave") == "marines" and not suffix and kind != "air":
            rest = names["西表·石垣"]
        follow = next((s["ref"] for s in g["ai"]["targets"] if s["kind"]!="zone"), None)
        leader = ids.get(g.get("carrier") or follow,-1)
        flags = (*traits(g),hull,convoy,kind in ("air","transportPlane"))
        lines.append("{%s,%d,%d,%d,%d,%s}," % (mode,leader,rest,rank,g["moveCost"],",".join(str(int(x)) for x in flags)))
    from air_contact import metadata
    import battle_command
    import carrier_assignment
    lines += ["};", "static constexpr SavedOrder savedOrders[]={"]
    lines.extend("{%d,%d,%d,%d,%d}," % row for row in saved_orders(forms,idx))
    return "\n".join(lines+["{-1,0,0,-1,-1}};",*metadata(plan, forms),*battle_command.metadata(plan),
                            *carrier_assignment.metadata(forms),""])
