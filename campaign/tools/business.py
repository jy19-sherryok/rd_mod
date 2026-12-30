"""Build a standalone campaign overlay. No installation or game launch on build."""

# ruff: noqa: E402 -- local map modules must precede site packages.
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import zlib

from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "development/tools/maps"))
from edat_create import create
from scenario_io import Ndf, Edat
from formats import pack_ndf, unpack_ndf, dictionary, extend_dictionary, u32
from ndf_source import Builder
from opening import opening, localisation, briefing, strategic_plan
from terrain import GRID, GRID_SCALE, PLAY_WIDTH, SCALE, WORLD, OFFSET

GAME = Path("D:/SteamLibrary/steamapps/common/Wargame Red Dragon")
PC = GAME / "Data/WarGame/PC"
BASE = GAME / "mods/ztz85iia_model_probe"
WORK = ROOT / "campaign/build/unfinished-business"
MOD = "unfinished_business"
DIST = WORK / MOD
TIER = "131547"
TARGET = GAME / "mods" / MOD
ORDER = GAME / "mods/load_order.txt"
OLD = "CampDyn_ClimbNarodnaia"
NEW = "CampDyn_UB"
TITLE = "unfinished business"
GUID = bytes.fromhex("f2a15a2cf36346c89910012903544162")
MAP = Path("Maps/WarGame/PC") / (NEW + "_v11.dat")
MENU = r"pc\ndf\patchable\misc\globals.ndfbin"
CAMERA = r"pc\ndf\patchable\misc\basecamera.ndfbin"
PLUGIN = "ub_camera.wrgp.dll"
ENGINE = "5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d"
UNITS = BASE / "130278/131544/ZZ_Win.dat"
ART = BASE / "116084/130278/ZZ_4.dat"
OVERLAY_INPUTS = {
    UNITS: "92ce6cbc4326c7e3f0f1ae06e8fbd6007c2f684f0e102e195338271b5e3cc094",
    ART: "0c85a9de6476dbd2a0233e3425cb5ee825c83fec41c92c7ec5a2813f3443fac1",
}
SOURCES = {
    BASE / "131544/NDF_Win.dat": "98ff4395bdc2bfa799b48c63d330dac1ddd72d605ed1522566c2d18d96703776",
    PC / "48574/DataMap.dat": "2377b308e221db92d9b15ff55a9783904fbb874bd3fc1fa0de2e8803d61fb975",
    PC / "49964/58710/ZZ_Win.dat": "093d7f3ab105233559d90147403a8fc227cdee03894561cf927a9eb54e5c7573",
    BASE
    / "116084/130278/ZZ_Win.dat": "3efc75212b6b374f5aefd520d4f027dc716182d3b1954247717a9444a75ff2ee",
    PC / "48574/ZZ_Win.dat": "c35e9d63ae3ff20e0e9ce36d745af5ca69183f713c3200ada7cd109fafe3c268",
}
TEXT = {
    "Name": (TITLE, TITLE),
    "Description": (
        "Taiwan Strait | Wenzhou to Batan, Shantou to Okinawa.",
        "台灣海峽　北至溫州，南至巴丹島，西至汕頭，東至沖繩本島。",
    ),
    "Balance": ("REDFOR / Player     BLUFOR / Computer", "紅方／玩家　藍方／電腦"),
    "Length": (
        "Explore the strategic map. No turn objectives yet.",
        "查看戰略地圖。暫無回合目標。",
    ),
    "Date": ("Preview", "預覽"),
}
TOKENS = {k: hashlib.sha256(("unfinished_business/" + k).encode()).digest()[:8] for k in TEXT}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def integer(*values):
    return struct.pack("<" + "I" * len(values), *values)


def editor(member):
    data, _ = unpack_ndf(member)
    a = Ndf(bytes(data))
    b = Builder(a)
    b.objects = list(a.objects)
    start, length = a.sections["TOPO"]
    b.topos = [i for (i,) in struct.iter_unpack("<I", data[start : start + length])]
    return b


def emit(b):
    data = bytearray(b.emit())
    data[12:16] = b.template.data[12:16]
    packed = bytes(pack_ndf(data))
    assert unpack_ndf(packed)[0] == data
    return packed


def edit(b, source, fields):
    a = b.template
    values, spans = a.read(source)
    raw = a.objects[source]
    offset = a.object_offsets[source]
    for k in sorted(fields, key=lambda k: spans[k], reverse=True):
        i, j = spans[k]
        raw = raw[: i - offset] + fields[k] + raw[j - offset :]
    return raw


def independent_campaign(member):
    """Make UB the first scenario of an existing empty pack, also on RD0563 upgrades."""
    b = editor(member)
    a = b.template
    (scenario,) = [
        i for i in b.topos
        if a.cls(i) == "TWargameStrategicMapInfo" and a.read(i)[0]["GUID"] == GUID.hex()
    ]
    # The game gates slot n > 0 on SucceededStrategicCampaign[PackGUID][n-1].
    # All six entries must be slot zero. Keep UB immediately after Climb.
    order = [315, 316, 317, 318, 314, 319]
    rows = [320, 321, 322, 323, scenario, 324]

    def layout(db):
        packs = [v["ref"] for v in db.read(313)[0]["StrategicMapPackList"]]
        items = [[v["ref"] for v in db.read(p)[0].get("StrategicMapList", [])] for p in packs]
        return packs, items

    target = (order, [[i] for i in rows])
    current = layout(a)
    empty = a.read(314)[0]
    if empty["PackGUID"] != "f083079f627b4f4d85997062cdc6fb72" or empty["CategoryIdBitField"] != 1:
        raise ValueError("Unexpected campaign pack 314")
    if current == target:
        return member
    if current not in (
        ([314, 315, 316, 317, 318, 319], [[], [320], [321], [322], [323], [324]]),
        ([314, 315, 316, 317, 318, 319], [[], [320], [321], [322], [323, scenario], [324]]),
    ) or set(empty) != {"PackGUID", "CategoryIdBitField"}:
        raise ValueError("Unknown campaign layout, refusing to replace an occupied pack")

    def refs(ids):
        return b.encode((17, [b.ref(i, a.cls(i)) for i in ids]))

    # 314 has no serialized list. Copy the single-item structure from 315.
    b.objects[314] = edit(b, 315, {
        "PackGUID": integer(26) + bytes.fromhex(empty["PackGUID"]),
        "StrategicMapList": refs([scenario]),
    })
    b.objects[318] = edit(b, 318, {"StrategicMapList": refs([323])})
    b.objects[313] = edit(b, 313, {"StrategicMapPackList": refs(order)})
    result = emit(b)
    checked = editor(result)
    db = checked.template
    assert layout(db) == target and checked.topos == b.topos
    assert db.read(314)[0] == dict(empty, StrategicMapList=[{"ref": scenario}])
    assert db.read(318)[0] == dict(a.read(318)[0], StrategicMapList=[{"ref": 323}])
    assert all(db.objects[i] == raw for i, raw in enumerate(a.objects) if i not in (313, 314, 318))
    assert len({db.read(i)[0]["PackGUID"] for i in order}) == len(order)
    return result


def menu(member):
    b = editor(member)
    a = b.template
    assert a.read(323)[0]["NetworkName"] == "Climb Narodnaia"
    assert a.read(318)[0]["StrategicMapList"] == [{"ref": 323}]
    fields = {key: integer(29) + TOKENS[key] for key in TEXT}
    fields.update(
        TitleToken=fields["Name"],
        MainTextToken=fields["Description"],
        ObjectivesToken=fields["Length"],
        BriefingDate=fields["Date"],
        GUID=integer(26) + GUID,
        NetworkName=b.encode(b.string(TITLE)),
        MainCountryByAllegiance=integer(18, 2, 2, 0, 29)
        + bytes.fromhex("4dc6010000000000")  # ROC (six-bit token), for sector flags
        + integer(2, 1, 29)
        + bytes.fromhex("93d4000000000000"),
    )
    new_id = len(b.objects)
    fields["BriefingBackGround"] = b.encode(b.ref(new_id + 1, a.cls(331)))
    b.objects.append(edit(b, 323, fields))
    b.objects.append(edit(b, 331, {"Video": b.encode(b.ref(new_id + 2, a.cls(344)))}))
    path = "GameData:/Assets/Videos/Campagne/ub.wmv"
    b.objects.append(edit(b, 344, {"VideoFile": b.encode(b.string(path, 28))}))
    b.topos.extend([new_id, new_id + 2])
    packed = independent_campaign(emit(b))
    check = editor(packed).template
    assert all(check.objects[i] == o for i, o in enumerate(a.objects) if i not in (313, 314))
    packs = check.read(313)[0]["StrategicMapPackList"]
    items = [
        check.read(v["ref"])[0]
        for p in packs
        for v in check.read(p["ref"])[0].get("StrategicMapList", [])
    ]
    assert len(set(item["GUID"] for item in items)) == len(items) == 6
    assert any(item["GUID"] == GUID.hex() and item.get("Side") == 1 for item in items)
    return packed


def register(member):
    b = editor(member)
    a = b.template
    assert a.read(53)[0]["Path"] == OLD and a.cls(71) == "TMapLoadInfo"
    start = len(b.objects)
    # Clone the whole load transaction, including both editor and normal branches.
    for i in range(53, 71):
        raw = a.objects[i]
        for j in range(53, 71):
            raw = raw.replace(b.encode(b.ref(j, a.cls(j))), b.encode(b.ref(start + j - 53, a.cls(j))))
        for j, s in enumerate(a.strings):
            if OLD in s:
                for kind in [7, 28]:
                    raw = raw.replace(integer(kind, j), b.encode(b.string(s.replace(OLD, NEW), kind)))
        if i == 53:
            raw = raw.replace(bytes.fromhex(a.read(53)[0]["GUID"]), GUID)
        b.objects.append(raw)
    b.topos.append(start)
    packed = emit(b)
    c = editor(packed).template
    assert c.objects[:start] == a.objects
    assert c.read(start)[0]["Path"] == NEW and c.read(start)[0]["GUID"] == GUID.hex()
    for i in range(start, start + 18):
        assert OLD not in str(c.read(i)[0])
    return packed


def rename(s):
    return s.replace(OLD.lower(), NEW.lower()).replace(OLD, NEW)


def campaign_camera(member):
    """Export a private camera profile for the UB map helper."""
    import taipei

    if hashlib.sha256(member).hexdigest() != "f90d2d2817e603670be684b054f9371324f0b55d7babc3591fb5dc8817c99a6c":
        raise ValueError("Unrecognized camera baseline")
    b = editor(member)
    a = b.template
    mover = a.read(57)[0]
    assert mover["Name"] == "CameraMoverDynamicCampaign"
    interp = a.read(mover["Interpolateur"]["ref"])[0]
    levels = [obj["ref"] for obj in interp["IngameCameraMoverAltitudeInfos"]]
    assert levels == [50, 51, 52]
    assert a.read(54)[0]["CameraMoverDynamicCampaign"] == {"ref": 57}
    first = len(b.objects)
    for i in levels:
        values, spans = a.read(i)
        keys = ["VitesseMax", "FacteurZoomIn", "DistanceMaxZoomIn"]
        # The final 10-unit cap brakes the camera at the far limit.
        if i != levels[-1]:
            keys.append("DistanceMaxZoomOut")
        if i != levels[0]:
            keys.append("AltitudeInMeter")
        fields = {k: values[k] * SCALE for k in keys}
        fields["VitesseMax"] *= 2
        # Keep the top of the viewport inside the engine's 5M far plane.
        if i != levels[0]:
            pitch = -56.0 if i == levels[1] else -59.0
            for k in ("SiteMin", "SiteMax", "AdvisedSiteMin", "AdvisedSiteMax"):
                fields[k] = pitch
            fields["SitePickZoomOut"] = pitch + 4
        b.objects.append(edit(b, i, {
            k: b.encode((u32(a.data, spans[k][0]), v)) for k, v in fields.items()
        }))
    curve = len(b.objects)
    refs = [b.ref(first + j, a.cls(i)) for j, i in enumerate(levels)]
    b.objects.append(edit(b, 49, {"IngameCameraMoverAltitudeInfos": b.encode((17, refs))}))
    profile = len(b.objects)
    b.objects.append(edit(b, 57, {
        "Name": b.encode(b.string("CameraMoverUB4")),
        "MaxDistanceToWorldBorder": b.encode((5, 9001.0)),
        "Interpolateur": b.encode(b.ref(curve, a.cls(49))),
    }))
    b.topos.append(profile)
    return taipei.symbols(emit(b), "EXPR", {"CameraMoverUB4": profile}, ("Camera",))


SCENE = r"pc\ndf\nonpatchable\system3d\scene.ndfbin"
CAMPAIGN_CONTEXT = "$/M3D/Scene/RenderTreeContext_InGame_DynamicCampaign"
UB_CONTEXT = "RenderTreeContext_InGame_UB"


def private_postprocess(b):
    """Clone the local post-process graph, including its mutable frame counter."""
    import taipei

    a = b.template
    root = 632
    copies = {}

    def dependencies(value):
        if isinstance(value, dict):
            if "ref" in value:
                yield value["ref"]
            else:
                for item in value.values():
                    yield from dependencies(item)
        elif isinstance(value, list):
            for item in value:
                yield from dependencies(item)

    def clone(source):
        if source in copies:
            return copies[source]
        fields = {}
        if source == root:
            fields["_ShortDatabaseName"] = taipei.string(b, "Scene_PostProcess_UB")
        index = copies[source] = taipei.copy(b, source, **fields)
        raw = b.objects[index]
        for dep in sorted(set(dependencies(a.read(source)[0]))):
            # In this scene build the earlier resources and top-level providers
            # are shared. Reusing the local layers breaks ShowRoom rendering.
            if dep < root or dep in b.topos:
                continue
            target = 748 if (source, dep) == (643, 698) else dep
            old = taipei.ref(b, dep)
            assert old in raw
            raw = raw.replace(old, taipei.ref(b, clone(target)))
        b.objects[index] = raw
        return index

    return clone(root)


def campaign_postprocess(member):
    """Use the game's neutral speed texture only in the UB render context."""
    import taipei

    b = editor(member)
    a = b.template
    assert a.read(998)[0]["Flags"] == [{"ref": 44}]
    assert a.read(44)[0]["Name"] == "DynamicCampaign"
    assert a.read(779)[0]["SceneDefault"] == {"ref": 632}
    assert dict(a.read(643)[0]["AdditionalTextures"])["ScreenSpeedAndDistortion"] == {"ref": 698}
    assert a.read(698)[0]["Param2"] == {"ref": 748}
    assert a.read(748)[0]["Value"] == "VirtualData:ToutGris128"

    def refs(indices):
        return b.encode((17, [b.ref(i, b.classes[u32(b.objects[i], 0)]) for i in indices]))

    def ids(i, key):
        return [entry["ref"] for entry in a.read(i)[0][key]]

    flag = taipei.copy(b, 44, Name=taipei.string(b, "UBNoMotionBlur"))
    context = taipei.copy(b, 998, Flags=refs([44, flag]))
    assert a.objects[643].count(taipei.ref(b, 698)) == 1
    post = private_postprocess(b)
    b.objects[779] = edit(b, 779, {
        key: refs(ids(779, key) + [index]) for key, index in (("ContextFlag", flag), ("SceneSwitch", post))
    })
    return taipei.symbols(emit(b), "EXPR", {UB_CONTEXT: context}, ("M3D", "Scene"))


def crossing_material(b):
    """Map-local variant of the native reinforcement arrow with NoFade."""
    cls = "TMeshMaterial"
    b.ensure_class(cls, ["Textures", "MaterialType", "AutoSubstitutions"])
    props = lambda name: integer(b.props[(cls, name)])
    string = lambda value, kind=7: b.encode(b.string(value, kind))
    raw = integer(b.classes.index(cls))
    raw += props("Textures") + integer(18, 1) + string("ArrowMap") + integer(34)
    raw += string("CommonData:/Assets/2D/Decors/CampagneDynamique/arrows/arrow_45_A.png", 28)
    raw += integer(3, 0) + props("MaterialType") + string("DynamicCampaign_Arrow_Reinforcement")
    raw += props("AutoSubstitutions") + integer(18, 1) + string("GENVS_GetAlphaTransition")
    raw += string("GENVS_GetAlphaTransition_NoFade")
    b.topos.append(len(b.objects))
    b.objects.append(raw)
    return b.ref(len(b.objects) - 1, cls)


def branch(member):
    b = editor(member)
    a = b.template

    def set_fields(i, **fields):
        spans = a.read(i)[1]
        b.objects[i] = edit(
            b,
            i,
            {key: b.encode((u32(a.data, spans[key][0]), value)) for key, value in fields.items()},
        )

    # All map-local copies of the terrain, water, sky and HQ range ladder.
    ranges = [10000, 40000, 150000, 500000, 1500000, 5000000, 50000]
    for start in (2, 3, 47):
        ids = range(start, start + len(ranges))
        if len(a.objects) >= ids.stop and all(a.cls(i) == "TEugBFloat" for i in ids):
            if [a.read(i)[0].get("Value") for i in ids] == ranges:
                for i, distance in zip(ids, ranges):
                    set_fields(i, Value=distance * SCALE)
    if len(a.objects) > 12 and a.cls(9) == "TAreaManager":
        assert "CampagneDynamiqueZone" in a.read(9)[0]["StreamedMeshKdTreeFileName"]
        set_fields(9, MaxZForCameraHeight=4000000)
        set_fields(12, TransitionHeight=4800000)
        assert a.cls(26) == "TStrategicMapReinforcementArrowManager"
        size = a.read(26)[0]["ArrowSize"]
        b.objects[26] = edit(b, 26, {
            "ArrowSize": b.encode((33, [v * 2 for v in size])),
            "MeshMaterial": b.encode(crossing_material(b)),
        })
    if len(a.objects) > 26 and a.cls(26) == "TDualStateActivableControlUsingCameraHeight":
        set_fields(26, TransitionHeight=4000000, TransitionHysteresis=10000 * SCALE)
        set_fields(14, SwitchRangeMin=387000 * SCALE, SwitchRangeMax=623500 * SCALE)
        control = a.read(24)[0]
        set_fields(24, **{key: control[key] * SCALE for key in (
            "TransitionHeight", "TransitionHysteresis", "TransitionUpperRange", "TransitionLowerRange"
        )})
    if "TMapInfoGeneratorInfo" in a.classes:
        for i in [14, 15]:
            set_fields(i, Value=GRID)
        set_fields(16, Value=160000)
        set_fields(17, Value=[GRID, GRID, 43000])
        set_fields(19, Dimensions=[GRID, GRID, 0])
        set_fields(25, Min=[-GRID * 2, -GRID * 2, 6450], Max=[GRID * 2, GRID * 2, 6450])
        for i in [28, 29, 32]:
            margin = 160000 if i == 29 else 0
            extra = {"Min": [-margin, -margin, 6450]} if margin else {}
            set_fields(i, Max=[GRID + margin, GRID + margin, 6450], **extra)
        set_fields(33, Value=5000000 * SCALE)
        set_fields(34, MapSizeX=GRID, MapSizeY=GRID, MaxPickDistance=5000000 * SCALE)
        set_fields(
            35,
            CaseSize=10000 * SCALE,
            AreaMin=[-34050 * SCALE, -34050 * SCALE, 0],
            AreaMax=[GRID + 34050 * SCALE, GRID + 34050 * SCALE, 0],
            VisibleAreaMax=[GRID, GRID, 0],
        )
        set_fields(36, AreaMaxX=GRID, AreaMaxY=GRID, AutoCompressCaseSize=81920 * GRID_SCALE)
        set_fields(59, MapSize=[GRID, GRID])
    if len(a.objects) > 16 and a.cls(14) == a.cls(16) == "TMultiMobileMesh":
        for i in [14, 16]:
            set_fields(i, Position=[OFFSET + PLAY_WIDTH / 2, OFFSET + WORLD / 2, 0])
    if len(a.objects) > 903 and a.cls(719) == "TModularUnitDescriptor":
        assert a.read(719)[0]["_ShortDatabaseName"] == "CN_AERO_SPAWN_RUSSE"
        # Retain the stock airlift and disembarkation behaviour. Both forms
        # share the US infantry roster and identification in this branch.
        for target, source in [(768, 127), (769, 128), (773, 72)]:
            assert a.cls(target) == a.cls(source)
            b.objects[target] = a.objects[source]
        for i in (775, 903):
            b.objects[i] = edit(b, i, {"MotherCountry": b.encode(b.string("US"))})
        b.objects[724] = edit(b, 724, {
            "ProductiblePawnList": b.encode((17, [b.ref(734, a.cls(734))]))
        })
    if "TBattleGroupDescriptorManager" in a.classes:
        empty = integer(18, 2, 2, 0, 17, 0, 2, 1, 17, 0)
        b.objects[251] = edit(b, 251, {"ObjectivesList": integer(17, 0)})
        b.objects[92] = edit(
            b,
            92,
            {
                "StartingBattleGroupDescriptorList": empty,
                "PurchasableBattleGroupDescriptorList": empty,
            },
        )
        b.objects[331] = edit(b, 331, {"PurchaseListWithAllegiance": empty})
        b.objects[366] = edit(
            b,
            366,
            {"StrategicActionLaunchDescription": integer(17, 3, 18, 0, 18, 0, 18, 0)},
        )
        b.objects[377] = edit(b, 377, {"Value": integer(17, 0)})
        for i in range(4, 92):
            if "Zone" not in a.read(i)[0]:
                continue
            b.objects[i] = edit(b, i, {"Zone": b.encode(b.string("Nankoku"))})
    if "TStaticLevelBuildManager" in a.classes:
        set_fields(63, BackClipping=1650000 * SCALE)
        for i in [16, 28, 31, 35]:
            values = a.read(i)[0]
            extra = {"CaseSize": values["CaseSize"] * GRID_SCALE} if "CaseSize" in values else {}
            set_fields(i, Actif=False, **extra)
        for i in [60, 61]:
            set_fields(i, CaseSize=a.read(i)[0]["CaseSize"] * GRID_SCALE)
        # Only the static sticker package is needed. The generic scenery
        # harvesters refer to the donor world and must remain inactive.
        set_fields(20, CaseSize=a.read(20)[0]["CaseSize"] * GRID_SCALE)
        b.objects[24] = edit(b, 24, {"Enabled": b.encode((0, False))})
        b.objects[86] = edit(
            b,
            86,
            {
                "Terrains": b.encode((17, [b.ref(i, a.cls(i)) for i in (64, 70, 67, 73)])),
                "TerrainBorders": b.encode((17, [])),
            },
        )
    # Keep the existing common sound, sky and scripting texture pack references.
    b.strings = [s if s.lower().startswith("pack/") else rename(s) for s in b.strings]
    if CAMPAIGN_CONTEXT in b.strings:
        b.strings[b.strings.index(CAMPAIGN_CONTEXT)] = "$/M3D/Scene/" + UB_CONTEXT
    if "TMapInfoGeneratorInfo" in a.classes:
        raw, _ = unpack_ndf(emit(b))
        assert raw.count(b"CameraMoverCoC") == 1
        return pack_ndf(raw.replace(b"CameraMoverCoC", b"CameraMoverUB4"))
    return emit(b)


def launch_script(data, *, victory_events=False):
    """Recompose a short straight-line module against the local game's symbol tables."""
    raw = zlib.decompress(data[28:])
    size = u32(raw, 18)
    assert size in (36655, 28348) and raw[17:18] == b"s"
    code = raw[22 : 22 + size]
    assert code[26289:26292] == struct.pack("<BH", 90, 759)
    false = code[5823:5826]
    empty = code[25368:25371]
    assert false == struct.pack("<BH", 101, 168) and empty == struct.pack("<BH", 103, 0)
    launch = 34599 if size == 36655 else 26292
    module = b"".join(
        [
            code[:156],  # imports
            code[5811:5841],
            code[5841:5844] if victory_events else false,
            code[5844:5850],  # max turn, no units and points remain disabled
            code[12867:13053],  # player Pacte / AI Otan
            code[9045:9105],  # two wait-for-end-turn actions
            code[22302:22320],
            code[22323:22326],
            code[22329:22332],
            struct.pack("<BH", 103, 2),
            code[22344:22350],  # repeat both waits forever
            code[12819:12834],  # loading done action
            code[25254:25272],
            code[25275:25278],
            code[25218:25221],
            struct.pack("<BH", 103, 2),
            code[25284:25290],  # finish loading before waits
            code[25290:25359],
            code[25359:25380],
            struct.pack("<BH", 103, 2),  # post-init camps only
            code[25839:25842],
            empty,
            code[26280:26292],  # no map-specific event tags
            code[launch : launch + 9],
            code[-4:],
        ]
    )
    new = raw[:18] + integer(len(module)) + module + raw[22 + size :]
    return data[:8] + struct.pack(">I", len(new)) + data[12:28] + zlib.compress(new, 9)


def check_inputs():
    if sha(GAME / "WarGame3.exe") != ENGINE:
        raise ValueError("Unrecognized game camera version")
    for path, expected in (SOURCES | OVERLAY_INPUTS).items():
        if sha(path) != expected:
            raise ValueError(f"Unrecognized input: {path}")


def prepare_terrain(plan, force=False):
    from terrain import art_key, build_map

    stamp = WORK / "terrain.sha256"
    if force or not (WORK / MAP.name).exists() or not stamp.exists() or stamp.read_text() != art_key(plan):
        stamp.unlink(missing_ok=True)
        build_map(Edat(GAME / MAP.parent / (OLD + "_v11.dat")), WORK / MAP.name, WORK, plan)


def build(plan=None):
    import taipei
    from project import template

    check_inputs()
    if plan is None:
        plan = template()
    prepare_terrain(plan)
    ndf, data, scripts, loc, stock = [Edat(p) for p in SOURCES]
    tier = DIST / TIER
    tier.mkdir(parents=True, exist_ok=True)
    (DIST / MAP).parent.mkdir(parents=True, exist_ok=True)
    files = {MENU: menu(ndf.get(MENU))}
    for key in ndf.entries:
        if key.endswith("\\mapinfo.ndfbin"):
            files[key] = register(ndf.get(key))
        if OLD.lower() in key:
            files[rename(key)] = branch(ndf.get(key))
    assert len(files) == 24
    files[CAMERA] = campaign_camera(ndf.get(CAMERA))
    files[SCENE] = campaign_postprocess(ndf.get(SCENE))
    taipei.inject(files, ndf)
    scenes = {rename(k): data.get(k) for k in data.entries if OLD.lower() in k}
    scene = next(k for k in scenes if k.endswith("leveldesign.scenario"))
    dev = next(
        k
        for k in stock.entries
        if OLD.lower() in k and "\\dev\\" in k and k.endswith("leveldesignlocalisation.dic")
    )
    # Additional internal labels and valid land map references. Only read
    # the donor. All new records and localisations live under CampDyn_UB.
    donor = "campdyn_2nd_korean_war"
    terrain = Edat(WORK / MAP.name)
    if struct.unpack_from("<2f", terrain.get(r"output\highdef.tms"), 584) != (
        GRID,
        GRID,
    ):
        raise ValueError("Rebuild terrain first")
    image = terrain.get(r"output\heightfieldhighdef.tgv_pc")
    field = np.frombuffer(zlib.decompress(image[image.index(b"ZIPO") + 8:]), "<u2").reshape(3840, 3840)
    if field.max() <= 12100:
        raise ValueError("Rebuild terrain with elevation data first")
    sector_names = {}
    scenes[scene], names = opening(
        scenes[scene],
        WORK,
        stock.get(dev),
        data.get(scene.replace(NEW.lower(), donor)),
        stock.get(dev.replace(OLD.lower(), donor)),
        field, plan, sector_names,
    )
    from formation_build import apply_groups

    group_names = apply_groups(files, plan, sector_names)
    create(tier / "NDF_Win.dat", files, BASE / "131544/NDF_Win.dat")
    from spatial import spatial_index

    index = next(k for k in scenes if "campagnedynamiquezone" in k)
    scenes[index] = spatial_index(scenes[index], scenes[scene], strategic_plan(plan)[1])
    assert len(scenes) == 14
    create(tier / "DataMap.dat", scenes, PC / "48574/DataMap.dat")
    lang = {rename(k): a.get(k) for a in [stock, scripts] for k in a.entries if OLD.lower() in k}
    for key in lang:
        if key.endswith("effetmap.xyz"):
            lang[key] = launch_script(lang[key])
        if key.endswith("leveldesignlocalisation.dic") and "deprecated" not in key:
            lang[key] = localisation(lang[key], names, "\\tc\\" in key)
    for key in stock.entries:
        if group_names and key.endswith("\\battlegroup.dic") and "deprecated" not in key:
            lang[key] = localisation(stock.get(key), group_names, "\\tc\\" in key)
    for key in loc.entries:
        if not key.endswith(r"localisation\maps.dic"):
            continue
        values = {TOKENS[k]: v[int("\\tc\\" in key)].encode("utf-16-le") for k, v in TEXT.items()}
        lang[key] = extend_dictionary(loc.get(key), values, {})
        assert dictionary(lang[key]) == {**dictionary(loc.get(key)), **values}
    assert sum(k.endswith("effetmap.xyz") for k in lang) == 2
    video = next(k for k in stock.entries if k.endswith("videomappack.dic"))
    dic = stock.get(video)
    assert dic[:12] == b"DICV" + integer(1, 5)
    lang[video] = (
        dic[:8]
        + integer(6)
        + dic[12:]
        + hashlib.md5(rb"assets\videos\campagne\ub.wmv").digest()
        + integer(1280, 960, 0)
    )
    taipei.add_labels(lang, Edat(UNITS))
    create(tier / "ZZ_Win.dat", lang, BASE / "116084/130278/ZZ_Win.dat")
    shutil.copyfile(WORK / MAP.name, DIST / MAP)
    empty = PC / "130278/131544/Data.dat"
    assert not Edat(empty).entries
    create(tier / "Data.dat", briefing(WORK), empty)
    taipei.textures(tier / "ZZ_4.dat")
    for name in ["ZZ_1", "ZZ_2", "ZZ_3a", "ZZ_3b"]:
        shutil.copyfile(empty, tier / (name + ".dat"))
    packs = [MAP.as_posix()] + [
        TIER + "/" + name + ".dat"
        for name in (
            "NDF_Win",
            "DataMap",
            "ZZ_Win",
            "Data",
            "ZZ_1",
            "ZZ_2",
            "ZZ_3a",
            "ZZ_3b",
            "ZZ_4",
        )
    ]
    assert set(packs) == {p.relative_to(DIST).as_posix() for p in DIST.rglob("*.dat")}
    (DIST / "mod.json").write_text(
        json.dumps(
            dict(
                name=MOD,
                version="0.1",
                delivery="append",
                built_from_revision="131544",
                packs=packs,
            ),
            indent=2,
        )
    )
    subprocess.run([str(Path(__file__).with_name("camera.cmd").resolve())], check=True, cwd=WORK)
    state = {k: sha(DIST / k) for k in packs + ["mod.json", PLUGIN]}
    (WORK / "build.json").write_text(json.dumps(state, indent=2))
    (WORK / "built-project.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    print("Verified menu, load transactions, language and map archives", state)


def check_unit_overlay(folder, ndf, units):
    """The appended tier shadows the complete gameplay member and unit dictionaries."""
    import taipei
    import battle_roster

    gameplay = Edat(folder / TIER / "NDF_Win.dat")
    # A pre-RD0562 installation can be the source of a one-time migration.
    if battle_roster.KEY in gameplay.entries:
        battle_roster.check(gameplay, Edat(ndf))
    script = next(k for k in gameplay.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    expected = taipei.pawn_exports(taipei.gameplay(Edat(ndf).get(taipei.GFX)), gameplay.get(script))
    import briefings
    if briefings.enabled(gameplay.get(taipei.GFX)):
        expected = briefings.register(expected)
    if gameplay.get(taipei.GFX) != expected:
        raise ValueError("Campaign gameplay would shadow a different unit build")
    labels = {}
    taipei.add_labels(labels, Edat(units))
    localised = Edat(folder / TIER / "ZZ_Win.dat")
    for key, expected in labels.items():
        if localised.get(key) != expected:
            raise ValueError(f"Campaign unit dictionary is stale: {key}")


def deploy(restore):
    if not __debug__:
        raise RuntimeError("Installation needs Python validation enabled")
    if "wargame3.exe" in subprocess.check_output(
        ["tasklist", "/FI", "IMAGENAME eq WarGame3.exe"]
    ).lower().decode("ascii", "ignore"):
        raise RuntimeError("Close the game first")
    before = WORK / "order.original"
    record = WORK / "installed.json"
    if not before.exists():
        assert not TARGET.exists() and not restore
        assert ORDER.read_text().splitlines() == [BASE.name]
        before.write_bytes(ORDER.read_bytes())
    enabled = before.read_bytes().rstrip() + b"\r\n" + MOD.encode() + b"\r\n"
    if ORDER.read_bytes() not in (enabled, before.read_bytes()):
        raise ValueError("Load order changed independently")
    if restore:
        ORDER.write_bytes(before.read_bytes())
        assert ORDER.read_bytes() == before.read_bytes()
        print("Restored previous load order, overlay inactive")
        return
    check_inputs()
    check_unit_overlay(DIST, BASE / "131544/NDF_Win.dat", UNITS)
    previous = json.loads(record.read_text()) if record.exists() else {}
    state = json.loads((WORK / "build.json").read_text())
    for name, h in state.items():
        dest = TARGET / name
        if not dest.resolve().is_relative_to(TARGET.resolve()) or dest.resolve() == TARGET.resolve():
            raise ValueError(f"Unexpected manifest path: {name}")
        assert sha(DIST / name) == h
        if dest.exists() and sha(dest) not in [previous.get(name), h]:
            raise ValueError(f"Unexpected local change: {dest}")
    for name, h in state.items():
        dest = TARGET / name
        if dest.exists() and sha(dest) == h:
            continue
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(DIST / name, dest)
        assert sha(dest) == h
    record.write_text(json.dumps(state, indent=2))
    ORDER.write_bytes(enabled)
    assert ORDER.read_bytes() == enabled
    print("Enabled", TARGET)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["terrain", "build", "install", "restore"])
    parser.add_argument("--project", type=Path, help="编辑器地图项目，适用于 terrain 和 build")
    args = parser.parse_args()
    action = args.action
    WORK.mkdir(exist_ok=True, parents=True)
    if action in ("terrain", "build"):
        from project import check, template

        plan = check(json.loads(args.project.read_bytes())) if args.project else template()
        if action == "terrain":
            prepare_terrain(plan, force=True)
        else:
            build(plan)
    else:
        deploy(action == "restore")
