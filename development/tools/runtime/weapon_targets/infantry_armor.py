"""Map new heavy and special infantry to a fraction of the shield's mitigation."""
from awacs.build_data import body
from weapon_targets import elite_fire, strait, wujing


def roster(d, report, rule):
    rows = []
    for group in ("china", "strait", "airdrop"):
        for card in report.get(group, {}).get("cards", []):
            i = card["unit"]
            unit = d.read(i)
            mods = dict(unit["Modules"])
            if "GroupeCombat" not in mods:
                continue
            code = card.get("code", card["name"])
            uniform = strait.UNIFORM.get(code)
            heavy = (card.get("id") in rule["heavy_china"] or
                     uniform in rule["heavy_uniforms"])
            special = (uniform in rule["special_uniforms"] or
                       elite_fire.badge(d, mods) == "NATO_Special_force")
            if code in rule["sniper_exclusions"] or not (heavy or special):
                continue
            assert card.get("id") != wujing.ID
            rows.append(dict(unit=i, name=card["name"], serializer_id=card["serializer_id"],
                             group="heavy" if heavy else "special", guid=unit["DescriptorId"]))
    # Fixed-ride variants retain the protection of their own squad.
    base = {r["unit"]:r for r in rows}
    for c in report.get("lift", {}).get("cards", []):
        if c["country"] == "CHI" and c["donor"] in base:
            rows.append(dict(base[c["donor"]], unit=c["unit"], name=c["name"],
                             guid=d.read(c["unit"])["DescriptorId"], serializer_id=c["serializer_id"]))
    assert len({r["guid"] for r in rows}) == len(rows)
    return sorted(rows, key=lambda r: r["guid"])


def generate(d, report, rule):
    level = rule["level"]
    assert 0 < level < 1
    # Interpolate physical damage only. Preserve the native target and armor
    # matrix so AI selection, terrain, HE and suppression stay on infantry rules.
    table = dict(d.read(wujing.TABLE)["Values"])
    factors = []
    for kind in (0, 1):
        shield, normal = table[kind][1:3]
        assert 0 < shield < normal == 1
        factors.append(round(1 - level * (1 - shield / normal), 7))
    rows = roster(d, report, rule)
    info = dict(level=level, factors=factors, cards=rows)
    ids = ",".join("{{" + ",".join(map(str, bytes.fromhex(r["guid"]))) + "}}" for r in rows)
    header = "\n".join([
        "#pragma once",
        '#include "weapon_targets_data.h"',
        "namespace rd::weapon_targets::armor {",
        "inline constexpr float factors[]={" + ",".join(f"{v}f" for v in factors) + "};",
        f"inline constexpr std::array<data::Guid,{len(rows)}> squads" + "{{" + ids + "}};",
        "}", ""])
    return info, header


def verify(d, report, rule, stage):
    info, header = generate(d, report, rule)
    assert report["infantry_armor"] == info and "infantry-armor" in report["components"]
    assert (stage / "infantry_armor_data.h").read_text() == header
    assert info["factors"] == [.55, .75]
    rows = info["cards"]
    # Independently pin the shipped selections, including the LINK variant,
    # two-man weapon teams, and special forces with ordinary recon symbols.
    expected = {
        "heavy": {1010, 1630, 1631, 1644, 1645, 1646, 1649, 1651, 1654, 1657,
                  1712, 1719, 1720, 1724, 1725, 1726, 1728, 1729, 1730, 1731},
        "special": {1047, 1304, 1637, 1638, 1639, 1640, 1642, 1733, 1734, 1735},
    }
    for group, ids in expected.items():
        assert {r["serializer_id"] for r in rows if r["group"] == group} == ids
    assert len(rows) == sum(map(len, expected.values()))
    by_guid = {r["guid"]: r["unit"] for r in rows}
    found = set()
    for i in range(len(d.o)):
        if d.cls(i) != "TUniteAuSolDescriptor":
            continue
        unit = d.read(i)
        guid = unit.get("DescriptorId")
        if guid not in by_guid:
            continue
        assert i == by_guid[guid] and i >= report["original_objects"]
        mods = dict(unit["Modules"])
        assert "GroupeCombat" in mods
        common = d.read(body(d, mods["Damage"]))["CommonDamageDescriptor"]["ref"]
        armor = d.read(d.read(common)["BlindageProperties"]["ref"])
        assert [d.read(v["ref"])["BaseBlindage"] for k, v in armor.items()
                if k.startswith("ArmorDescriptor")] == [2]*4
        found.add(guid)
    assert found == set(by_guid)
    print("PASS infantry armor", len(rows), info["factors"], flush=True)
