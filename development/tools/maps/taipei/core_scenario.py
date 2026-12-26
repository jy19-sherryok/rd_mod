"""Build an independent six-player conquest scenario using the stock editor schemas."""

import json
import math
import uuid
from bake import CASES, LARGE, IMPORT, GAME, OUT, AREA, NAME as LEVEL, KEY
from edat_create import create
from ndf_source import Builder, unpack
from scenario_io import Edat, Ndf
import shoreline_scenario as codec

NAME = KEY + "_3v3"
WORLD = tuple(c * 655360 for c in CASES)
CASE = 1310720 / 17600
WEST = (1720, 7600)
EAST = (22300, 4850)
HOMES = [("West", (220, 6600, 3060, 8600), 0), ("East", (20730, 3850, 23570, 5850), 1)]
ZONES = [("Songshan", (11935, 3720, 15155, 5080), 2)]
ENTRIES = [
    ("Taipei_LandA", "ReinforcementLocation", (80, WEST[1]), WEST),
    ("Taipei_LandB", "ReinforcementLocation", (23720, EAST[1]), EAST),
    ("Taipei_AirA", "AerialCorridor", (80, 8200), (1720, 8200)),
    ("Taipei_AirB", "AerialCorridor", (23720, 4250), (22300, 4250)),
]
PLAY = (20, 0, 23780, 17240)
SEA = []
if AREA != "taipei":
    if AREA == "kinmen":
        WEST, EAST = (7790, 10060), (19350, 8740)
        HOMES = [
            ("Lieyu", (3630, 8840, 9020, 11700), 0),
            ("East", (18200, 7600, 22900, 10300), 1),
        ]
        ZONES = [
            ("Jincheng", (10800, 9180, 13300, 11200), 1),
            ("Shangyi", (13500, 8800, 15700, 10300), 2),
            ("Taiwu", (16100, 6930, 18100, 8870), 1),
        ]
        SEA = [(5310, 9220, 0.0), (21500, 8200, math.radians(120))]
    elif AREA == "penghu-core":
        WEST, EAST = (7270, 10030), (16410, 9300)
        HOMES = [
            ("Xiyu", (3050, 8680, 8300, 11700), 0),
            ("Huxi", (15180, 8080, 21200, 11100), 1),
        ]
        ZONES = [
            ("Baisha", (10200, 2980, 12800, 4780), 1),
            ("Zhongtun", (12420, 6320, 14340, 7920), 2),
            ("Magong", (10270, 8850, 12810, 10610), 1),
        ]
        SEA = [(4480, 9120, 0.0), (19600, 8980, math.pi)]
    elif LARGE:
        plan = json.loads((OUT / "deployment.json").read_bytes())
        WEST, EAST = plan["anchors"]
        HOMES, ZONES, SEA = plan["homes"], plan["zones"], plan["sea"]
    else:
        raise ValueError(AREA)
    ENTRIES = []
    for tag, (x, y), d in [("A", WEST, 1), ("B", EAST, -1)]:
        ENTRIES.extend(
            [
                (
                    LEVEL + "_Land" + tag,
                    "ReinforcementLocation",
                    (x - 120 * d, y),
                    (x + 120 * d, y),
                ),
                (
                    LEVEL + "_Air" + tag,
                    "AerialCorridor",
                    (x - 700 * d, y + 320),
                    (x + 350 * d, y + 320),
                ),
            ]
        )
BASE = GAME / "Data/PC/193438/Scenarios"
OUTDIR = IMPORT / "scenario"


def xy(x, y, *, large=LARGE):
    if large:
        return [(x + 250) * 2621440 / 24300, (y + 180) * 1966080 / 17600]
    return [(x + 1300) * CASE, (y + 180) * CASE]


def guid(name):
    return (
        26,
        uuid.uuid5(uuid.NAMESPACE_URL, KEY.replace("_", "-") + "/" + name).bytes,
    )


def definitions():
    files = {}
    original = Edat(BASE / (codec.OLD + "_Definition.dat"))
    for name in original.entries:
        if not name.endswith(".ndfbin"):
            continue
        n = Ndf(unpack(original.get(name)))
        if "/MapConfiguration/" in name:
            n = Ndf(n.patch({0: {"DefaultNbSlotsOpened": 6}}))
        b = Builder(n)
        b.objects = list(n.objects)
        b.strings = [
            s.replace(codec.OLD, NAME).replace("_2x2_Tension", LEVEL) for s in n.strings
        ]
        if "/ScenarioInfo/" in name:
            start, end = n.read(0)[1]["GUID"]
            raw = bytearray(b.objects[0])
            at = start - n.object_offsets[0]
            raw[at : at + end - start] = b.encode(guid(NAME))
            b.objects[0] = bytes(raw)
        files[name.replace(codec.OLD, NAME)] = b.emit()
    return files


def build():
    # Reuse the earlier editor serializers in this process, with coordinates in Taipei metres.
    codec.WORK = OUT / "scenario-input"
    codec.HOMES = HOMES
    codec.ENTRIES = ENTRIES
    codec.ZONES = ZONES
    codec.home_anchor = lambda i: (WEST, EAST)[i]
    codec.guid = guid
    codec.v2 = lambda x, y: (33, xy(x, y))
    codec.v3 = lambda x, y, z=0: (11, xy(x, y) + [z])
    source = Edat(BASE / (codec.OLD + "_Details.dat"))
    sub = codec.WORK / "scenario-compiled"
    sub.mkdir(parents=True, exist_ok=True)
    src = {k: source.get(k) for k in source.entries}
    (codec.WORK / "original-scenario-items.ndfbin").write_bytes(
        unpack(src["Items.sav"])
    )
    for key in ["DeploymentZone", "CommandZone", "PlayableZone", "LevelDesign"]:
        (sub / (key + ".ndfbin")).write_bytes(unpack(src["out/" + key + ".ndfbin"]))
    src["Items.sav"] = codec.editor_items(PLAY)
    src["out/DeploymentZone.ndfbin"] = codec.zones("DeploymentZone", HOMES)
    src["out/CommandZone.ndfbin"] = codec.zones("CommandZone", ZONES)
    src["out/PlayableZone.ndfbin"] = codec.zones(
        "PlayableZone", [("Playable", PLAY, 0)]
    )
    src["out/LevelDesign.ndfbin"] = codec.leveldesign()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for name, files in [("Definition", definitions()), ("Details", src)]:
        create(OUTDIR / (NAME + "_" + name + ".dat"), files, codec.SEED, flat=True)
    plan = dict(slots=6, homes=HOMES, command=ZONES, entries=ENTRIES, world=WORLD)
    if SEA:
        plan["maritime"] = SEA
    (OUT / "scenario.json").write_text(json.dumps(plan, indent=2))
    print(OUTDIR)


if __name__ == "__main__":
    build()
