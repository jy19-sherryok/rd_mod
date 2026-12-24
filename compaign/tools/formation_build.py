"""Compile editor starts into CampDyn_UB without replacing shared unit data."""

import taipei as tp
from business import edit, editor, emit, integer
from korea_guide import imports
from project import template


STATS = {
    "BattleGroupVision": {
        "visionRange": ("VisionRange", 2),
        "defaultVisibilityLevel": ("DefaultVisibilityLevel", 2),
    },
    "DynamicCampaignPawnModule": {
        "ap": ("InitialActionPoints", 3), "maxAP": ("MaxActionPoints", 3),
        "health": ("InitialHealthPoints", 3), "maxHealth": ("MaxHealthPoints", 3),
    },
    "BattleGroupBattle": {
        "morale": ("MoralInitial", 2), "maxMorale": ("MoralMax", 2),
        "cohesion": ("BaseCohesion", 3), "maxCohesion": ("CohesionMax", 3),
        "minUnitPoints": ("MinimalUnitPointsForDestruction", 3),
        "canSurviveWithoutUC": ("CanSurviveWithoutUC", 0),
    },
    "BattleGroupOrderable": {"moveCost": ("APCostMove", 3), "restCost": ("APCostRestOrSupply", 3)},
}

ENGLISH = {
    "金门守备大队": "Kinmen Garrison",
    "夏威夷战略轰炸机队": "Hawaii Strategic Bombers",
    "关岛 · 美军空运编制": "Guam Airlift",
    "红方测试编制": "Red Test Group",
    "蓝方测试编制": "Blue Test Group",
    "夏威夷 · 美军航空队": "Hawaii Air Group",
}


def starts(plan):
    """Reserve explicit template instances before assigning free compatible slots."""
    slots = {g["template"]: g for g in template()["groups"]}
    active = [g for g in plan["groups"] if g["arrival"] == "start"]
    reserved = {g["template"] for g in active}
    for g in active:
        key = g["template"] or next((
            k for k, s in slots.items() if k not in reserved
            and (s["side"], s["category"]) == (g["side"], g["category"])
        ), None)
        if key not in slots or slots[key]["category"] != g["category"]:
            raise ValueError(f'{g["name"]} 没有兼容的独立开局编制位置')
        if not g["template"] and not g["units"]:
            raise ValueError(f'{g["name"]} 尚未指定单位或原版模板')
        slots.pop(key)
        yield int(key), g


def unit_deck(b, units, token, unit_ref):
    """Each unit/transport pair has five experience bins, including zeroes."""
    b.ensure_class("TLimitationPerUnit", ["Descriptor", "Transporter", "NbUnitByLevel"])
    b.ensure_class("TWargameNationDeck", ["BGTitleToken", "DescriptionToken", "UnitLimitations"])
    counts = {}
    for u in units:
        key = u.get("unitId"), u.get("transportId")
        counts.setdefault(key, [0] * 5)[u["level"]] += u["count"]
    cards = []
    for (uid, tid), levels in counts.items():
        fields = {"Descriptor": unit_ref(uid)}
        if tid:
            fields["Transporter"] = unit_ref(tid)
        fields["NbUnitByLevel"] = (17, [(2, n) for n in levels])
        i = b.add("TLimitationPerUnit", fields)
        cards.append(b.ref(i, "TLimitationPerUnit"))
    deck = b.add("TWargameNationDeck", {
        "BGTitleToken": (29, token), "DescriptionToken": (29, token), "UnitLimitations": (17, cards)
    })
    b.topos.append(deck)
    return deck


def appearance(b, module, graph, model, external):
    """Reuse the installed mesh, keeping the campaign base, selectors and effects."""
    i = model["id"]
    if model["kind"] == "unit":
        i = dict(graph.read(i)[0]["Modules"])["ApparenceModel"]["ref"]
        for field in ("Depiction", "DepictionTemplate", "DepictionAlternatives", "MeshDescriptor"):
            obj = graph.read(i)[0][field]
            i = (obj[0] if isinstance(obj, list) else obj)["ref"]
    if graph.cls(i) != "TResourceMultiMaterialMesh":
        raise ValueError(f'找不到棋子外形 {model["name"]}')
    mesh = b.encode(external(tp.mesh_alias(graph.read(i)[0]["FileName"])))

    def read(n):
        return b.template.read(n)[0]

    carrier = read(module)["Depiction"]["ref"]
    base = read(carrier)["DepictionTemplate"]["ref"]
    children = read(base)["SubDepictions"]
    sub = children[0]["ref"]
    body = read(sub)["Depiction"]["ref"]
    alternatives = read(body)["DepictionAlternatives"]
    meshes = [tp.copy(b, obj["ref"], MeshDescriptor=mesh) for obj in alternatives]
    body = tp.copy(b, body, DepictionAlternatives=integer(17, len(meshes)) + b"".join(tp.ref(b, n) for n in meshes))
    sub = tp.copy(b, sub, Depiction=tp.ref(b, body))
    subs = [sub] + [c["ref"] for c in children[1:]]
    base = tp.copy(b, base, SubDepictions=integer(17, len(subs)) + b"".join(tp.ref(b, n) for n in subs))
    carrier = tp.copy(b, carrier, DepictionTemplate=tp.ref(b, base))
    return tp.copy(b, module, Depiction=tp.ref(b, carrier))


def apply_groups(files, plan, sectors):
    script = next(k for k in files if k.endswith(r"\ndfscripting.ndfbin"))
    alt = next(k for k in files if k.endswith(r"\ndfscriptingforalternative1.ndfbin"))
    b, a = editor(files[script]), editor(files[alt])
    graph = editor(files[tp.GFX]).template
    exports = {i: name for name, i in tp.symbols(files[tp.GFX], "EXPR").items()}
    available = tp.symbols(files[script], "IMPR")
    first = max(imports(b.template)) + 1
    added = {}

    def unit_ref(i):
        if i not in exports:
            raise ValueError(f"单位 #{i} 没有可用的游戏引用，请从目录选取单位")
        return external(exports[i])

    def external(name):
        if name not in available:
            added.setdefault(name, first + len(added))
        return 9, {"import": available.get(name, added.get(name))}

    instances = imports(a.template)
    descriptors = {b.template.read(i)[0].get("_ShortDatabaseName"): i
                   for i in range(len(b.objects)) if b.template.cls(i) == "TModularUnitDescriptor"}
    names = {}
    sides = {"blue": [], "red": []}
    for i, g in starts(plan):
        instance = a.template.read(i)[0]
        params = instance["InitialisationParameters"]["ref"]
        a.objects[params] = edit(a, params, {"DepartureZone": tp.string(a, sectors[g["zone"]])})
        sides[g["side"]].append(i)
        pawn = descriptors[instances[instance["Descriptor"]["import"]]]
        modules = {k: v["ref"] for k, v in b.template.read(pawn)[0]["Modules"]}

        def replace(key, new):
            old = tp.ref(b, modules[key])
            if b.objects[pawn].count(old) != 1:
                raise ValueError(f"无法单独替换 {key}")
            b.objects[pawn] = b.objects[pawn].replace(old, tp.ref(b, new))

        for key, stats in STATS.items():
            src = modules[key]
            values = b.template.read(src)[0]
            fields, extra = {}, b""
            for name, (prop, kind) in stats.items():
                if g.get(name) is None or values.get(prop, 0) == g[name]:
                    continue
                encoded = b.encode((kind, g[name]))
                if prop in values:
                    fields[prop] = encoded
                else:
                    extra += integer(b.props[b.template.cls(src), prop]) + encoded
            if fields or extra:
                new = tp.copy(b, src, **fields)
                b.objects[new] += extra
                replace(key, new)

        token = tp.token("group/" + g["id"])
        names[token] = (ENGLISH.get(g["name"], g["name"]), g["name"])
        desc = {k: integer(29) + token for k in ("BattleGroupName", "BattleGroupShortName", "TitleHint")}
        if g["units"]:
            deck = unit_deck(b, g["units"], token, unit_ref)
            replace("BattleGroupUnitList", tp.copy(b, modules["BattleGroupUnitList"], Deck=tp.ref(b, deck)))
            countries = {graph.read(u["unitId"])[0]["MotherCountry"] for u in g["units"]}
            if len(countries) == 1:
                country = countries.pop()
                flags = [graph.read(u["unitId"])[0].get("TextureMotherCountryForInterface", {}) for u in g["units"]]
                tw = country == "SA" and all("ref" in f and graph.read(f["ref"])[0]["FileName"].upper().endswith(
                    "/ROC_FLAG.PNG") for f in flags)
                desc["MotherCountry"] = tp.string(b, "ROC" if tw else country)
                if tw:
                    flag = tp.copy(b, 25, FileName=tp.string(b, tp.FLAGS["Normal"], 28))
                    desc["TextureEscutcheon"] = tp.ref(b, flag)
                replace("TypeUnit", tp.copy(b, modules["TypeUnit"], MotherCountry=tp.string(b, country)))
        replace("BattleGroup", tp.copy(b, modules["BattleGroup"], **desc))
        if g.get("appearance"):
            replace("ApparenceModel", appearance(b, modules["ApparenceModel"], graph, g["appearance"], external))

    start = integer(18, 2)
    for side, ids in enumerate(sides.values()):
        start += integer(2, side, 17, len(ids)) + b"".join(tp.ref(a, i) for i in ids)
    a.objects[92] = edit(a, 92, {"StartingBattleGroupDescriptorList": start})
    files[alt] = emit(a)
    files[script] = tp.symbols(emit(b), "IMPR", additions=added)
    files[tp.GFX] = tp.pawn_exports(files[tp.GFX], files[script])
    return names
