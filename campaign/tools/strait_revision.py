"""Apply the three local scenario sheets to an existing phase-two board."""
from copy import deepcopy
from collections import Counter
import json
import business as ub
import day0
from project import check
from strait_stage import MAINLAND

SPLIT = {
    "US-MD1-AIR": ("陆战一师配属攻击直升机队", "陆战一师配属 F-35B 中队", "战机"),
    "US-RS33": ("第33救援中队直升机分队", "第33救援中队 HC-130J 分队", "空运"),
    "US-SOFF-1": ("第1特战联队固定翼大队", "第1特战联队 CV-22B 分队", "陆航"),
    "US-SOFF-353": ("第353特战联队固定翼大队", "第353特战联队 CV-22B 分队", "陆航"),
}
PAC, GUAM, JP = "太平洋方向", "关岛方向", "日本海"
SEA = (JP, GUAM, PAC)
HOME = ("福州","厦门","广东","浙江","泉州","江西")
ARMOR = ("US-AD1-B2","US-AD1-B3","US-AD1-ART","US-AD1-CAB")
FLEETS = ("US-CSG1","US-CSG3","US-CSG9","US-CSG11")
DAYS = {"ab2":2,"central":2,"naval5":5,"naval6":6,"mechanized7":7}


def flight_types(graph):
    cache={}
    def kind(uid):
        if uid not in cache:
            ref=dict(graph.read(uid)[0]["Modules"]).get("MouvementHandler")
            cls=graph.cls(graph.read(ref["ref"])[0]["Default"]["ref"]) if ref else ""
            cache[uid]={"TMouvementHandlerAirplaneDescriptor":"air",
                        "TMouvementHandlerHelicopterDescriptor":"helicopter"}.get(cls)
        return cache[uid]
    return kind


def mixed(p,kind):
    return [g["id"] for g in p["formationTemplates"]+p["groups"] if g.get("nation")=="US"
            and {"air","helicopter"} <= {kind(r["unitId"]) for r in g["units"]}]


def split(p,kind):
    ts={t["id"]:t for t in p["formationTemplates"]}
    for key,(name,title,role) in SPLIT.items():
        base=ts[key]
        if key+"-DET" in ts:continue
        det=deepcopy(base)
        category="air" if base["category"]=="helicopter" else "helicopter"
        rows=base["units"]
        det.update(id=key+"-DET",name=title,category=category,role=role,appearance=None,
                   units=[r for r in rows if kind(r["unitId"])==category],plannedUnits=[])
        base.update(name=name,units=[r for r in rows if kind(r["unitId"])!=category])
        assert det["units"] and base["units"]
        for t in (base,det):
            t["notes"]="与同上级的另一飞行分队分别行动。"
        if key=="US-MD1-AIR":
            det["defaultVisibilityLevel"]=0
        p["formationTemplates"].append(det)
        for g in p["groups"]:
            if g["origin"]!=key:continue
            if g.get("wave") in ("escape","detour"):
                assert all(kind(r["unitId"])=="helicopter" for r in g["units"])
                continue
            assert g["units"]==rows and key=="US-MD1-AIR"
            g.update(units=deepcopy(base["units"]),name=name,notes=base["notes"])
    assert not mixed(p,kind),mixed(p,kind)


def fallbacks(p):
    # Only nine offers can actually lose all sites on this board. Ship-bound
    # wings retain the assignment tag and never become land-based aircraft.
    by_name={z["name"]:z["id"] for z in p["zones"]}
    safe={z["id"] for z in p["zones"] if z["access"]=="blueBlocked" and z["side"]=="red"}
    groups={g["id"]:g for g in p["groups"]}
    for o in p["shop"].copy():
        if o["country"]!="CHI" or not o["zones"] or not safe.isdisjoint(o["zones"]):continue
        g=groups[o["group"]]
        if g["id"]+"-ALT" in groups:continue
        naval=g["category"]=="fleet"
        assert g["category"] in ("fleet","air") and not g.get("carrier")
        location=by_name["温州海域" if naval else "江西"]
        assert location in safe
        backup=deepcopy(g)
        backup.update(id=g["id"]+"-ALT",zone=location,wave="fallback",fallbackFor=g["id"],
                      name=g["name"]+"（应急）")
        p["groups"].append(backup)
        p["shop"].append(dict(o,id=o["id"]+"-ALT",name=backup["name"],group=backup["id"],
            zone=location,zones=[location],state="locked",order=len(p["shop"])+1,
            division="海军应急增援" if naval else "空军应急增援"))
    day0.regroup(p)
    return p


def revise(p,graph):
    from strait_timeline import timeline
    kind=flight_types(graph)
    if p.get("fixedNodes")==2:
        assert not mixed(p,kind)
        return check(timeline(fallbacks(p)))
    assert p["straitStage"]==2
    if not p.get("fixedNodes"):split(p,kind)
    ts={t["id"]:t for t in p["formationTemplates"]}
    gs={g["id"]:g for g in p["groups"]}
    ids={z["name"]:z["id"] for z in p["zones"]}
    def family(key):
        return [k for k,t in ts.items() if t.get("parentId")==key and not t.get("virtual")]
    def add(key,zone,wave,*,code=None,buy=False,places=(),carrier=None,target=None):
        t=ts[key]
        g=deepcopy(t)
        assert not g["virtual"] and g["units"]
        for k in ("parentId","virtual","convoyId","airWingId"):
            g.pop(k,None)
        code=code or key
        gid="d0-"+code
        assert gid not in gs,gid
        ai=dict(mode=None,targets=[dict(kind="zone",ref=ids[target])] if target else [],purchases=[])
        g.update(id=gid,zone=ids[zone],origin=key,wave=wave,arrival="start" if wave=="start" else "reserve",ai=ai)
        if carrier:g["carrier"]="d0-"+carrier
        if g["category"]=="ground" and zone in SEA:
            g["transport"].update(mode="sea",initial="loaded",loadAP="yes",unloadAP="yes")
            g["embarked"]=True
        elif g["category"]=="ground":
            g["transport"].update(mode="sea",initial="base",loadAP="yes",unloadAP="yes")
        if g["category"]=="airborne":
            g.update(day0Airlift=True)
            g["transport"].update(mode="none",initial="base")
        gs[gid]=g
        p["groups"].append(g)
        if buy:
            price=30 if g.get("strategicHull") else 20 if g["category"] in ("fleet","airborne") or g["role"] in ("装甲","机步") else 15 if g["category"]=="helicopter" else 10
            p["shop"].append(dict(id="buy-"+code,name=g["name"],group=gid,zone=g["zone"],
                zones=[] if carrier else [ids[n] for n in (zone,*places)],
                state="open" if wave=="open" else "locked",price=price,turn=DAYS.get(wave,0),
                stock=1,slot=1,order=len(p["shop"])+1,country=g["nation"],category=g["category"],
                division=carrier or t["parentId"] or key))
        return g
    if not p.get("fixedNodes"):
        for key in family("CN-AB"):
            add(key,"江西","ab2" if key in ("CN-AB-130","CN-AB-133","CN-AB-134") else "open",buy=True)
        for key in family("CN-AF-C"):add(key,"江西","central",buy=True)
        for key in family("CN-NAS2"):add(key,"浙江","naval6" if key=="CN-NA12" else "naval5",buy=True)
        add("CN-AF-X","厦门","trials",buy=True)
        for k in ("US-FW8","US-FW51"):add(k,JP,"start")
        add("US-EFS4","冲绳","open",buy=True)
        for key in ("US-AF-EX","US-FS67"):add(key,"冲绳","bomber",buy=True)
        for key in ("US-FW354","US-FW388"):add(key,"冲绳","stealth",buy=True)
        for key in ("US-FW3","US-FW1","US-FW15"):add(key,"冲绳","intercept")
        # A detached fixed-wing unit needs a land base, unlike the marine helicopters.
        add("US-MD1-AIR-DET","关岛","marines")
        for key in family("US-SBCT"):
            if key=="US-SBCT-REC":continue
            add(key,GUAM,"stryker",target="花莲")
            add(key,GUAM,"strykerAlt",code=key+"-ALT",target="西表·石垣")
        for key in ARMOR:
            for suffix,target in [("K","基隆"),("H","花莲"),("O","冲绳")]:
                add(key,PAC,"armor"+suffix,code=key+"-"+suffix,target=target)
        for ship,zone,wave in [("US-LHA6",PAC,"america"),("US-LHD1",JP,"wasp")]+[(k,JP,"fleet") for k in FLEETS]:
            buy=wave=="fleet"
            add(ship,zone,wave,buy=buy,places=SEA[1:] if buy else ())
            for key in family(ts[ship]["airWingId"]):
                add(key,zone,"deck" if buy else wave,buy=buy,carrier=ship)
        for key in family("US-TF71")+["US-U3AUX"]:
            add(key,JP,"fleet",buy=True,places=SEA[1:])
        for key in family("US-TF72"):
            add(key,JP,"fleet",buy=True,places=(GUAM,))
    for key in family("CN-AF-N"):
        add(key,"浙江","northernAir",buy=True)
    add("CN-LHA76-UCAV","东沙群岛","deck",carrier="CN-LHD76",buy=True)
    def accompany(g,parent,last):
        g["ai"]["targets"]=[dict(kind="follow",ref=f"d0-US-{parent}-B{i}") for i in (1,2,3)]
        g["ai"]["targets"].append(dict(kind="zone",ref=ids[last]))
    for key in ("US-AB101-ART","US-AB101-LOG"):
        g=add(key,PAC,"assaultConvoy")
        g["ap"]=0
        accompany(g,"AB101","台北")
    cab=add("US-AB82-CAB","关岛","airborneCab",buy=True,places=("冲绳",))
    accompany(cab,"AB82","西表·石垣")
    for key in family("US-ID4"):
        add(key,PAC,"mechanized7",buy=True,places=(GUAM,))
    for key in ("US-SOFA-SFG1","US-AF-STRIKE"):
        add(key,"冲绳","taipeiSupport")

    # Delete only the unused roster entries from the preceding inventory.
    # Keep tactical cards, general-purpose editor presets and all active pawns.
    retired={"US-SOFF-1","US-SOFF-353","US-SOFF-1-DET","US-SOFF-353-DET",
             "US-RS33-DET","US-ARS909","US-AW22","US-AW92","CN-AF-TK",
             "TW-GD3","TW-GD4","TW-GD5","TW-D7-INF"}
    assert retired <= ts.keys() and retired.isdisjoint(g["origin"] for g in gs.values())
    for parent in ("US-SOFF","TW-D6","TW-D7"):
        assert ts[parent]["virtual"] and set(family(parent)) <= retired
        retired.add(parent)
    p["formationTemplates"]=[t for t in p["formationTemplates"] if t["id"] not in retired]
    airports={s["zone"] for s in p["sites"] if s["kind"]=="airport"}
    for o in p["shop"]:
        g=gs[o["group"]]
        if g.get("wave")=="fleet":g["extraProducer"]="d0-US-CVN79"
        if g["category"]!="air" or g.get("carrier") or g["role"]=="空运":continue
        if any(i["unit"].startswith(("H-6","B-52","B-2A","B-1B")) for i in g["units"]):continue
        for n in MAINLAND if g["side"]=="red" else HOME:
            if ids[n] in airports and ids[n] not in o["zones"]:o["zones"].append(ids[n])
    p["fixedNodes"]=2
    day0.regroup(p)
    assert not mixed(p,kind)
    return check(timeline(fallbacks(p)))


def migrate():
    import campaign_catalog,day0_models,taipei
    from campaign_editor import SAVE,save,revision,atomic
    rev=revision(SAVE)
    raw=SAVE.read_bytes()
    a=ub.Edat(ub.TARGET/ub.TIER/"NDF_Win.dat")
    graph=ub.editor(a.get(taipei.GFX)).template
    print("Mixed before:",mixed(json.loads(raw),flight_types(graph)))
    p=revise(json.loads(raw),graph)
    cards=campaign_catalog.cards(graph,ub.Edat(ub.TARGET/ub.TIER/"ZZ_Win.dat"))
    day0_models.assign(p,cards,day0.OUT)
    assert revise(deepcopy(p),graph)==p
    day0.report(p)
    print(Counter(g.get("wave") for g in p["groups"]))
    atomic(day0.OUT/("before-fixed-"+rev+".json"),raw)
    save(SAVE,p,rev)


if __name__=="__main__":
    migrate()
