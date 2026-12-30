"""Apply the UB escort allocation to editor rosters and audit compiled shared decks."""

from collections import Counter


PORT = {"CHI": (139426, "TYPE 056A", 2), "US": (156075, "LEGEND", 1)}
AMPHIBIOUS = {"CHI": (139389, "TYPE 054B", 2), "US": (151871, "LCS INDEPENDENCE", 1)}


def command_ships(graph, groups):
    """Check tactical hulls, not command vehicles, names or strategic pawn roles."""
    ids = {u["unitId"] for g in groups for u in g["units"] if u["count"]}
    ships = set()
    for uid in ids:
        data = graph.read(uid)[0]
        if data.get("UnitMovingType") != 9:
            continue
        modules = dict(data["Modules"])
        if "CommandManager" not in modules:
            continue
        flags = graph.read(modules["Flags"]["ref"])[0]
        if "Default" in flags:
            flags = graph.read(flags["Default"]["ref"])[0]
        if 108 in flags["InitialFlagSet"]:
            ships.add(uid)
    return ships


def allocations(plan):
    # Ground templates receive their port ability only when deployed. US 82nd
    # airlift support, for example, has that ability removed again by the story.
    for group in plan["groups"]:
        if group.get("nation") not in PORT or group.get("virtual") or not group.get("units"):
            continue
        if group["category"] in ("amphibious", "swim"):
            family = AMPHIBIOUS
        elif group["transport"]["mode"] in ("sea", "dual"):
            family = PORT
        else:
            continue
        uid, name, level = family[group["nation"]]
        yield group, dict(unitId=uid, unit=name, transportId=None, count=1, level=level)


def equip(plan, commands):
    """Keep tactical stocks intact, including any existing non-command escorts."""
    changes = {}
    groups = list(allocations(plan))
    origins = {}
    for group, row in groups:
        if origins.setdefault(group["origin"], row) != row:
            raise ValueError("Conflicting escort types for " + group["origin"])
    templates = [(t, origins[t["id"]]) for t in plan["formationTemplates"] if t["id"] in origins]
    for key, pairs in (("groups", groups), ("formationTemplates", templates)):
        changes[key] = Counter()
        for g, row in pairs:
            if any(u["count"] and u["unitId"] in commands for u in g["units"]):
                continue
            # The two port escorts are not commanders. Check the exact one-ship
            # allocation as well, never replacing a pre-existing larger stock.
            if row not in g["units"]:
                g["units"].append(row.copy())
                changes[key][row["unit"]] += 1
    return changes


def patch_decks(plan, gfx_bytes, script_bytes):
    """Append the four already-imported ship cards to existing UB inventories.

    Do not regenerate events, battle maps or private pawn handles. A transformed
    pawn shares the inventory of its land form. Only edit that inventory once.
    """
    import business as ub
    import taipei as tp
    from campaign_catalog import deck_rows
    from korea_guide import imports

    b = ub.editor(script_bytes)
    a = b.template
    names = tp.symbols(gfx_bytes, "EXPR")
    external = {i: names[k] for i, k in imports(a).items() if k in names}
    by_unit = {value: key for key, value in external.items()}
    tokens = {tp.token("group/" + g["id"]).hex(): row for g, row in allocations(plan)
              if row in g["units"]}
    changed = set()
    for idx in range(len(a.objects)):
        if a.cls(idx) != "TWargameNationDeck":
            continue
        deck = a.read(idx)[0]
        row = tokens.get(deck.get("BGTitleToken"))
        if row is None:
            continue
        uid = row["unitId"]
        if any(i == uid for i, _, _ in deck_rows(a, idx, external)):
            continue
        levels = [(2, int(i == row["level"])) for i in range(5)]
        ship = b.add("TLimitationPerUnit", {"Descriptor": (9, {"import": by_unit[uid]}),
                                           "NbUnitByLevel": (17, levels)})
        refs = [b.ref(r["ref"], "TLimitationPerUnit") for r in deck["UnitLimitations"]]
        refs.append(b.ref(ship, "TLimitationPerUnit"))
        b.objects[idx] = ub.edit(b, idx, {"UnitLimitations": b.encode((17, refs))})
        changed.add(idx)
    output = ub.emit(b) if changed else script_bytes
    revised = ub.editor(output).template
    assert len(revised.objects) == len(a.objects) + len(changed)
    assert {i for i, obj in enumerate(a.objects) if obj != revised.objects[i]} == changed
    for section in ("EXPR", "IMPR"):
        assert tp.symbols(output, section) == tp.symbols(script_bytes, section)
    return output, verify_decks(plan, gfx_bytes, output)


def verify_decks(plan, gfx_bytes, script_bytes):
    """Read back each inventory and its transformed pawns, without rebuilding maps."""
    import business as ub
    import taipei as tp
    from campaign_catalog import deck_rows
    from day0_build import symbol
    from korea_guide import imports

    commands = command_ships(ub.editor(gfx_bytes).template, plan["groups"])
    gfx = tp.symbols(gfx_bytes, "EXPR")
    names = tp.symbols(script_bytes, "EXPR")
    graph = ub.editor(script_bytes).template
    external = {i: gfx[k] for i, k in imports(graph).items() if k in gfx}

    def deck(name):
        module = dict(graph.read(names[name])[0]["Modules"])["BattleGroupUnitList"]
        return graph.read(module["ref"])[0]["Deck"]["ref"]

    forms = Counter()
    for g in plan["groups"]:
        name = symbol(g)
        current = deck(name)
        for suffix, needed in (("_Ship", g["transport"]["mode"] == "sea"),
                               ("_Air", g.get("day0Airlift")), ("_Rapid", g.get("rapidAir"))):
            if needed or name + suffix in names:
                if deck(name + suffix) != current:
                    raise ValueError("Unshared inventory for " + name + suffix)
                forms[suffix] += 1
        expected, actual = Counter(), Counter()
        for row in g["units"]:
            expected[row["unitId"], row.get("transportId"), row["level"]] += row["count"]
        for uid, tid, levels in deck_rows(graph, current, external):
            for level, count in enumerate(levels):
                if count:
                    actual[uid, tid, level] += count
        if actual != expected:
            raise ValueError((name, "missing", expected - actual, "extra", actual - expected))

    escorts = Counter()
    for g, row in allocations(plan):
        if any(u["count"] and u["unitId"] in commands and u["unitId"] != row["unitId"]
               for u in g["units"]):
            escorts["existingCommand"] += 1
        elif g["units"].count(row) != 1:
            raise ValueError("Missing or repeated escort for " + g["id"])
        else:
            escorts[row["unit"]] += 1
    return dict(groups=len(plan["groups"]), forms=dict(forms), escorts=dict(escorts))
