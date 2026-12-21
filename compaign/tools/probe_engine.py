"""Read retail campaign data and check private in-memory copies. Never launch the game."""

import json
import re
import struct
import zlib
from collections import Counter

from business import PC, Edat, edit, editor, emit
from formats import dictionary
from korea_events import descriptors, unpack
from scenario_io import Ndf, Scenario

CAMPAIGNS = (
    "2nd_korean_war",
    "climbnarodnaia",
    "crown_jewel",
    "proto1",
    "pusan_pocket",
)
EMPTY = (None, "None")
SKW = CAMPAIGNS[0]


def member(archive, name):
    return archive.get(next(k for k in archive.entries if k.endswith("\\" + name)))


def check_choice(source):
    """Try a second pre-existing ending on the original dialog. Only parse serialized data."""
    original = descriptors(source)
    row = original["IR_337"]
    assert row["Action0"] == "IR_23" and row["Action1"] in EMPTY
    raw = zlib.decompress(source[28:])
    code, constants, names = unpack(raw)[4:7]
    start = raw.index(code)
    assert raw.count(code) == 1
    # Find the keyword inside this constructor, not a global None constant.
    positions = []
    for offset in range(row["offset"] - 78, row["offset"], 3):
        op, index = struct.unpack_from("<BH", code, offset)
        if op == 100 and constants[index] == b"Action1":
            positions.append(offset + 3)
    (pos,) = positions
    assert code[pos] in (100, 101)
    target = names.index(b"IR_28")
    assert original["IR_28"]["offset"] < row["offset"]
    patched = bytearray(raw)
    struct.pack_into("<BH", patched, start + pos, 101, target)
    reread = descriptors(source[:28] + zlib.compress(patched, 9))
    original["IR_337"]["Action1"] = "IR_28"
    assert reread == original
    return [
        reread[reread["IR_337"][key]]["VictoryType"].split(".")[-1]
        for key in ("Action0", "Action1")
    ]


def private_pawn(source):
    b = editor(source)
    db = b.template
    pawn = 751
    item = db.read(pawn)[0]
    assert item["_ShortDatabaseName"] == "SKW_USA_Para3"
    links = dict(item["Modules"])
    samples = {
        "BattleGroupVision": {"VisionRange": 2, "DefaultVisibilityLevel": 2},
        "DynamicCampaignPawnModule": {"InitialActionPoints": 7, "MaxActionPoints": 7},
        "BattleGroupOrderable": {
            "APCostBattleAttack": 0,
            "APCostStratBattleAttack": 0,
            "APCostStratBattleDefend": 0,
        },
    }
    for key, updates in samples.items():
        original = links[key]["ref"]
        _, spans = db.read(original)
        encoded = {}
        for field, value in updates.items():
            left, right = spans[field]
            tag = struct.unpack_from("<I", db.data, left)[0]
            assert tag in (2, 3) and right - left == 8
            encoded[field] = b.encode((tag, value))
        new_id = len(b.objects)
        b.objects.append(edit(b, original, encoded))
        before = b.encode(b.ref(original, db.cls(original)))
        after = b.encode(b.ref(new_id, db.cls(original)))
        assert b.objects[pawn].count(before) == 1
        b.objects[pawn] = b.objects[pawn].replace(before, after)
    test = editor(emit(b)).template
    assert len(test.objects) == len(db.objects) + 3
    assert all(test.objects[i] == a for i, a in enumerate(db.objects) if i != pawn)
    for key, updates in samples.items():
        new = dict(test.read(pawn)[0]["Modules"])[key]["ref"]
        expected = db.read(links[key]["ref"])[0] | updates
        assert test.read(new)[0] == expected
    return {
        "original_objects": len(db.objects),
        "changed_original": pawn,
        "private_modules": samples,
    }


def opening_owner(db):
    """Roundtrip just the scenario's initial owner, independent of dynamic ownership."""
    oid = 151
    values, spans = db.read(oid)
    assert (
        values["SectorName"] == "Shenyang"
        and values["PactOwningZone"]
        and "OtanOwningZone" not in values
    )
    tag = db.properties.index(("OtanOwningZone", db.classes.index(db.cls(oid))))
    data = bytearray(db.data)
    struct.pack_into("<I", data, spans["PactOwningZone"][0] - 4, tag)
    changed = Ndf(bytes(data))
    expected = values.copy()
    expected["OtanOwningZone"] = expected.pop("PactOwningZone")
    assert changed.read(oid)[0] == expected
    assert all(x == changed.objects[i] for i, x in enumerate(db.objects) if i != oid)
    return expected["SectorName"]


def units(db, label):
    for i in range(len(db.objects)):
        if db.cls(i) != "TModularUnitDescriptor":
            continue
        unit = db.read(i)[0]
        refs = dict(unit["Modules"])
        if (
            "BattleGroupUnitList" not in refs
            and "DynamicCampaignInfrastructureModule" not in refs
        ):
            continue

        def read(name):
            return db.read(refs[name]["ref"])[0] if name in refs else {}

        vision = read("BattleGroupVision")
        battle = read("BattleGroupBattle")
        order = read("BattleGroupOrderable")
        yield {
            "campaign": label,
            "unit": i,
            "label": unit.get("_ShortDatabaseName"),
            "group": "BattleGroupUnitList" in refs,
            "range": vision.get("VisionRange"),
            "level": vision.get("DefaultVisibilityLevel"),
            "vision_id": refs.get("BattleGroupVision", {}).get("ref"),
            "capture": read("DynamicCampaignPawnCapture").get("IsCapturablePawn"),
            "assigned": read("Assignment").get("AutoReturnToAssignmentCondition"),
            "fight": battle.get("FightingType"),
            "engage": battle.get("EngageBattle"),
            "max_ap": read("DynamicCampaignPawnModule").get("MaxActionPoints"),
            "cost": [
                order.get(k)
                for k in (
                    "APCostBattleAttack",
                    "APCostStratBattleAttack",
                    "APCostStratBattleDefend",
                )
            ],
        }


def check_spawns(script):
    """Switch allegiance at spawn, with no changes to ownership of existing pawns."""
    rows = descriptors(script)
    row = rows["IR_94"]
    assert row["type"] == "DescriptorDynamicCampaignSpawn"
    assert row["Allegiance"].endswith(".Pacte")
    raw = zlib.decompress(script[28:])
    code, _, names = unpack(raw)[4:7]
    p = row["offset"]
    assert raw.count(code) == 1
    locations = [
        j
        for j in range(p - 48, p, 3)
        if struct.unpack_from("<BH", code, j) == (105, names.index(b"Pacte"))
    ]
    at = max(locations)
    copy = bytearray(raw)
    struct.pack_into("<H", copy, raw.index(code) + at + 1, names.index(b"Otan"))
    row["Allegiance"] = row["Allegiance"].replace(".Pacte", ".Otan")
    assert descriptors(script[:28] + zlib.compress(copy, 9)) == rows
    return row["PawnName"]


def clean(rows):
    return {
        key: {
            k: (None if x == "None" else x)
            for k, x in v.items()
            if k not in ("GUID", "EditorName", "offset")
        }
        for key, v in rows.items()
    }


def popup_samples(gfx):
    # These templates may be legacy data. Only check for two distinct localized
    # choices and hints, not whether an event calls them in a live campaign.
    indices = (122370, 122384, 122397)
    samples = {i: gfx.read(i)[0]["ButtonListToken"] for i in indices}
    needed = {k for choices in samples.values() for row in choices for k in row}
    labels = {}
    for archive in sorted(PC.rglob("ZZ_Win.dat"), key=lambda p: int(p.parent.name)):
        src = Edat(archive)
        for path in src.entries:
            if "\\us\\" not in path or not path.endswith(".dic"):
                continue
            for token, value in dictionary(src.get(path)).items():
                if token.hex() in needed:
                    labels[token.hex()] = value.decode("utf-16le").strip()
    for choices in samples.values():
        assert len(choices) == 2
        for side in (0, 1):
            values = {labels[c[side]] for c in choices}
            assert len(values) == 2 and all(values)
    return indices


def survey():
    ndf = Edat(PC / "131544/NDF_Win.dat")
    maps = Edat(PC / "48574/DataMap.dat")
    scripts = Edat(PC / "49964/58710/ZZ_Win.dat")
    results = {}
    tests = {}
    all_units = []
    for campaign in CAMPAIGNS:
        folder = "campdyn_" + campaign
        source = member(ndf, folder + r"\ndfscripting.ndfbin")
        db = editor(source).template
        entries = list(units(db, campaign))
        all_units.extend(entries)
        scene = Scenario(member(maps, folder + r"\leveldesign.scenario")).ndf
        zones = Counter()
        for i in range(len(scene.objects)):
            if scene.cls(i).endswith("PlayableSector"):
                area = scene.read(i)[0]
                assert not (area.get("OtanOwningZone") and area.get("PactOwningZone"))
                zones[
                    "Otan"
                    if area.get("OtanOwningZone")
                    else "Pacte"
                    if area.get("PactOwningZone")
                    else "unset"
                ] += 1
        variants = {
            v: member(
                scripts,
                v
                + "\\map\\scenario\\"
                + folder
                + r"\scriptingforalternative1\effetmap.xyz",
            )
            for v in ("0110", "1000")
        }
        if campaign == SKW:
            tests["initial_sector"] = opening_owner(scene)
            tests["pawn"] = private_pawn(source)
            tests["choice"] = {v: check_choice(x) for v, x in variants.items()}
            tests["spawn"] = {v: check_spawns(x) for v, x in variants.items()}
        graph = descriptors(variants["0110"])
        assert clean(graph) == clean(descriptors(variants["1000"]))
        dialog = [v for v in graph.values() if v["type"] == "DynamicCampaignPostDialog"]
        camps = [v for v in graph.values() if v["type"] == "VariableCamp"]
        results[campaign] = dict(
            groups=sum(e["group"] for e in entries),
            sectors=zones,
            dialogs=len(dialog),
            camps=[(x["Alliance"], x["Allegiance"].split(".")[-1]) for x in camps],
            spawn=sum(
                v["type"] == "DescriptorDynamicCampaignSpawn" for v in graph.values()
            ),
            actions=Counter(
                graph[x["Action0"]]["type"] for x in dialog if x["Action0"] not in EMPTY
            ),
            second=sum(x["Action1"] not in EMPTY for x in dialog),
            repeating=sum(x.get("NbExecutions") == -1 for x in graph.values()),
        )
    debug = descriptors(
        member(
            scripts,
            r"0110\map\scenario\campdyn_debug\scriptingforalternative1\effetmap.xyz",
        )
    )
    assert debug["IR_1"]["type"] == "DynamicCampaignPostEventPopup_WithLocalizedContent"
    assert all(
        k in debug["IR_1"] for k in ("Button2Text", "Button2Hint", "Action0", "Action1")
    )
    groups = [u for u in all_units if u["group"]]
    assert len(groups) == 708 and all(u["cost"] == [1, 1, 1] for u in groups)
    assert not any(u["capture"] for u in groups)
    assert all(u["capture"] for u in all_units if not u["group"])
    assert sum(row["dialogs"] for row in results.values()) == 209
    assert all(
        not row["second"] and sorted(row["camps"]) == [(0, "Otan"), (1, "Pacte")]
        for row in results.values()
    )
    assert all(c == ["TotalVictory", "TotalDefeat"] for c in tests["choice"].values())
    gfx = editor(member(ndf, r"gfx\everything.ndfbin")).template
    buttons = Counter(
        len(gfx.read(i)[0].get("ButtonListToken", []))
        for i in range(len(gfx.objects))
        if gfx.cls(i) == "TStrategicMapEventPopupDescriptor"
    )
    tokens = set(
        re.findall(
            rb"[A-Za-z_][A-Za-z0-9_]+", (PC.parents[2] / "WarGame3.exe").read_bytes()
        )
    )
    markers = (
        "ChangeSectorControlByName",
        "ChangeSectorControl",
        "DeleteBattleGroup",
        "TGDConditionDynamicCampaignPawnVisibilityStatus",
        "SetEventPopupCallback",
        "PostDialogPopup_FromGDDescriptor",
        "PostEventPopup_FromGDDescriptor",
    )
    return dict(
        campaigns=results,
        groups=len(groups),
        infrastructure=len(all_units) - len(groups),
        vision=Counter(row["range"] for row in groups),
        default_visibility=Counter(row["level"] for row in groups),
        shared_46=sum(x["vision_id"] == 46 and x["campaign"] == SKW for x in groups),
        assigned=Counter(row["fight"] for row in groups if row["assigned"] is not None),
        buttons=buttons,
        distinct_localized_choices=popup_samples(gfx),
        labels={n: n.encode() in tokens for n in markers},
        memory_only=tests,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    print(json.dumps(survey(), indent=2))
