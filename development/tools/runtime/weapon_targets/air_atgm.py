"""Game balance for private air-launched ATGMs. Keep donor and ground rounds intact."""

from collections import Counter
from weapon_targets.weapon_icons import mounted, names

# Display metres, HEAT row (1..30), physical multiplier, completed-climb multiplier.
WEAPONS = {
    "CM-502KG": (4200, 30, 1.5, 0),
    "AGM-65G Maverick": (4200, 30, 1.5, 0),
    "AKD-10": (3150, 29, 1, 0),
    "HJ/Z-19": (3150, 29, 1, 0),
    "HJ/Z-21": (3325, 30, 1, 0.35),
    "AGM-114C Hellfire": (2975, 28, 1, 0),
    "AGM-114K Hellfire II": (3150, 29, 1, 0),
    "AGM-114K Hellfire II/UAV": (3500, 29, 1, 0),
    "AGM-114L Longbow Hellfire": (3325, 30, 1, 0.35),
    "AGM-179 JAGM": (3325, 30, 1, 0.35),
}
COUNTS = (29, 4, 5, 2, 2, 1, 6, 2, 4, 3)


def selection(d, report, stage):
    labels = names(stage)
    anti = {r["ammo"] for r in report["ammunition"] if r["kind"] == 3}
    policy = {}
    for c in report["china"]["cards"] + report["strait"]["cards"]:
        uid = c["unit"]
        if d.read(uid).get("UnitMovingType") != 6:
            continue
        for aid in mounted(d, uid):
            if aid not in anti:
                continue
            a = d.read(aid)
            label = labels[a["Name"]]
            if label == "Switchblade 600":
                continue
            if label == "HJ":
                label += "/" + c["name"].split()[0]
            fixed = "AttacheAeroport" in dict(d.read(uid)["Modules"])
            if label == "AGM-114K Hellfire II" and fixed:
                label += "/UAV"
            assert label in WEAPONS, (c["name"], label)
            metres = WEAPONS[label][0]
            assert metres >= 3500 if fixed else 2975 <= metres <= 3325
            assert aid >= report.get("original_objects", 133672)
            assert a["ProjectileType"] == 5 and 35 <= a["Arme"] <= 64
            assert a["PorteeMaximale"] > 0 and a["MissileDescriptor"]
            assert policy.setdefault(aid, label) == label
    assert Counter(policy.values()) == dict(zip(WEAPONS, COUNTS, strict=True))
    for i in range(len(d.o)):
        if d.cls(i) != "TUniteAuSolDescriptor":
            continue
        used = policy.keys() & set(mounted(d, i))
        if used:
            # The ship purchase options mirror their embarked helicopter's mounts.
            unit = d.read(i)
            assert unit.get("UnitMovingType") == 6 or (
                unit.get("UnitMovingType") == 9
                and unit["ClassNameForDebug"]
                in {
                    "Unit_RD_SPECIAL_Z10_072_Option",
                    "Unit_RD_SPECIAL_SanAntonio_Option",
                }
            ), (i, used)
    return policy


def fields(label):
    metres, ap, factor, _ = WEAPONS[label]
    return dict(
        PorteeMaximale=metres * 520.0 / 7, Arme=34 + ap, PhysicalDamages=float(factor)
    )


def apply(editor, report, stage):
    policy = selection(editor.db, report, stage)
    # Z-9 and the Type 071 rider share the earlier mod's private HJ-8B pair.
    hj8 = report["missile"]["hj8"]
    for key in ("ammo", "top_ammo"):
        aid = hj8[key]
        assert editor.db.read(aid)["DescriptorId"] == hj8[key + "_guid"]
        editor.patch(aid, PorteeMaximale=2975 * 520.0 / 7)
    rows = []
    for aid, label in sorted(policy.items()):
        updates = fields(label)
        editor.patch(aid, **updates)
        top = None
        factor = WEAPONS[label][3]
        if factor:
            key = editor.db.read(aid)["DescriptorId"]
            top = editor.clone(aid, "air-atgm/top/" + key)
            editor.patch(top, **dict(updates, PhysicalDamages=factor))
            if top not in editor.topo:
                editor.topo.append(top)
        rows.append([aid, label, top])
    report["air055"]["atgm"] = rows


def verify(d, report, stage):
    policy = selection(d, report, stage)
    for key in ("ammo", "top_ammo"):
        assert (
            d.read(report["missile"]["hj8"][key])["PorteeMaximale"] == 2975 * 520.0 / 7
        )
    rows = report["air055"]["atgm"]
    assert len(rows) == len(policy) and dict((i, k) for i, k, _ in rows) == policy
    tops = set()
    for aid, name, top in rows:
        a = d.read(aid)
        assert fields(name).items() <= a.items()
        factor = WEAPONS[name][3]
        assert bool(top) == bool(factor)
        if top:
            variant = d.read(top)
            assert variant["DescriptorId"] != a["DescriptorId"]
            assert variant == dict(
                a,
                DescriptorId=variant["DescriptorId"],
                PhysicalDamages=variant["PhysicalDamages"],
            )
            assert abs(variant["PhysicalDamages"] - factor) < 1e-6
            tops.add(top)
    assert len(tops) == 9 and not tops.intersection(policy)


def header(d, report):
    def guid(i):
        return (
            "{{" + ",".join(map(str, bytes.fromhex(d.read(i)["DescriptorId"]))) + "}}"
        )

    pairs = [(i, top) for i, _, top in report["air055"].get("atgm", []) if top]
    return "\n".join(
        [
            "#pragma once",
            "namespace rd::weapon_targets::data {",
            "struct AirAtgm { Guid direct, roof; };",
            f"inline constexpr std::array<AirAtgm,{len(pairs)}> air_atgm{{{{",
            *[f"AirAtgm{{{guid(i)},{guid(top)}}}," for i, top in pairs],
            "}};",
            "}",
            "",
        ]
    )
