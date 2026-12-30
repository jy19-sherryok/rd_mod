"""Compile editor starts into CampDyn_UB without replacing shared unit data."""

import taipei as tp
from business import edit, editor, emit, integer
from korea_guide import imports
from project import template
from landing_trial import TRIALS
import swim_trial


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


def custom(g):
    return g["category"] == "swim" or g["transport"]["mode"] == "dual"


def starts(plan):
    """Reserve explicit template instances before assigning free compatible slots."""
    slots = {g["template"]: g for g in template()["groups"]}
    inherited = set(slots)
    active = [g for g in plan["groups"] if g["arrival"] == "start"]
    reserved = {g["template"] for g in active}
    for g in active:
        if g["id"] in TRIALS:
            slot, _, _, category, *_ = TRIALS[g["id"]]
            if g["template"] != slot or g["side"] != "red" or g["category"] != category or not g["units"]:
                raise ValueError("试验棋子需要保留原始槽位、阵营、类型和非空库存")
            yield int(slot), g
            continue
        if custom(g):
            if not g["units"] and g["template"] not in inherited:
                raise ValueError(g["name"] + " 需要单位清单或已有开局库存")
            yield None, g  # allocate a private instance, never consume a shop or another start
            continue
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


def red_swim_cover(g):
    # HEXBASE_CHI has a baked red rim. Leave the native, team-selected
    # pedestal visible on blue pawns until a blue cover is available.
    return g["category"] == "swim" and g["side"] == "red"


def appearance(b, module, graph, model, external, hexagon=False, support_scale=1., body_scale=1.,
               existing_exports=None):
    """Reuse the installed mesh, keeping the campaign base, selectors and effects."""
    i = model["id"]
    if model["kind"] == "unit":
        i = dict(graph.read(i)[0]["Modules"])["ApparenceModel"]["ref"]
        for field in ("Depiction", "DepictionTemplate", "DepictionAlternatives", "MeshDescriptor"):
            obj = graph.read(i)[0][field]
            i = (obj[0] if isinstance(obj, list) else obj)["ref"]
    if graph.cls(i) != "TResourceMultiMaterialMesh":
        raise ValueError(f'找不到棋子外形 {model["name"]}')
    # A native strategic mesh already has a public name. A second export
    # for the same object breaks the game's reference resolution at load.
    alias = (existing_exports or {}).get(i) or tp.mesh_alias(graph.read(i)[0]["FileName"])
    mesh = b.encode(external(alias))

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
    original = sub
    sub = tp.copy(b, sub, Depiction=tp.ref(b, body),
                  Scale=b.encode((5,read(original)["Scale"] * body_scale / support_scale)))
    subs = [sub] + [c["ref"] for c in children[1:]]
    if hexagon:
        foot = b.encode(external(tp.mesh_alias(swim_trial.HEX)))
        models = [tp.copy(b, obj["ref"], MeshDescriptor=foot) for obj in alternatives]
        support = tp.copy(b, read(original)["Depiction"]["ref"],
                          DepictionAlternatives=integer(17, len(models)) + b"".join(tp.ref(b, n) for n in models))
        subs.append(tp.copy(b, original, Depiction=tp.ref(b, support)))
    base = tp.copy(b, base, SubDepictions=integer(17, len(subs)) + b"".join(tp.ref(b, n) for n in subs))
    carrier = tp.copy(b, carrier, DepictionTemplate=tp.ref(b, base))
    return tp.copy(b, module, Depiction=tp.ref(b, carrier),
                   Scale=b.encode((5,read(module)["Scale"] * support_scale)))


def apply_groups(files, plan, sectors):
    if plan.get("day0"):
        import day0_build
        return day0_build.build(files, plan, sectors)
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
    def configure(pawn, g, token, deck):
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

        desc = {k: integer(29) + token for k in ("BattleGroupName", "BattleGroupShortName", "TitleHint")}
        if g["units"]:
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
        if g.get("appearance") and pawn not in (1849, 4249):
            replace("ApparenceModel", appearance(b, modules["ApparenceModel"], graph, g["appearance"], external))

    extra_imports, extra_exports = {}, {}
    for i, g in starts(plan):
        private = i is None
        if private:
            i = int(g["template"]) if g["template"] in ("95", "152") else (152 if g["side"] == "red" else 95)
        instance = a.template.read(i)[0]
        params = instance["InitialisationParameters"]["ref"]
        if private:
            new_params = tp.copy(a, 271, DepartureZone=tp.string(a, sectors[g["zone"]]))
        elif g["id"] in TRIALS:
            # These spare instances used to be shop offers. Use ordinary starting parameters.
            assert a.template.cls(params) == a.template.cls(271)
            a.objects[params] = edit(a, 271, {"DepartureZone": tp.string(a, sectors[g["zone"]])})
        else:
            a.objects[params] = edit(a, params, {"DepartureZone": tp.string(a, sectors[g["zone"]])})
        pawn = descriptors[instances[instance["Descriptor"]["import"]]]
        token = tp.token("group/" + g["id"])
        deck = unit_deck(b, g["units"], token, unit_ref) if g["units"] else None
        name = ENGLISH.get(g["name"], g["name"])
        if g["id"] in TRIALS:
            name = TRIALS[g["id"]][2]
        names[token] = (name, g["name"])
        if custom(g):
            source = dict(b.template.read(pawn)[0]["Modules"])
            if deck is None:
                inherited = b.template.read(source["BattleGroupUnitList"]["ref"])[0]["Deck"]
                deck = inherited.get("ref", inherited)
            model = g.get("appearance")
            if g["category"] == "swim" and not model:
                model = dict(kind="unit", id=138835, name="ZBD-05")
            platform = (appearance(b, 2023, graph, model, external, hexagon=red_swim_cover(g))
                        if model else 2325 if g["category"] == "helicopter" else source["ApparenceModel"]["ref"])
            countries = {graph.read(u["unitId"])[0]["MotherCountry"] for u in g["units"]}
            country = countries.pop() if len(countries) == 1 else b.template.read(source["TypeUnit"]["ref"])[0]["MotherCountry"]
            extra_exports.update(swim_trial.compile_swimmer(b, g, token, deck, platform, country))
            slot = max(instances) + 1 + len(extra_imports)
            extra_imports[swim_trial.key_for(g)] = slot
            new = a.encode((9, {"import": slot}))
            if private:
                i = tp.copy(a, i, Descriptor=new, InitialisationParameters=tp.ref(a, new_params))
            else:
                a.objects[i] = edit(a, i, {"Descriptor": new})
        else:
            configure(pawn, g, token, deck)
        sides[g["side"]].append(i)

    start = integer(18, 2)
    for side, ids in enumerate(sides.values()):
        start += integer(2, side, 17, len(ids)) + b"".join(tp.ref(a, i) for i in ids)
    a.objects[92] = edit(a, 92, {"StartingBattleGroupDescriptorList": start})
    files[alt] = emit(a)
    files[script] = tp.symbols(emit(b), "IMPR", additions=added)
    if extra_exports:
        files[alt] = tp.symbols(files[alt], "IMPR", additions=extra_imports)
        files[script] = tp.symbols(files[script], "EXPR", additions=extra_exports)
    files[tp.GFX] = tp.pawn_exports(files[tp.GFX], files[script])
    return names
