"""Author the port deployments in native coastline coordinates (one-off migration)."""

import math

import numpy as np

import entry_roads
import project
import tactical


# Each approach is keyed by its actual neighbour. The first marker is the
# strategic entry, then the sector outline, then tail -> tip for each corridor.
# The sea corridor is independent of the land starting point in a port sector.
PORTS = {
    "z18": (  # Keelung. The eastern approach reaches the mouth of the river.
        "Keelung Harbor",
        {
            "z3458424cc2": dict(
                start=(5340, 2350),
                ring=[(3780, 1930), (4300, 1340), (5470, 1510), (5870, 2050),
                      (5560, 2620), (4960, 2980), (4210, 3060), (3780, 2730)],
                air=((6040, 910), (5340, 2220)),
                sea=((4550, 700), (4470, 2620)),
            ),
            "z25": dict(
                start=(1340, 8130),
                ring=[(520, 7570), (720, 7100), (1270, 7000), (1570, 7340),
                      (1900, 7420), (2270, 8160), (2040, 8620), (990, 8530),
                      (760, 8030), (460, 7920)],
                air=((125, 8530), (1140, 8080)),
                ground=((780.1, 7265.4), (1530.8, 7369.2)),
            ),
            "zab6c1cc359": dict(
                start=(2820, 7000),
                ring=[(2080, 5430), (3120, 5180), (3670, 5840), (3580, 6640),
                      (3270, 7360), (2600, 7490), (2200, 7040), (2350, 6390)],
                air=((1080, 4840), (2340, 5870)),
                ground=((2613, 6817.3), (3050.9, 6809.5)),
                sea=((2700, 4120), (2590, 5990)),
            ),
            "z5785408646": dict(
                start=(7490, 7110),
                ring=[(5150, 4380), (5840, 4370), (6240, 4780), (6560, 5600),
                      (7390, 5360), (8060, 5710), (8000, 6730), (7650, 7370),
                      (6910, 7400), (6500, 6830), (6390, 6010), (5600, 5650)],
                air=((9140, 7450), (7580, 6540)),
                ground=((7673.9, 7431.9), (7079.6, 6996.6)),
                sea=((4350, 4360), (5400, 4580)),
            ),
        },
        [
            ("核心防区", (3970, 7610),
             [(3060, 7900), (3500, 7330), (4390, 7210), (4780, 7610),
              (4640, 8370), (4300, 8720), (3390, 8560)]),
        ],
    ),
    "z12": (  # Kaohsiung. Quays, inner city and southern rail approaches.
        "Kaohsiung Harbor",
        {
            "zf3c037e171": dict(
                start=(670, 6770),
                ring=[(190, 6330), (490, 5610), (1290, 5650), (1570, 6120),
                      (1300, 6700), (680, 7090), (240, 7030)],
                air=((90, 7790), (630, 6570)),
                sea=((515, 4780), (960, 6020)),
            ),
            "z10": dict(
                start=(7880, 3450),
                ring=[(7310, 2760), (8110, 2220), (8350, 910), (9260, 870),
                      (9380, 1630), (8980, 2430), (9140, 3160), (8510, 3790),
                      (7510, 3970), (6950, 3560)],
                air=((9020, 2160), (7940, 2960)),
                ground=((8946.2, 3645.7), (7611.7, 3853.3)),
                sea=((8670, 200), (8850, 1310)),
            ),
            "z11": dict(
                start=(3510, 5990),
                ring=[(1580, 5160), (2160, 4660), (3110, 4810), (3830, 5230),
                      (3950, 5940), (3440, 6920), (2720, 6750), (1900, 6130)],
                air=((1240, 5420), (3140, 5940)),
                ground=((3037.4, 7064.2), (3446.4, 6505.5)),
                sea=((910, 4300), (2390, 5230)),
            ),
            "z13": dict(
                start=(2930, 8330),
                ring=[(1440, 7860), (2080, 7390), (2810, 7270), (3310, 7540),
                      (3640, 8280), (3270, 8840), (2310, 9010), (1820, 8550)],
                air=((1820, 9720), (2490, 8260)),
                ground=((2734.5, 9130.5), (3257.3, 7918.6)),
                sea=((1580, 8390), (1910, 7760)),
            ),
        },
        [
            ("港区核心", (4850, 5810),
             [(4170, 5510), (4690, 5010), (5320, 5160), (5660, 5900),
              (5210, 6510), (4780, 6750), (4130, 6140)]),
            ("市区核心", (6510, 5160),
             [(5630, 4660), (6360, 4240), (7000, 4400), (7360, 5170),
              (7010, 5590), (6220, 5740), (5990, 5390)]),
            ("南部核心", (6500, 7340),
             [(5550, 7280), (5880, 6600), (6870, 6290), (7310, 6780),
              (7080, 7530), (6310, 7990), (5630, 7870)]),
        ],
    ),
    "zab6c1cc359": (  # Tamsui. Keep the two banks and the sea lane distinct.
        "Tamsui Estuary",
        {
            "zb4e77879b4": dict(
                start=(4400, 2030),
                ring=[(3230, 1610), (3930, 1120), (4980, 1360), (5230, 2080),
                      (4790, 2970), (3790, 2790), (3210, 2340)],
                air=((3040, 530), (3840, 2150)),
                sea=((4620, 210), (4700, 2440)),
            ),
            "z25": dict(
                start=(8240, 8380),
                ring=[(7620, 7360), (8480, 7380), (9290, 8040), (9120, 9090),
                      (8470, 9300), (7910, 9130), (7650, 8570)],
                air=((9570, 9340), (8590, 8190)),
                ground=((8828.6, 9103.1), (7913.1, 8821.9)),
            ),
            "z7a7e1e4542": dict(
                start=(3810, 7890),
                ring=[(2090, 6240), (2700, 5730), (3440, 5990), (3830, 6730),
                      (4220, 7790), (3670, 8410), (2930, 7980), (2350, 7350)],
                air=((2130, 8830), (3010, 7650)),
                ground=((2048.2, 7284.6), (3289.7, 6898.4)),
                sea=((1400, 5500), (2690, 6330)),
            ),
            "z18": dict(
                start=(8270, 4870),
                ring=[(5940, 3570), (6910, 3440), (7590, 3610), (8360, 3530),
                      (8840, 4390), (8500, 5200), (7250, 5040), (6750, 4840),
                      (6240, 4610)],
                air=((9400, 4660), (8010, 4690)),
                ground=((8398.9, 4222.7), (7313.6, 4115.7)),
                sea=((5140, 3950), (6480, 4450)),
            ),
        },
        [
            ("南岸核心", (4980, 5530),
             [(4600, 5450), (5390, 4820), (6010, 4780), (6620, 5520),
              (6550, 6150), (5720, 6400), (4830, 6250)]),
            ("北岸核心", (7860, 5940),
             [(7060, 5700), (7390, 5350), (8000, 5460), (8530, 5970),
              (8320, 6540), (7770, 6770), (7400, 6510)]),
        ],
    ),
}


def _layout(plan, zone, spec):
    title, approaches, cores = spec
    battle = zone["battle"]
    m = tactical.maps()[battle["map"]]
    if m["english"] != title:
        raise ValueError(f"{zone['name']} requires {title}")
    scale = np.array(tactical.dimensions(m["root"])) / 10000
    links = project.battle_links(plan, zone["id"])
    areas = [a.copy() for a in battle["areas"] if a["link"]]
    if {a["link"] for a in areas} != set(links) or {v[1] for v in links.values()} != set(approaches):
        raise ValueError(f"Unexpected approaches at {zone['name']}")
    center = np.mean([c[1] for c in cores], axis=0)
    spawns = []

    def mark(area, kind, xy, tail=None, **kwargs):
        delta = ((np.array(xy) - tail) if tail is not None else (center - xy)) * scale
        heading = round(math.degrees(math.atan2(delta[1], delta[0]))) % 360
        if tail is not None:
            kwargs["tail"] = list(tail)
        spawns.append(dict(id=f"s{len(spawns)}", area=area["id"], kind=kind, xy=list(xy),
                           angle=heading, **kwargs))

    def staff(area, at, land=True):
        x, y = at
        mark(area, "command", (x + 85, y + 95))
        if land:
            mark(area, "fob", (x + 105, y - 100))

    for area in areas:
        src = approaches[links[area["link"]][1]]
        area["polygon"] = list(map(list, src["ring"]))
        mark(area, "start", src["start"])
        staff(area, src["start"], "ground" in src)
        for kind in ("air", "ground", "sea"):
            if kind in src:
                tail, head = src[kind]
                mark(area, kind, head, tail)
    for n, (name, at, ring) in enumerate(cores):
        points = 4 if len(cores) == 1 else (3 if n == 0 else 2)
        area = dict(id=f"a{len(areas)}", name=name, link="", points=points, polygon=list(map(list, ring)))
        areas.append(area)
        mark(area, "alamo", at, alamoPriority=n if len(cores) > 1 else 1)
        staff(area, at)

    result = dict(battle, areas=areas, spawns=spawns)
    if not all(entry_roads.snap_layout(result).values()):
        raise ValueError(f"Road access changed at {zone['name']}")
    project.check_battle(dict(zone, battle=result))
    return result


def apply(plan):
    zones = {z["id"]: z for z in plan["zones"]}
    revised = {key: _layout(plan, zones[key], spec) for key, spec in PORTS.items()}
    for key, battle in revised.items():
        zones[key]["battle"] = battle
