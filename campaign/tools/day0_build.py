"""Day 0 private battlegroups, native producer links and stock controller types."""
from collections import defaultdict
from uuid import uuid5, NAMESPACE_URL
import taipei as tp
import business as ub
from formation_build import unit_deck, appearance, red_swim_cover, STATS
from korea_guide import imports
from swim_trial import identity
from day0 import MENU_LIMIT, MENU_NAMES
from day0_models import relative_scale

ROLES = dict(装甲="Armor", 滨海="Marines", 补给="Supply", 轻步="Light Infantry", 海巡="Patrol",
    空运="Airlift", 电子战="EW", 勤务="Support", 岸防="Coastal", 加油="Tanker", 机步="Mechanized", 摩步="Motorized",
    侦察="Recon", 船团="Landing Group", 战机="Fighter", 察打="UAV", 预警="AEW", 陆航="Aviation",
    火力="Artillery", 后备="Reserve", 防空="Air Defense", 空侦="ISR", 轰炸="Bomber", 两栖="Amphibious",
    空降="Airborne", 反潜="ASW", 舰艇="Fleet", 空突="Air Assault", 特战="Special Forces", 守备="Garrison")
NAMES = {"CN-GA74":"74th Group Army","CN-NAV2":"North Sea Fleet","CN-NAV3":"South Sea Fleet",
         "JP-OKI-INF":"Okinawa Infantry Group","JP-OKI-ARM":"Okinawa Armor Group",
         "JP-OKI-AD":"Okinawa Coastal & AD",
         "CN-NAS3":"3rd Naval Air","CN-AF-S":"Southern Air","CN-CV3":"Type 004","CN-LHD76":"Type 076",
         "US-CVN79":"USS Gerald R. Ford","US-RS33":"USAF PJ Rescue","US-SBCT-REC":"Stryker Cavalry Squadron","CN-CV0":"Liaoning", "CN-CV1":"Shandong", "CN-CV2":"Fujian", "CN-LHD75":"Type 075",
         "CN-AF":"Air Force", "CN-AF-E":"Eastern Air", "CN-AF-B":"Long Range",
         "CN-AF26D":"26th Air Div.", "CN-NAV1":"East Sea Fleet", "CN-NAS1":"1st Naval Air",
         "US-CSG5":"USS George Washington", "US-TF73":"Task Force 73",
         "US-CSG-N":"USS Ronald Reagan CSG", "US-N-CAP":"Reagan Fighter Sqn",
         "US-N-STR":"Reagan Strike Sqn", "US-N-VAQ":"Reagan Electronic Attack",
         "US-N-VAW":"Reagan AEW Sqn", "US-N-HSM":"Reagan Maritime Strike",
         "US-MD3-MLR3":"3d MLR", "US-MD3-MLR12":"12th MLR", "US-MD3-MR4":"4th Marines",
         "US-MD3-RECON":"3d Recon Bn", "US-MD3-FIRE":"3d MarDiv Artillery",
         "US-MD3-SUP":"3d MarDiv Support & AD", "US-MD3-LIFT":"3d MarDiv Landing Group",
         "US-AD1-B1":"1AD - 1st Armored BCT", "US-AD1-LOG":"1AD - Sustainment",
         "CN-NAV1-ISR":"East Sea - ELINT", "CN-AX2":"2nd Auxiliary Group",
         "CN-AF-SEAD":"Air Suppression", "CN-AF-EW":"EW Support", "CN-NAS1-MP":"1st Naval Patrol",
         "CN-NAS1-H":"1st Naval ASW", "CN-NA14":"14th Naval Aviation"}
SITE = {"airport":388, "port":2244, "seaAirport":719, "navalRefit":2601}


def menu_source(division):
    # Every component of a command must use the same service tab, including helicopters.
    if division.startswith(("CN-AF","US-AF","US-TF72","空军应急")):
        return 57
    if division.startswith(("CN-NAV", "CN-NAS", "CN-CV", "CN-LHD","US-CSG","US-DD","US-TF71","US-U3","海军应急")):
        return 2332
    return 1162


def label(g):
    key = g["origin"]
    if g.get("wave")=="mobilizeTW":
        return "Reserve Garrison "+g["id"][-2:]
    if key in NAMES:
        return NAMES[key]
    short = g["id"].removeprefix("d0-").split("-",1)[-1]
    if key in ("CN-U1","CN-U2","CN-U3","CN-U4"):
        short = short.replace(key[3:], {"CN-U1":"WZ-8","CN-U2":"WZ-7","CN-U3":"GJ-2","CN-U4":"GJ-11"}[key])
    return short + " " + ROLES[g["role"]]


def symbol(g):
    return "UB_D0_" + g["id"].replace("-","_")


def entry(g):
    if g.get("embarked"): return symbol(g)+"_Ship"
    return symbol(g) + ("_Air" if g.get("day0Airlift") else "")


def airlift(g):
    """The strategic aircraft is independent of the mixed tactical aircraft deck."""
    heavy = g["origin"] in ("US-AB82-B1","US-AB82-B2","US-AB82-B3")
    plane = "C-5M" if heavy else "C-17A" if g["nation"]=="US" else "Y-20"
    points = 9 if heavy else 7
    return dict(model=plane, ap=points, maxAP=points, moveCost=2)


def form_stats(g,suffix):
    return dict(g,**airlift(g)) if suffix in ("_Air","_Rapid") else g


def register_targets(member):
    """Give the save writer a stable path for every strategic order."""
    edit = ub.editor(member)
    a = edit.template
    mgr = a.read(92)[0]
    names = imports(a)
    additions = {}
    for category in ("Starting", "Purchasable"):
        for _, items in mgr[category+"BattleGroupDescriptorList"]:
            for link in items:
                item = a.read(link["ref"])[0]
                pawn = names[item["Descriptor"]["import"]]
                params = a.read(item["InitialisationParameters"]["ref"])[0]
                for i, order in enumerate(params.get("ObjectivesList", [])):
                    for j, target in enumerate(order):
                        ref = target["ref"]
                        assert a.cls(ref) == "TBattleGroupTargetDescriptor"
                        additions[f"obj_{pawn}_{i}_{j}"] = ref
    # A shared initialisation block (rapid air variant) gets only one export.
    unique = {ref: name for name, ref in reversed(list(additions.items()))}
    assert not set(unique).intersection(edit.topos)
    edit.topos.extend(sorted(unique))
    return tp.symbols(ub.emit(edit), "EXPR", additions={name: ref for ref, name in unique.items()})


def deck_tag(g):
    return tp.DECK_TAG + symbol(g)


def wing_assignment(b, kind, tag):
    """Keep the saved controller slot, but give rotorcraft no valid home."""
    if kind == "air":
        return dict(PawnAssignmentType=b.encode((17, [tag])))
    assert kind == "helicopter"
    # 131545: C32070 queues assignment on spawn. C2B787 also handles an
    # explicitly empty tag set, returning the invalid home ID at C2B92E.
    # Old saves carry the actual home separately (fleet_adapter.inl).
    return dict(AssignmentOrderActive=b.encode((0, False)),
                AutoAssignmentOnSpawn=b.encode((0, False)),
                PawnAssignmentType=b.encode((17, [])),
                AutoReturnToAssignmentCondition=ub.integer(2, 0))


def pawn_guid(g,suffix=""):
    name = symbol(g)
    if suffix not in ("_Air","_Rapid") and g["transport"]["mode"]=="sea":
        return identity(name,"sea","sea" if suffix else "")
    return uuid5(NAMESPACE_URL,name+suffix).bytes_le


def counter_keys(plan, sectors=None):
    from counter_grid import generate
    generate(plan, pawn_guid, ub.WORK/"day0_grid.inc",sectors)


def producer_sites(p):
    sites = defaultdict(dict)
    for site in p["sites"]:
        sites[site["zone"]][site["kind"]] = site
    for offer in p["shop"]:
        for z in offer["zones"]:
            prefer = ("port","navalRefit","airport","seaAirport") if offer["category"] in ("fleet","swim") else (
                "airport","seaAirport","navalRefit","port")
            site = next(sites[z][k] for k in prefer if k in sites[z])
            yield site, offer["group"]


def site_key(site):
    return "UB_D0_Site_" + site["id"].replace("-","_")


def port_model(g):
    zubr = any(r.get("count", 0) and (
        r["unitId"] in (170517, 170521) or r.get("transportId") in (170517, 170521)
        or "ZUBR" in r["unit"].upper()) for r in g["units"])
    return dict(kind="unit", id=170521 if zubr else 170345, name="ZUBR" if zubr else "TYPE 726")


def model(g):
    kind, role = g["category"], g["role"]
    east = g["side"] == "red"
    if kind == "fleet":
        return {"CN-CV0":1823,"CN-CV1":1823,"CN-CV2":1823,"CN-LHD75":2295,
                "US-CSG5":1770}.get(g["origin"],4095)
    if kind in ("air","transportPlane"):
        if role == "空运": return 4250
        if role == "轰炸": return 44 if east else 64
        if role in ("电子战","预警","海巡","空侦"): return 573
        return 2377 if east else 77
    if kind == "helicopter":
        return (2356 if east else 535) if role in ("反潜","补给","空突") else (2325 if east else 524)
    return {"装甲":1208 if east else 1240,"防空":1188 if east else 421,
            "火力":1219 if east else 3077,"侦察":1262,"特战":125,
            "补给":2066,"勤务":2066,"机步":1166 if east else 1251}.get(role,2023 if east else 1251)


def build(files, p, sectors):
    script, alt = [next(k for k in files if k.endswith(s)) for s in
                   (r"\ndfscripting.ndfbin",r"\ndfscriptingforalternative1.ndfbin")]
    b, a = ub.editor(files[script]), ub.editor(files[alt])
    graph = ub.editor(files[tp.GFX]).template
    gfx = {v:k for k,v in tp.symbols(files[tp.GFX],"EXPR").items()}
    known = tp.symbols(files[script],"IMPR")
    first = max(imports(b.template))+1
    available, exports, new, names = {}, {}, {}, {}
    def external(name):
        if name in known:
            return 9, {"import":known[name]}
        return 9, {"import":available.setdefault(name,first+len(available))}
    def read(i):
        return b.template.read(i)[0]
    def clone(i, **fields):
        changes, missing = {}, b""
        for k,v in fields.items():
            if k in read(i):
                changes[k] = v
            else:
                missing += ub.integer(b.props[b.template.cls(i), k]) + v
        j = tp.copy(b,i,**changes)
        b.objects[j] += missing
        return j
    def mods(i):
        return {k:v["ref"] for k,v in read(i)["Modules"]}
    def save_pawn(name, i, modules, guid):
        # Reserve handles first so converted pairs and ship/air links can point forward.
        fields = dict(DescriptorId=(26,guid), WorldIndex=(3,5), _ShortDatabaseName=b.string(name),
                      ClassNameForDebug=b.string("Pawn_"+name), Modules=(17,[
                          (34,[b.string(k),b.ref(v,b.classes[ub.u32(b.objects[v],0)])]) for k,v in modules.items()]))
        b.add("TModularUnitDescriptor",fields)
        b.objects[i] = b.objects.pop()
    def reserve(name):
        assert name not in exports
        exports[name] = len(b.objects)
        b.topos.append(len(b.objects))
        b.objects.append(b"")
    def pawn_list(ids):
        variants=[v for k in ids for v in ([entry(groups[k]),symbol(groups[k])+"_Rapid"]
                 if groups[k].get("rapidAir") else [entry(groups[k])])]
        return b.encode((17,[b.ref(exports[v],"TModularUnitDescriptor") for v in variants]))
    def ref(name):
        return b.encode(b.ref(exports[name],"TModularUnitDescriptor"))
    groups = {g["id"]:g for g in p["groups"]}
    offers = {o["group"]:o for o in p["shop"]}
    templates = {t["id"]:t for t in p["formationTemplates"]}
    children = defaultdict(list)
    producers = defaultdict(list)
    carriers = {g["carrier"] for g in groups.values() if g.get("carrier")}
    for site,gid in producer_sites(p):
        producers[site["id"]].append(gid)
    for g in groups.values():
        reserve(symbol(g))
        if g["transport"]["mode"] == "sea":
            reserve(symbol(g)+"_Ship")
        if g.get("day0Airlift"):
            reserve(symbol(g)+"_Air")
        if g.get("rapidAir"): reserve(symbol(g)+"_Rapid")
        if g.get("carrier"):
            children[g["carrier"]].append(g["id"])
        if g.get("extraProducer"):
            children[g["extraProducer"]].append(g["id"])
        if g.get("strategicHull"):
            convoy = templates[g["origin"]].get("convoyId")
            if convoy:
                linked = [t for t in groups.values() if t["origin"]==convoy]
                children[g["id"]].extend(t["id"] for t in linked)
                if linked and g["side"]=="red":
                    parent=templates[convoy].get("parentId")
                    children[g["id"]].extend(t["id"] for t in groups.values() if t["id"] in offers
                        and templates[t["origin"]].get("parentId")==parent
                        and t["category"] in ("swim","helicopter","amphibious") and t not in linked)
    # Strip the original map's offers, including foreign producers at unchanged facilities.
    for src in set(SITE.values()) | {1700,405,475}:
        i = mods(src)["DynamicCampaignProducerModule"]
        if "ProductiblePawnList" in read(i):
            b.objects[i] = ub.edit(b,i,{"ProductiblePawnList":ub.integer(17,0)})
    for site in p["sites"]:
        if site["id"] not in producers:
            continue
        name = site_key(site)
        reserve(name)
        m = mods(SITE[site["kind"]])
        m["DynamicCampaignProducerModule"] = clone(15,ProductiblePawnList=pawn_list(producers[site["id"]]))
        save_pawn(name,exports[name],m,uuid5(NAMESPACE_URL,name).bytes_le)
    tw = tp.copy(b,25,FileName=tp.string(b,tp.FLAGS["Normal"],28))
    for gid,g in groups.items():
        name = symbol(g)
        token = tp.token("group/"+gid)
        names[token] = (label(g),g["name"])
        deck = unit_deck(b,g["units"],token,lambda uid:external(gfx[uid]))
        kind = g["category"]
        side = g["nation"]
        offer = offers.get(gid)
        if offer:
            division = offer["division"]
            word = tp.token("division/"+division)
            names[word] = (MENU_NAMES.get(division,NAMES.get(division,division)),
                           templates.get(division,{}).get("name",division))
            fields = dict(Price=ub.integer(3,offer["price"]),DivisionName=ub.integer(29)+word,
                          DivisionNationality=tp.string(b,offer["country"]))
        else:
            fields = {}
        if children[gid]:
            fields["ProductiblePawnList"] = pawn_list(children[gid])
        producer = clone(menu_source(division) if offer else 72,**fields)
        src = {"air":28,"transportPlane":28,"helicopter":2312,
               "fleet":(1766 if side=="US" else 1820) if g.get("strategicHull") else 4094,
               "swim":1972}.get(kind,1972 if g["transport"]["mode"]=="sea" else 35)
        forms = [("",src)]
        if name+"_Ship" in exports: forms.append(("_Ship",1845))
        if name+"_Air" in exports: forms.append(("_Air",4249))
        if g.get("rapidAir"): forms.append(("_Rapid",4249))
        for suffix,source in forms:
            m = mods(source)
            if g.get("wave")=="mobilizeTW":
                # Remove only the private reserve pawn's upgrade link. The donor
                # and the wreck descriptor are shared with regular island troops.
                m.pop("TransformToCadavre",None)
            if kind == "swim":
                m.pop("DynamicCampaignTransformableModule")
                m["BattleGroupOrderable"] = 133
                m["BattleGroupMouvementHandler"] = clone(131, MovementType=b.encode((17,[(3,1),(3,2)])))
            elif "DynamicCampaignTransformableModule" in m:
                key = "DynamicCampaignTransformableModule"
                m[key] = clone(m[key], TransformationResult=ref(name if suffix else name+"_Ship"),
                               PreservePA=b.encode((0,True)))
            values = form_stats(g,suffix)
            for k,stats in STATS.items():
                m[k] = clone(m[k], **{prop:b.encode((typ,values[n])) for n,(prop,typ) in stats.items()
                                       if values.get(n) is not None})
            m["DynamicCampaignProducerModule"] = producer
            m["BattleGroupUnitList"] = clone(m["BattleGroupUnitList"],Deck=tp.ref(b,deck))
            desc = {k:ub.integer(29)+token for k in ("BattleGroupName","BattleGroupShortName","TitleHint","TexteHint")}
            if side=="TW":
                desc["TextureEscutcheon"] = tp.ref(b,tw)
            m["BattleGroup"] = clone(m["BattleGroup"],MotherCountry=tp.string(b,tp.display_country(side)),**desc)
            type_fields = dict(MotherCountry=tp.string(b,tp.type_country(side)))
            if gid in carriers:
                assert kind=="fleet" and not suffix
                # Keep the normal naval and carrier roles. Only this wing can
                # select this deck as its home, even at a shared sea airport.
                tags = [(9,t) for t in read(m["TypeUnit"])["TagSet"]]
                type_fields["TagSet"] = b.encode((17,tags+[external(deck_tag(g))]))
            if g.get("carrier"):
                home = groups[g["carrier"]]
                assert kind in ("air","helicopter") and not suffix and g["zone"]==home["zone"]
                # Leave the producer, appointment and module order intact. Only
                # fixed wings (including drones) use the carrier as a moving base.
                carrier_air = mods(1842)
                m["Assignment"] = clone(carrier_air["Assignment"],
                    **wing_assignment(b, kind, external(deck_tag(home))))
                if kind=="air":
                    m["DynamicCampaignAppointment"] = carrier_air["DynamicCampaignAppointment"]
                    m["TypeUnit"] = carrier_air["TypeUnit"]
            m["TypeUnit"] = clone(m["TypeUnit"],**type_fields)
            if not suffix and g["appearance"]:
                support = {"air":2377, "transportPlane":2377, "helicopter":2325, "fleet":4095}.get(kind,2023)
                m["ApparenceModel"] = appearance(
                    b,support,graph,g["appearance"],external,hexagon=red_swim_cover(g),
                    support_scale=1.55 if kind=="fleet" else 1.,
                    body_scale=relative_scale(kind,g["appearance"]["name"]),existing_exports=gfx)
            elif suffix=="_Ship" and side=="CHI":
                hull=port_model(g)
                m["ApparenceModel"] = appearance(b,m["ApparenceModel"],graph,hull,external,
                    body_scale=.67 if hull["id"]==170521 else 1.,existing_exports=gfx)
            elif suffix in ("_Air","_Rapid"):
                # The tactical C-5M is a C-17 mesh. Reuse the native strategic Galaxy.
                heavy=values["model"]=="C-5M"
                model_ref=(dict(kind="mesh",id=next(i for i,k in gfx.items() if k=="Modele_C5_Galaxy_CampagneDynamique"))
                           if heavy else dict(kind="unit",id=155955 if side=="US" else 135290))
                m["ApparenceModel"] = appearance(b,2377,graph,model_ref,external,
                    body_scale=1. if heavy else relative_scale("air","Y-20"),existing_exports=gfx)
            elif not suffix:
                m["ApparenceModel"] = model(g)
            save_pawn(name+suffix,exports[name+suffix],m,pawn_guid(g,suffix))
    lists = {k:[[],[]] for k in ("start","reserve")}
    start_import = max(imports(a.template))+1
    # Allocate targets before serialising any order, including forward references.
    for g in groups.values():
        new[entry(g)] = start_import+len(new)
        if g.get("rapidAir"):
            new[symbol(g)+"_Rapid"] = start_import+len(new)
    for gid,g in groups.items():
        key = entry(g)
        offer = offers.get(gid)
        fields = {"DepartureZone":a.string(sectors[g["zone"]])}
        if g["arrival"]=="reserve": fields["ProductionSlot"] = a.string(str(offer["slot"] if offer else 1))
        targets=[]
        for step in g["ai"]["targets"]:
            if step["kind"]=="zone":
                orders=[{"Zone":a.string(sectors[step["ref"]])}]
            else:
                leader=groups[step["ref"]]
                assert step["kind"]=="follow" and leader["side"]==g["side"]
                orders=[]
                # Like the stock transport target, point at the arriving form.
                # Also try the ground form when the leader has already landed.
                for target in dict.fromkeys([entry(leader),symbol(leader)]):
                    assert target in exports
                    link=new.setdefault(target,start_import+len(new))
                    orders.append({"BgToFollow":(9,{"import":link})})
            for order in orders:
                idx=a.add("TBattleGroupTargetDescriptor",order)
                targets.append(a.ref(idx,"TBattleGroupTargetDescriptor"))
        if targets:
            fields["ObjectivesList"]=(17,[(17,targets)])
            if g["ai"]["mode"] is not None: fields["ObjectivesListMode"]=(3,g["ai"]["mode"])
        params = a.add("TBattleGroupInitialisationParameters",fields)
        inst = a.add("TBattleGroupInstanceDescriptor",dict(Descriptor=(9,{"import":new[key]}),
                     InitialisationParameters=a.ref(params,"TBattleGroupInitialisationParameters")))
        lists[g["arrival"]][int(g["side"]=="red")].append(inst)
        if g.get("rapidAir"):
            key=symbol(g)+"_Rapid"
            lists["reserve"][1].append(a.add("TBattleGroupInstanceDescriptor",dict(
                Descriptor=(9,{"import":new[key]}),
                InitialisationParameters=a.ref(params,"TBattleGroupInitialisationParameters"))))
    def listing(key):
        return ub.integer(18,2)+b"".join(ub.integer(2,side,17,len(ids))+b"".join(tp.ref(a,i) for i in ids)
                                          for side,ids in enumerate(lists[key]))
    a.objects[92] = ub.edit(a,92,dict(StartingBattleGroupDescriptorList=listing("start"),
                                        PurchasableBattleGroupDescriptorList=listing("reserve")))
    files[alt] = register_targets(tp.symbols(ub.emit(a),"IMPR",additions=new))
    files[script] = tp.symbols(tp.symbols(ub.emit(b),"IMPR",additions=available),"EXPR",additions=exports)
    files[tp.GFX] = tp.pawn_exports(files[tp.GFX],files[script])
    verify(files,p,sectors)
    return names


def verify(files,p,sectors):
    from collections import Counter
    raw,alt = [next(v for k,v in files.items() if k.endswith(s)) for s in
               (r"\ndfscripting.ndfbin",r"\ndfscriptingforalternative1.ndfbin")]
    b,a = ub.editor(raw).template,ub.editor(alt).template
    ex, names, refs = tp.symbols(raw,"EXPR"), imports(a), imports(b)
    registered = set(ub.editor(alt).topos) & set(tp.symbols(alt,"EXPR").values())
    gfx = tp.symbols(files[tp.GFX],"EXPR")
    assert len(set(gfx.values()))==len(gfx), "Duplicate GFX exports"
    groups = {g["id"]:g for g in p["groups"]}
    mgr = a.read(92)[0]
    def read(i):
        return b.read(i)[0]
    def mod(i,k):
        return read(dict(read(i)["Modules"])[k]["ref"])
    for field,when in [("Starting","start"),("Purchasable","reserve")]:
        for side,items in mgr[field+"BattleGroupDescriptorList"]:
            expected = [g for g in groups.values() if g["arrival"]==when and g["side"]==("red" if side else "blue")]
            expanded=[(g,k) for g in expected for k in ([entry(g),symbol(g)+"_Rapid"] if g.get("rapidAir") else [entry(g)])]
            for link,(g,k) in zip(items,expanded,strict=True):
                item = a.read(link["ref"])[0]
                assert names[item["Descriptor"]["import"]]==k
                params = a.read(item["InitialisationParameters"]["ref"])[0]
                assert params["DepartureZone"]==sectors[g["zone"]]
                assert ("ProductionSlot" in params)==(when=="reserve")
                actual=[]
                for link_target in params.get("ObjectivesList",[[]])[0]:
                    assert link_target["ref"] in registered, ("Unsavable AI objective", k, link_target)
                    data=a.read(link_target["ref"])[0]
                    if "BgToFollow" in data:
                        actual.append(("follow",names[data["BgToFollow"]["import"]]))
                    else:
                        actual.append(("zone",data["Zone"]))
                orders=[]
                for step in g["ai"]["targets"]:
                    if step["kind"]=="zone":
                        orders.append(("zone",sectors[step["ref"]]))
                    else:
                        leader=groups[step["ref"]]
                        orders.append(("follow",entry(leader)))
                        if symbol(leader)!=entry(leader):
                            orders.append(("follow",symbol(leader)))
                assert actual==orders,(k,actual,orders)
                if k.endswith("_Rapid"):
                    assert mod(ex[k],"DynamicCampaignPawnModule")["InitialActionPoints"]==airlift(g)["maxAP"]
                    assert mod(ex[k],"DynamicCampaignTransformableModule")["TransformationResult"]["ref"]==ex[symbol(g)]
    ids = [read(i)["DescriptorId"] for k,i in ex.items() if k.startswith("UB_D0_")]
    assert len(set(ids))==len(ids)
    for g in groups.values():
        pawn = ex[entry(g)]
        if g["nation"] == "TW":
            for suffix in ("", "_Ship", "_Air", "_Rapid"):
                current = ex.get(symbol(g) + suffix)
                if current is None:
                    continue
                assert read(current)["DescriptorId"] == pawn_guid(g, suffix).hex()
                assert mod(current, "TypeUnit")["MotherCountry"] == tp.TW_HOST
                bg = mod(current, "BattleGroup")
                assert bg["MotherCountry"] == "ROC"
                assert read(bg["TextureEscutcheon"]["ref"])["FileName"] == tp.FLAGS["Normal"]
        if g.get("wave")=="mobilizeTW":
            assert "TransformToCadavre" not in dict(read(pawn)["Modules"])
        forms = ["","_Air"] if g.get("day0Airlift") else (["_Ship"] if g.get("embarked") else [""])
        if g.get("rapidAir"): forms.append("_Rapid")
        for suffix in forms:
            current=ex[symbol(g)+suffix]
            values=form_stats(g,suffix)
            for k,fields in STATS.items():
                data = mod(current,k)
                for attr,(prop,_) in fields.items():
                    if values.get(attr) is not None:
                        assert data[prop]==values[attr],(g["id"],suffix,attr)
            if suffix in ("_Air","_Rapid"):
                assignment=mod(current,"Assignment")
                assert assignment["AssignmentOrderActive"] and assignment["AutoAssignmentOnSpawn"]
                assert [refs[t["import"]] for t in assignment["PawnAssignmentType"]]==["UnitTag_Airport"]
                assert mod(current,"BattleGroupOrderable")["APCostAssignment"]==1
                assert mod(current,"BattleGroupMouvementHandler")["MovementType"]==[3]
                assert mod(current,"DynamicCampaignTransformableModule")["TransformationResult"]["ref"]==ex[symbol(g)]
        deck = mod(pawn,"BattleGroupUnitList")["Deck"]["ref"]
        expected,actual = Counter(),Counter()
        for row in g["units"]:
            expected[row["unitId"],row.get("transportId"),row["level"]] += row["count"]
        for card in read(deck)["UnitLimitations"]:
            x = read(card["ref"])
            uid = gfx[refs[x["Descriptor"]["import"]]]
            tid = gfx[refs[x["Transporter"]["import"]]] if "Transporter" in x else None
            for n,q in enumerate(x["NbUnitByLevel"]):
                if q: actual[uid,tid,n] += q
        assert expected==actual,g["id"]
        if g.get("embarked"):assert mod(pawn,"BattleGroupMouvementHandler")["MovementType"]==[2]
        if g["category"]=="swim":
            assert mod(pawn,"BattleGroupMouvementHandler")["MovementType"]==[1,2]
        base = ex[symbol(g)]
        if g["category"] in ("ground","amphibious"):
            assert mod(base,"BattleGroupMouvementHandler")["MovementType"]==[1]
        if g.get("carrier"):
            home = groups[g["carrier"]]
            home_id = ex[symbol(home)]
            assigned = mod(base,"Assignment")
            assert read(base)["DescriptorId"]==pawn_guid(g).hex()
            assert base in {v["ref"] for v in mod(home_id,"DynamicCampaignProducerModule")["ProductiblePawnList"]}
            assert deck_tag(home) in gfx
            tag, = [t for t in mod(home_id,"TypeUnit")["TagSet"] if refs[t["import"]]==deck_tag(home)]
            wing = g["category"]=="air"
            assert g["category"] in ("air","helicopter")
            assert assigned["AssignmentOrderActive"]==assigned["AutoAssignmentOnSpawn"]==wing
            assert assigned["AutoReturnToAssignmentCondition"]==(3 if wing else 0)
            assert assigned["PawnAssignmentType"]==([tag] if wing else [])
            if not wing:
                assert mod(base,"BattleGroupMouvementHandler")==mod(2312,"BattleGroupMouvementHandler")
                assert mod(base,"BattleGroupOrderable")["CanMove"]
            assert any(refs[v["import"]]=="UnitTag_Air_Carrier" for v in mod(base,"TypeUnit")["TagSet"])
            assert all(mod(n,"DynamicCampaignAppointment")["AppointmentMobile"] for n in (base,home_id))
        if g.get("day0Airlift"):
            assert mod(pawn,"BattleGroupMouvementHandler")["MovementType"]==[3]
            assert mod(pawn,"DynamicCampaignTransformableModule")["TransformationResult"]["ref"]==base
        if g["transport"]["mode"]=="sea":
            ship = ex[symbol(g)+"_Ship"]
            assert mod(ship,"BattleGroupMouvementHandler")["MovementType"]==[2]
            if g["nation"]=="CHI":
                model=mod(ship,"ApparenceModel")
                base_view=read(read(model["Depiction"]["ref"])["DepictionTemplate"]["ref"])
                sub=read(base_view["SubDepictions"][0]["ref"])
                views=read(sub["Depiction"]["ref"])["DepictionAlternatives"]
                meshes={gfx[refs[read(v["ref"])["MeshDescriptor"]["import"]]] for v in views}
                assert views and meshes=={170487 if port_model(g)["id"]==170521 else 170298}
            for src,dst in ((base,ship),(ship,base)):
                assert mod(src,"DynamicCampaignTransformableModule")["TransformationResult"]["ref"]==dst
                assert mod(src,"BattleGroupUnitList")["Deck"]["ref"]==deck
    links = defaultdict(set)
    for site,gid in producer_sites(p):
        links[site_key(site)].add(gid)
    menus = Counter()
    for o in p["shop"]:
        g = groups[o["group"]]
        producer = mod(ex[entry(g)],"DynamicCampaignProducerModule")
        assert producer["Price"]==o["price"]
        assert producer["DivisionNationality"]==o["country"]==g["nation"]
        assert producer["Category"]==read(menu_source(o["division"]))["Category"]
        assert producer["DivisionName"]==tp.token("division/"+o["division"]).hex()
        menus[producer["DivisionName"]] += 1
        if g.get("carrier"):
            links[symbol(groups[g["carrier"]])].add(g["id"])
        if g.get("extraProducer"):
            links[symbol(groups[g["extraProducer"]])].add(g["id"])
    templates = {t["id"]:t for t in p["formationTemplates"]}
    for home in groups.values():
        if not home.get("strategicHull"):continue
        convoy=templates[home["origin"]].get("convoyId")
        if not convoy:continue
        for o in p["shop"]:
            child=groups[o["group"]]
            if child["origin"]==convoy or (home["side"]=="red" and
                    templates[child["origin"]].get("parentId")==templates[convoy].get("parentId")
                    and child["category"] in ("helicopter","swim","amphibious")):
                links[symbol(home)].add(child["id"])
    pool = {ex[entry(groups[o["group"]])] for o in p["shop"]}
    assert len(pool)==len(p["shop"]) and max(menus.values(),default=0)<=MENU_LIMIT
    for key,items in links.items():
        present = mod(ex[key],"DynamicCampaignProducerModule")["ProductiblePawnList"]
        assert {v["ref"] for v in present}&pool=={ex[entry(groups[i])] for i in items},key
        assert all(ex[symbol(groups[i])+"_Rapid"] in {v["ref"] for v in present}
                   for i in items if groups[i].get("rapidAir"))
    print("Day 0 verified",len(groups),"groups",len(pool),"offers",len(links),"producers")
