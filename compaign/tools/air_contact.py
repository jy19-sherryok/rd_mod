"""Encode two UB-only spatial queries for the native pawn movement callback."""

PREFIXES = ("H-6", "J-20")
MARKERS = ("关岛", "夏威夷")


def aircraft(groups, prefix):
    from day0_build import entry

    return [
        entry(g)
        for g in groups
        if g["side"] == "red"
        and g["category"] == "air"
        and any(row["unit"].startswith(prefix) for row in g["units"])
    ]


def eligible(g, suffix, zone):
    if g["side"] != "blue" or g["role"] in ("补给", "勤务", "加油"):
        return False
    if g.get("wave") == "mobilizeTW" and g["zone"] != zone["id"]:
        return False
    if suffix == "_Ship":
        return zone["terrain"] == "sea" and g["transport"]["mode"] == "sea"
    if suffix == "_Air":
        return bool(g.get("day0Airlift"))
    return not suffix and (
        zone["terrain"] == "land" or g["category"] not in ("ground", "airborne", "amphibious")
    )


def metadata(plan, forms):
    import json
    from day0_build import symbol

    names = [symbol(g) + suffix for g, suffix, _ in forms]
    flights = [aircraft(plan["groups"], prefix) for prefix in PREFIXES]
    assert all(flights) and set(flights[0]).isdisjoint(flights[1])
    assert all(name in names for row in flights for name in row)
    indices = [next((i + 1 for i, row in enumerate(flights) if name in row), 0) for name in names]
    zones = [z["name"] for z in plan["zones"]]
    return [
        "static constexpr int contactTags[]={" + ",".join(str(zones.index(n)) for n in MARKERS) + "};",
        "static constexpr const char* airKeys[]={"
        + ",".join(json.dumps(row[0]) for row in flights)
        + "};",
        "static constexpr unsigned char airGroup[]={" + ",".join(map(str, indices)) + "};",
        "static constexpr char opposition[][" + str(len(plan["zones"]) + 1) + "]={",
        *[
            '"' + "".join("1" if eligible(g, s, z) else "0" for z in plan["zones"]) + '",'
            for g, s, _ in forms
        ],
        "};",
    ]
