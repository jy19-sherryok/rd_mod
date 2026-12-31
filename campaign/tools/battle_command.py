"""National initial CVs for UB. No unit list or strategic stock edits."""

VEHICLES = (
    ("CHI", "Zsl10", "ZSL-10 CMD", "7aea01a632f64a1e5220d8badd16e171"),
    ("TW", "Cm32", "CM-32 CV", "588e55b59088a7abd310b43376ff16c5"),
    ("US", "M1286", "M1286 AMPV", "604cab88ec575d873b39067e68448ed6"),
)


def assignments(plan):
    from taipei import token

    countries = {nation: vehicle for nation, vehicle, *_ in VEHICLES}
    countries["JAP"] = "M1286"
    result = {}
    for group in plan["groups"]:
        key = int.from_bytes(token("group/" + group["id"]), "little")
        if key in result:
            raise ValueError("Duplicate BattleGroupName")
        rank = {"ground": 0, "swim": 0, "amphibious": 0, "airborne": 0, "fleet": 1}.get(group["category"], 2)
        result[key] = countries[group["nation"]], rank
    return result


def metadata(plan):
    yield "static constexpr ub::command::Group commandGroups[]={"
    for key, (vehicle, rank) in sorted(assignments(plan).items()):
        yield f"{{0x{key:016x}ULL,ub::command::{vehicle},{rank}}},"
    yield "};"
    yield "static constexpr unsigned char commandUnits[][16]={{},"
    for _, _, _, guid in VEHICLES:
        yield "{" + ",".join(map(str, bytes.fromhex(guid))) + "},"
    yield "};"


def verify(graph):
    import taipei

    by_guid = {guid: (nation, name) for nation, _, name, guid in VEHICLES}
    for i in range(len(graph.objects)):
        if graph.cls(i) != "TUniteAuSolDescriptor":
            continue
        unit = graph.read(i)[0]
        guid = unit.get("DescriptorId")
        if guid not in by_guid:
            continue
        nation, name = by_guid.pop(guid)
        modules = dict(unit["Modules"])
        flags = graph.read(modules["Flags"]["ref"])[0]
        if "Default" in flags:
            flags = graph.read(flags["Default"]["ref"])[0]
        if (taipei.editor_country(graph, unit) != nation or unit.get("AliasName") != name
                or unit.get("UnitMovingType") not in (7, 8) or "CommandManager" not in modules
                or 108 not in flags["InitialFlagSet"]):
            raise ValueError("Invalid temporary command vehicle " + name)
    if by_guid:
        raise ValueError(f"Missing temporary command vehicles {by_guid}")
