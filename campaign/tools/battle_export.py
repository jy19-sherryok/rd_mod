"""Campaign-only tactical scenarios. Keep stock and skirmish resources immutable."""

import hashlib
import math
import struct
import sys
import zlib
from functools import lru_cache
from uuid import uuid5, NAMESPACE_URL

import numpy as np
from scipy import ndimage
import business as ub
import tactical as t
import project
import opening
import battle_preview
import entry_roads
from spatial import encode_triangles
from formats import replace_sections
from scenario_io import read_areas, Scenario, align_scenario, verify_scenario

# Native conquest terrain for districts without a dedicated local map.
INLAND = {
    "三明": "_3x3_Muju", "南投": "_3x3_Montagne_1", "江西": "_2x3_Tohoku",
    "莆田": "_3x3_Chongju", "南平": "_3x2_Sangju", "龙岩": "_2x3_Montagne_1",
    "新北西": "_3x3_Highway", "关岛": "_3x3_Marine_3_Terrestre",
}
SHORES = {
    "_2x2_port_Wonsan": "新竹 台中 花莲 厦门 宁德".split(),
    "_3x2_Boryeong": "广东 彰化 嘉义 宜兰 福州 新北东".split(),
    "_5x3_Marine_1": "桃园 浙江 屏东 泉州".split(),
    "_3x3_Marine_3": "苗栗 云林 台东 漳州 巴丹北岛 夏威夷".split(),
    "_3x3_Marine_2": "巴丹南岛 西表·石垣 宫古岛 绿岛 兰屿".split(),
}
MARINE = ["_4x4_Marine_4", "_4x4_Marine_9", "_4x4_Marine_10", "_4x4_Marine_7"]
MIXED = "IsPlayableWithNavalUnitsAndTerrestrialUnits"


def path(z):
    return "WG3_CampDyn_UBT_" + z["id"]


def guid(z):
    return uuid5(NAMESPACE_URL, "unfinished-business/battle/" + z["id"])


@lru_cache(None)
def terrain(root):
    # Read the same L16 field the tactical map actually mounts. Keep a
    # decimated grid for entry selection, not a copy of the entire archive.
    import mmap

    with t.world_file(root).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        h = ub.Edat(t.Buffer(data)).get(r"output\heightfieldhighdef.tgv_pc")
    w, height = struct.unpack_from("<II", h, 8)
    pixels = np.frombuffer(zlib.decompressobj().decompress(h[h.index(b"ZIPO") + 8 :]), "<u2").reshape(
        height, w
    )
    return pixels[::4, ::4].copy()


def sample(root, xy):
    a = terrain(root)
    coords = np.asarray(xy).reshape(-1, 2) / t.dimensions(root) * a.shape[::-1]
    return ndimage.map_coordinates(a, coords.T[::-1], order=1, mode="nearest") * (215000.0 / 65535)


@lru_cache(None)
def sites(root, water):
    a = terrain(root)
    if water:
        valid = a < 500 if root.startswith("map_") else a < 8000
        labels, n = ndimage.label(valid)
        assert n
        valid = labels == np.bincount(labels.ravel())[1:].argmax() + 1
    else:
        valid = a > 2730 if root.startswith("map_") else a > 9900
    clearance = ndimage.distance_transform_edt(valid)
    y, x = np.mgrid[950:9100:125, 950:9100:125]
    cy, cx = (y * a.shape[0] // 10000, x * a.shape[1] // 10000)
    d = clearance[cy, cx] * 10000 / max(a.shape)
    slope = (ndimage.maximum_filter(a, 21) - ndimage.minimum_filter(a, 21))[cy, cx]
    ok = d > 230
    return np.stack((x[ok], y[ok]), axis=1), np.minimum(d[ok], 700) - np.minimum(slope[ok], 1500) * 0.18


def layout(plan, z, m):
    sea = z["terrain"] == "sea"
    root = m["root"]
    routes = project.battle_links(plan, z["id"])
    byid = {v["id"]: v for v in plan["zones"]}
    areas = []
    spawns = []
    centres = []

    def place(link, water, vector, title, central=False, objective=False):
        points, quality = sites(root, water)
        offset = points - 5000
        distance = np.linalg.norm(offset, axis=1)
        score = quality.copy()
        if central:
            score -= distance * 0.9
        else:
            score += offset @ vector * 0.85 + distance * 0.2
        if centres:
            gap = np.min(np.max(abs(points[:, None] - np.asarray(centres)), axis=2), axis=1)
            score += np.minimum(4100, gap) * (0.55 if central else 0.72)
            score[gap < 1475] = -np.inf
        if objective and not np.isfinite(score).any():
            # A small island can lack room for an optional second inland objective.
            return
        assert np.isfinite(score).any(), (z["name"], title)
        x, y = map(int, points[score.argmax()])
        centres.append((x, y))
        a = "a" + str(len(areas))
        w = 660 if not objective else 530
        poly = [
            [x - w + 110, y - w],
            [x + w - 110, y - w],
            [x + w, y - w + 110],
            [x + w, y + w - 110],
            [x + w - 110, y + w],
            [x - w + 110, y + w],
            [x - w, y + w - 110],
            [x - w, y - w + 110],
        ]
        areas.append(
            dict(
                id=a,
                name=title,
                polygon=poly,
                link=link,
                points=2 if objective else (4 if central else 3),
            )
        )
        if objective:
            return
        angle = (
            round(
                math.degrees(
                    math.atan2((5000 - y) * t.dimensions(root)[1], (5000 - x) * t.dimensions(root)[0])
                )
            )
            % 360
        )

        def spawn(kind, dx, dy):
            spawns.append(
                dict(id="s" + str(len(spawns)), area=a, kind=kind, xy=[x + dx, y + dy], angle=angle)
            )

        spawn("alamo" if central else "start", 0, 0)
        spawn("command", 85, 95)
        if not water:
            spawn("fob", 105, -100)
        if central and any(plan["links"][n-1]["ground"] or plan["links"][n-1]["kind"] == "sea"
                           for n, _ in routes.values()):
            return
        spawn("air", -95, -110)
        spawn("sea" if water else "ground", -110, 110)

    tasks = []
    for k, (j, other) in routes.items():
        edge = plan["links"][j - 1]
        direction = np.subtract(edge["xy"], z["center"])
        if np.linalg.norm(direction) < 1:
            direction = np.subtract(byid[other]["center"], z["center"])
        direction = direction / max(1, np.linalg.norm(direction))
        tasks.append((k, sea or edge["kind"] == "coast", direction, project.entry_name(edge, byid[other]["name"])))
    # Allocate the scarcer coastline entries first. Unlinked air-only
    # neighbours never receive a fictitious road or sea reinforcement.
    for task in sorted(tasks, key=lambda a: not a[1]):
        place(*task)
    place("", sea, None, "核心防区", True)
    if len(areas) < 4:
        place("", sea, None, "中央目标", True, True)
    return dict(map=m["id"], areas=areas, spawns=spawns)


def allocate(plan):
    """Migrate old borrowed maps once. Keep hand edits on matching or stock terrain."""
    from battle_layout import fit
    from coast_entries import approach

    maps = t.maps()
    stock = {m["path"]:m for m in maps.values() if m.get("conquest")}
    imports = {m["title"]:m for m in stock.values() if m["root"].startswith("map_")}
    zones = {z["id"]:z for z in plan["zones"]}
    for i, z in enumerate(plan["zones"]):
        b = z.get("battle")
        name = z["name"]
        current = maps[b["map"]] if b else None
        routes = project.battle_links(plan, z["id"])
        if b:
            removed = {a["id"] for a in b["areas"] if a["name"] == "近海目标" and not a["link"]}
            b["areas"] = [a for a in b["areas"] if a["id"] not in removed]
            b["spawns"] = [s for s in b["spawns"] if s["area"] not in removed]
            for a in b["areas"]:
                if a["link"] in routes:
                    n, other = routes[a["link"]]
                    edge = plan["links"][n-1]
                    if project.amphibious_edge(edge):
                        a["name"] = project.entry_name(edge, zones[other]["name"])
            if t.allowed(current, name) and (current.get("conquest") or current["path"] == t.TANCHON):
                continue
        if z["terrain"] == "sea":
            root = current["root"] if current else MARINE[i % len(MARINE)]
            m = stock[root]
        elif name in t.LOCAL_MAPS:
            m = imports[t.LOCAL_MAPS[name]]
        elif name in INLAND:
            m = stock[INLAND[name]]
        else:
            m = stock[next(k for k, names in SHORES.items() if name in names)]
        if b and current["root"] == m["root"]:
            b["map"] = m["id"]
            continue
        if not b:
            b = z["battle"] = layout(plan, z, m)
        b["map"] = m["id"]
        # Keep the binding, points, order and marker types, but fit the shapes
        # and marker positions to actual navigable surfaces on the new terrain.
        fit(b)
        for s in b["spawns"]:
            s.pop("crossScale", None)
            s.pop("tail", None)
            if s["kind"] == "sea":
                head = np.array(s["xy"])
                tail = approach(m["root"], head).round(2)
                s["tail"] = tail.tolist()
                dx, dy = (head-tail)*t.dimensions(m["root"])
                s["angle"] = round(math.degrees(math.atan2(dy,dx))) % 360
        project.check_battle(z)
    # The legacy fixed-length land entry can project offshore or beyond the
    # smaller replacement map. Never override a hand-drawn generation point.
    for z in plan["zones"]:
        b = z["battle"]
        root = maps[b["map"]]["root"]
        size = np.array(t.dimensions(root))
        for s in b["spawns"]:
            if s["kind"] != "ground" or "tail" in s:
                continue
            head = np.array(s["xy"])
            old = t.entry_tail(dict(Position=head*size/10000, Rotation=math.radians(s["angle"])), size)
            if min(old) >= 0 and max(old) <= 10000 and sample(root,old*size/10000)[0] > (
                    2601 if root.startswith("map_") else 9820) * 215000 / 65535:
                continue
            tail = approach(root,head,False).round(2)
            s["tail"] = tail.tolist()
            dx,dy = (head-tail)*size
            s["angle"] = round(math.degrees(math.atan2(dy,dx))) % 360
    return project.check(plan)


def design(plan, z, m):
    import shapely as sh
    from shapely.affinity import scale

    battle = z["battle"]
    project.check_battle(z)
    cores = project.alamo_priorities(battle)
    spawns = entry_roads.exported(battle)
    root = m["root"]
    source = t.scenario(m["path"])
    # CN_1 supplies both kinds of start and the optional AlamoPriority field.
    template = t.scenario("WG3_CampDyn_CN_1").ndf
    b = opening.Builder(template)
    kinds = {v: k for k, v in t.SPAWNS.items()}
    ranks = {
        (template.cls(i)[17:], template.read(i)[0].get("RenfortName") == "Alamo"):
        template.read(i)[0]["Ranking"]
        for i in range(len(template.objects))
        if template.cls(i).startswith("TGameDesignAddOn_")
    }
    size = np.array(t.dimensions(root)) / 10000
    links = project.battle_links(plan, z["id"])
    bound = {v["id"]: v["link"] for v in battle["areas"] if v["link"]}
    if set(bound.values()) != set(links) or set(bound) != {
        s["area"] for s in battle["spawns"] if s["kind"] == "start"
    }:
        raise ValueError(z["name"] + " 的战略出口与入口出生点未一一绑定")
    if not bound and not cores:
        raise ValueError(z["name"] + " 没有可用的入口或中央出生点")
    cams = [
        source.ndf.read(i)[0]["WarmupCamPath"]
        for i in range(len(source.ndf.objects))
        if source.ndf.cls(i).endswith("StartingPoint") and "WarmupCamPath" in source.ndf.read(i)[0]
    ]

    def world(xy):
        point = np.array(xy) * size
        return [*point, sample(root, point)[0]]

    items = []
    for s in spawns:
        extra = {}
        kind = kinds.get(s["kind"], "TacticalStartingPoint")
        if s["kind"] in ("start", "alamo"):
            road = "Link_" + str(links[bound[s["area"]]][0]) if s["kind"] == "start" else "Alamo"
            extra = dict(
                WarmupCamPath=b.string(cams[0] if cams else "CampDyn"), RenfortName=b.string(road)
            )
            if road == "Alamo":
                extra["AlamoPriority"] = (3, cores[s["area"]])
        elif s["kind"] in ("sea", "air"):
            extra = dict(NumAlliance=(2, 1))
        items.append((kind, world(s["xy"]), s["angle"], extra))
    ends = []
    raw = source.parts[0]
    areas = read_areas(raw, end_offsets=ends)
    assert not areas[0] and areas[1] and areas[1][0]["id"] == 0
    drawing = bytearray(raw[:20] + ub.integer(len(battle["areas"])))
    triangles = []
    for i, a in enumerate(battle["areas"]):
        poly = scale(sh.Polygon(a["polygon"]), *size, origin=(0, 0))
        anchor = poly.representative_point()
        pos = world(np.array(anchor.coords[0]) / size)
        area_name = ("zone_" + str(uuid5(guid(z), a["id"]))).encode()
        drawing += b"AREA" + ub.integer(2, i, len(area_name)) + area_name + bytes(-len(area_name) % 4)
        drawing += (
            b"AREA" + struct.pack("<3f", *pos) + opening.area_mesh(poly, lambda pts: sample(root, pts))
        )
        items.append(("CommandPoints", pos, 0, dict(Points=(2, a["points"]))))
        for tri in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
            triangles.append([[x, y, i * 1000] for x, y in list(tri.exterior.coords)[:3]])
    drawing += raw[ends[len(areas[1]) - 1] + 4 :]
    struct.pack_into("<I", drawing, 8, len(drawing) - 12)
    assert len(read_areas(drawing)[1]) == len(battle["areas"])
    b.add(
        template.cls(0),
        {"GameDesignItemList": (17, [b.ref(i + 1, template.cls(1)) for i in range(len(items))])},
    )
    for i, (kind, pos, angle, _) in enumerate(items):
        transform = dict(Rotation=(5, math.radians(angle)))
        if i < len(spawns) and "tail" in (s := spawns[i]):
            radians, length = t.entry_transform(s, t.dimensions(root))
            transform.update(Rotation=(5, radians), Scale=(11, [length, *s.get("crossScale", [1., 1.])]))
        b.add(
            template.cls(1),
            dict(
                Position=(11, pos),
                **transform,
                AddOn=b.ref(i + len(items) + 1, "TGameDesignAddOn_" + kind),
            ),
        )
    for i, (kind, _, _, fields) in enumerate(items):
        b.add(
            "TGameDesignAddOn_" + kind,
            dict(
                Name=b.string(f"P0_AutoName_{i}"),
                Ranking=b.string(ranks[kind, "AlamoPriority" in fields]),
                GUID=(26, uuid5(guid(z), f"item/{i}").bytes_le),
                **fields,
            ),
        )
    out = bytearray(source.data[:36])
    for x in (drawing, b.emit(), source.parts[2]):
        out += ub.integer(len(x)) + x
    out[10:26] = hashlib.md5(out[:10] + out[28:]).digest()
    arc, key = t.scenarios()[m["path"].lower()]
    index = arc.get(key.replace("leveldesign.scenario", "commandzone\\leveldesign.kdt"))
    return align_scenario(bytes(out)), encode_triangles(index, triangles)


def substitute(s, old, new):
    import re

    return re.sub(re.escape(old) + r"(?=[/\\.]|$)", new, s, flags=re.I)


def localize(raw, old, new):
    if not raw.startswith(b"EUG0"):
        return raw
    data, sections = ub.unpack_ndf(raw)
    start, n = sections["STRG"]
    from scenario_io import names

    strings = names(data[start : start + n])
    changed = [substitute(s, old, new) for s in strings]
    if changed == strings:
        return raw
    table = b"".join(ub.integer(len(v)) + v.encode("latin1") for v in changed)
    return ub.pack_ndf(replace_sections(data, sections, {"STRG": table}))


def register(raw, pairs):
    b = ub.editor(raw)
    q = b.template
    byid = {q.read(i)[0]["GUID"]: i for i in b.topos if q.cls(i) == "TMapLoadInfo"}

    def refs(value):
        if isinstance(value, dict):
            if "ref" in value:
                yield value["ref"]
            else:
                for v in value.values():
                    yield from refs(v)
        elif isinstance(value, list):
            for v in value:
                yield from refs(v)

    for z, m in pairs:
        root = byid[m["id"].replace("-", "")]
        original = q.read(root)[0]
        old = original["Path"]
        new = path(z)
        copies = {}

        def clone(i):
            if i in copies:
                return copies[i]
            # An editor change may select a different terrain. Rebind the
            # existing top-level map in place, with private dependencies.
            if i == root and guid(z).hex in byid:
                j = copies[i] = byid[guid(z).hex]
            else:
                j = copies[i] = len(b.objects)
                b.objects.append(None)
            obj = q.objects[i]
            row = q.read(i)[0]
            if i == root:
                obj = ub.edit(
                    b,
                    i,
                    {
                        "Name": b.encode(b.string(new)),
                        "Path": b.encode(b.string(new)),
                        "GUID": b.encode((26, guid(z).bytes)),
                    },
                )
            for child in set(refs(row)):
                obj = obj.replace(
                    b.encode(b.ref(child, q.cls(child))), b.encode(b.ref(clone(child), q.cls(child)))
                )
            # Keep stock texture paths. Each transaction must load this
            # zone's private ClusterMap, even for maps with shared terrain.
            if q.cls(i) in ("TNDFTransaction", "TNDFTransactionFileList"):
                for key in ("BaseName", "Files"):
                    if key not in row:
                        continue
                    for s in [row[key]] if key == "BaseName" else row[key]:
                        v = substitute(s, old, new)
                        if v != s:
                            for k in (7, 28):
                                obj = obj.replace(
                                    ub.integer(k, q.strings.index(s)), b.encode(b.string(v, k))
                                )
            b.objects[j] = obj
            return j

        if guid(z).hex in byid:
            exist = q.read(byid[guid(z).hex])[0]
            if exist["RootDatapackName"] != m["root"]:
                clone(root)
            continue
        b.topos.append(clone(root))
    packed = ub.emit(b)
    check = ub.editor(packed)
    for z, m in pairs:
        idx = next(i for i in check.topos if check.template.read(i)[0].get("GUID") == guid(z).hex)
        item = check.template.read(idx)[0]
        assert item["Name"] == item["Path"] == path(z) and item["RootDatapackName"] == m["root"]
        for _, c in item["ClusterLoads"]:

            def verify(i):
                row = check.template.read(i)[0]
                if "BaseName" in row:
                    assert path(z) in row["BaseName"], row["BaseName"]
                    return
                deps = list(refs(row))
                assert deps
                for dep in deps:
                    verify(dep)

            verify(c["ref"])
    return packed


def campaign_pack(q):
    """Resolve the campaign MultiList via the manager and a retail naval battle."""
    managers = [i for i in range(len(q.objects)) if q.cls(i) == "TMultiPackManager"]
    manager, = managers
    packs = {}
    for pack in q.read(manager)[0]["MultiPackList"]:
        i = pack["ref"]
        refs = [item["ref"] for item in q.read(i)[0].get("MultiList", [])]
        packs[i] = refs
    parent, = [i for i, refs in packs.items()
               if any(q.read(j)[0]["NetworkName"] == "CampDyn_CJ_Marine_8" for j in refs)]
    sample, = [j for j in packs[parent] if q.read(j)[0]["NetworkName"] == "CampDyn_CJ_Marine_8"]
    assert all(q.read(j)[0].get("CampagneDynamiqueMode") for j in packs[parent])
    return parent, sample, packs


def register_battles(raw, zones):
    # TMapLoadInfo only describes loading the terrain. The launch command
    # first needs a campaign-mode MultiMapInfo with the same sector GUID.
    b = ub.editor(raw)
    q = b.template
    parent, sample, packs = campaign_pack(q)
    items = packs[parent]
    assert sample in b.topos and q.cls(sample) == "TModernWarfareMultiMapInfo"
    entries = [q.read(i)[0] for i in range(len(q.objects)) if q.cls(i) == q.cls(sample)]
    ids = {q.read(i)[0]["GUID"]: i for i in items}
    changed = set()
    prop, = [i for i, (name, owner) in enumerate(q.properties)
             if name == MIXED and q.classes[owner] == q.cls(sample)]
    names = {v["NetworkName"].casefold() for v in entries}
    appended = []
    for z in zones:
        if not z.get("battle"):
            continue
        # All UB land sectors accept naval cards, including inland terrain
        # with no maritime reinforcement corridor. Keep sea battles intact.
        mixed = z["terrain"] == "land"
        if guid(z).hex in ids:
            i = ids[guid(z).hex]
            if bool(q.read(i)[0].get(MIXED)) == mixed:
                continue
            changed.add(i)
            source, fields = i, {}
        else:
            assert path(z).casefold() not in names
            fields = {"GUID": b.encode((26, guid(z).bytes)), "NetworkName": b.encode(b.string(path(z)))}
            i = len(b.objects)
            appended.append(i)
            source = sample
            b.objects.append(None)
            names.add(path(z).casefold())
        # The campaign donor omits the optional mixed-map flag. Preserve
        # its dynamic campaign mode and never edit the shared skirmish map.
        present = MIXED in q.read(source)[0]
        if present:
            fields[MIXED] = b.encode((0, mixed))
        obj = ub.edit(b, source, fields)
        if mixed and not present:
            obj += ub.integer(prop) + b.encode((0, True))
        b.objects[i] = obj
    if not appended and not changed:
        verify_battles(raw, zones)
        return raw
    b.topos.extend(appended)
    refs = [b.ref(i, q.cls(sample)) for i in items + appended]
    b.objects[parent] = ub.edit(b, parent, {"MultiList": b.encode((17, refs))})
    packed = ub.emit(b)
    updated = verify_battles(packed, zones)
    assert all(i == parent or i in changed or updated.objects[i] == obj for i, obj in enumerate(q.objects))
    return packed


def verify_battles(raw, zones):
    b = ub.editor(raw)
    q = b.template
    parent, sample, packs = campaign_pack(q)
    by_guid = {}
    for pack, items in packs.items():
        for i in items:
            row = q.read(i)[0]
            by_guid.setdefault(row["GUID"], []).append((pack, i, row))
    for z in zones:
        if not z.get("battle"):
            continue
        matches = by_guid.get(guid(z).hex, [])
        assert len(matches) == 1, (z["name"], "campaign battle registration", len(matches))
        pack, i, row = matches[0]
        assert pack == parent and i in b.topos and q.cls(i) == q.cls(sample)
        assert row.get("CampagneDynamiqueMode") and row["NetworkName"] == path(z)
        mixed = z["terrain"] == "land"
        assert bool(row.get(MIXED)) == mixed and not row.get("IsPlayableOnlyWithNavalUnits"), z["name"]
    return q


def strategic(raw, plan):
    sc = Scenario(raw)
    b = opening.Builder(sc.ndf)
    b.objects = list(sc.ndf.objects)
    sectors = {}
    expected = {}
    machines = [i for i in range(len(b.objects)) if "SectorName" in sc.ndf.read(i)[0]]
    native = t.sector_slots(
        t.scenario(t.OLD).ndf,
        t.scenario("campdyn_2nd_korean_war").ndf,
        {z["id"]: z for z in plan["zones"]},
    )
    for z, i, (_, base) in zip(plan["zones"], machines, native, strict=True):
        row, spans = sc.ndf.read(i)
        assert row["SectorName"] == base["SectorName"]
        sectors[z["id"]] = row["SectorName"]
        deck = opening.sector_deck_type(z)
        expected[i] = dict(row, DeckUnitesType=deck)
        fields = {"DeckUnitesType": ub.integer(3, deck)}
        if z.get("battle"):
            expected[i]["MapGUID"] = "{" + str(guid(z)) + "}"
            fields["MapGUID"] = b.encode(b.string(expected[i]["MapGUID"]))
        # Older UB exports omitted the deck field on land and could also
        # lack Guam's MapGUID. Insert missing fields from right to left so
        # all offsets still refer to the input object. Replace existing ones.
        obj = ub.edit(b, i, {k: v for k, v in fields.items() if k in row})
        for key, anchors in (
            ("DeckUnitesType", ("IsTerre", "IsMer", "OtanOwningZone", "PactOwningZone")),
            ("MapGUID", ("SectorName",)),
        ):
            if key not in fields or key in row:
                continue
            off = max(spans[k][1] for k in anchors if k in spans) - sc.ndf.object_offsets[i]
            obj = obj[:off] + ub.integer(b.props[sc.ndf.cls(i), key]) + fields[key] + obj[off:]
        b.objects[i] = obj
    out = bytearray(raw[:36])
    for x in [sc.parts[0], b.emit(), sc.parts[2]]:
        out += ub.integer(len(x)) + x
    out[10:26] = hashlib.md5(out[:10] + out[28:]).digest()
    result = align_scenario(bytes(out))
    check = Scenario(result).ndf
    for i, wanted in expected.items():
        assert check.read(i)[0] == wanted, wanted["SectorName"]
    return result, sectors


def simulate(plan, tier, events=False):
    import battle_roster
    import stage_events

    pairs = [(z, t.maps()[z["battle"]["map"]]) for z in plan["zones"] if z.get("battle")]
    for z, m in pairs:
        if not t.allowed(m, z["name"]):
            raise ValueError(f'{z["name"]} 不能使用其他地块的专属地图 {m["title"]}')
    files = {}
    for name in ("DataMap.dat", "ZZ_Win.dat", "NDF_Win.dat"):
        ar = ub.Edat(tier / name)
        files[name] = {k: ar.get(k) for k in ar.entries if "\\wg3_campdyn_ubt_" not in k}
    data = files["DataMap.dat"]
    scene = next(k for k in data if k.endswith("\\campdyn_ub\\leveldesign.scenario"))
    data[scene], sectors = strategic(data[scene], plan)
    if events:
        labels = files["ZZ_Win.dat"]
        import briefings, taipei
        story = briefings.Script() if briefings.enabled(files["NDF_Win.dat"][taipei.GFX]) else None
        graph = stage_events.compose(plan, stage_events.sector_guids(data[scene], plan), story)
        for k in list(labels):
            if "\\campdyn_ub\\" in k and k.endswith("effetmap.xyz"):
                donor = ub.Edat(ub.PC / "49964/58710/ZZ_Win.dat").get(
                    k.replace("campdyn_ub", ub.OLD.lower())
                )
                labels[k] = graph.pack(donor)
    ndf = files["NDF_Win.dat"]
    ndf[ub.MENU] = register_battles(ndf[ub.MENU], plan["zones"])
    for key in list(files["NDF_Win.dat"]):
        if key.endswith("\\mapinfo.ndfbin"):
            files["NDF_Win.dat"][key] = register(files["NDF_Win.dat"][key], pairs)
    base = ub.Edat(ub.BASE / "131544/NDF_Win.dat")
    ndf[battle_roster.KEY] = battle_roster.patch(base.get(battle_roster.KEY))
    loc = ub.Edat(ub.PC / "48574/ZZ_Win.dat")
    for z, m in pairs:
        old, new = m["path"].lower(), path(z).lower()
        arc, key = t.scenarios()[old]
        copies = [("DataMap.dat", arc)]
        if old.startswith("scenario_import_"):
            copies.extend([("NDF_Win.dat", None), ("ZZ_Win.dat", None)])
        else:
            copies.extend([("NDF_Win.dat", base), ("ZZ_Win.dat", loc)])
        for name, src in copies:
            dst = files[name]
            keys = src.entries if src else dst
            members = [k for k in keys if "\\" + old + "\\" in k]
            assert members, (name, old)
            for k in members:
                v = src.get(k) if src else dst[k]
                dst[k.replace("\\" + old + "\\", "\\" + new + "\\")] = (
                    localize(v, m["path"], path(z)) if name == "NDF_Win.dat" else v
                )
        private = key.replace("\\" + old + "\\", "\\" + new + "\\")
        data[private], data[private.replace("leveldesign.scenario", "commandzone\\leveldesign.kdt")] = (
            design(plan, z, m)
        )
    for name, allfiles in files.items():
        if name == "DataMap.dat":
            # Older local imports predate the native NDF alignment fix.
            for key in allfiles:
                if key.startswith("map\\scenario\\scenario_import_") and key.endswith("\\leveldesign.scenario"):
                    allfiles[key] = align_scenario(allfiles[key])
        ub.create(tier / name, allfiles, tier / name)
        ar = ub.Edat(tier / name)
        assert set(ar.entries) == set(allfiles)
        for key, raw in allfiles.items():
            assert ar.get(key) == raw, key
    battle_preview.build(tier, plan)
    verify(plan, tier)
    return sectors


def verify(plan, tier):
    import battle_command
    import battle_roster
    import korea_events as ke
    import taipei
    from collections import Counter

    data = ub.Edat(tier / "DataMap.dat")
    for key in data.entries:
        if key.startswith("map\\scenario\\scenario_import_") and key.endswith("\\leveldesign.scenario"):
            verify_scenario(data.get(key))
    ndf = ub.Edat(tier / "NDF_Win.dat")
    battle_roster.check(ndf, ub.Edat(ub.BASE / "131544/NDF_Win.dat"))
    if plan.get("fixedNodes") == 2:
        battle_command.verify(ub.editor(ndf.get(taipei.GFX)).template)
    battle_preview.verify(tier, plan, data)
    verify_battles(ndf.get(ub.MENU), plan["zones"])
    labels = ub.Edat(tier / "ZZ_Win.dat")
    scene = next(k for k in data.entries if k.endswith("\\campdyn_ub\\leveldesign.scenario"))
    strategic_scene = data.get(scene)
    verify_scenario(strategic_scene)
    q = Scenario(strategic_scene).ndf
    sector = [q.read(i)[0] for i in range(len(q.objects)) if "SectorName" in q.read(i)[0]]
    seen = set()
    total = Counter()
    for row, z in zip(sector, plan["zones"], strict=True):
        assert row["DeckUnitesType"] == opening.sector_deck_type(z), z["name"]
        if not z.get("battle"):
            continue
        assert row["MapGUID"] == "{" + str(guid(z)) + "}" and guid(z) not in seen
        seen.add(guid(z))
        name = path(z).lower()
        prefix = "map\\scenario\\" + name + "\\"
        raw = data.get(prefix + "leveldesign.scenario")
        verify_scenario(raw)
        assert raw[10:26] == hashlib.md5(raw[:10] + raw[28:]).digest()
        sc = Scenario(raw)
        areas = read_areas(sc.parts[0])[1]
        assert len(areas) == len(z["battle"]["areas"])
        kdt = data.get(prefix + "commandzone\\leveldesign.kdt")
        assert struct.unpack_from("<f", kdt, 92)[0] == 1000 * (len(areas) - 1)
        cluster = ndf.get("pc\\ndf\\patchable\\scenario\\" + name + "\\scenario\\clustermap.ndfbin")
        assert ("/scenario/" + name + "/leveldesign").encode() in ub.unpack_ndf(cluster)[0].lower()
        q = sc.ndf
        roads = []
        for x in q.read(0)[0]["GameDesignItemList"]:
            rec = q.read(x["ref"])[0]
            add = q.read(rec["AddOn"]["ref"])[0]
            if "RenfortName" in add:
                roads.append(add["RenfortName"])
        want = ["Link_" + str(i) for i, _ in project.battle_links(plan, z["id"]).values()]
        cores = project.alamo_priorities(z["battle"])
        assert sorted(roads) == sorted(["Alamo"] * len(cores) + want)
        total.update(dict(areas=len(areas), entrances=len(want)))
        total[t.maps()[z["battle"]["map"]]["terrain"]] += 1
    print("Battle maps", len(seen), total)
    scripts = [
        ke.descriptors(labels.get(k))
        for k in labels.entries
        if "\\campdyn_ub\\" in k and k.endswith("effetmap.xyz")
    ]
    assert len(scripts) == 2
    for graph in scripts:
        cond = [v for v in graph.values() if v["type"] == "ConditionIsPawnInSector"]
        print("Event graph", len(graph), "sector conditions", len(cond))
        if plan.get("fixedNodes") == 2:
            assert len(cond) < 2000


def prepare():
    import sync_strategy as ss
    import time
    import shutil
    import subprocess
    import day0_build

    ss.audit(ub.TARGET)
    prev = ss.load(ss.INDEX)
    original = ss.load(ss.SAVE)
    assert original == ss.load(ub.WORK / "built-project.json")
    assert prev == ss.load(ub.WORK / "build.json") == ss.load(ss.STAGE / "candidate.json")["files"]
    assert ub.sha(ub.GAME / "WarGame3.exe") == ub.ENGINE
    backup = ss.STAGE / f"before-battles-{time.time_ns()}"
    backup.mkdir()
    for src in [
        ss.SAVE,
        ss.STAGE / "candidate.json",
        ub.WORK / "built-project.json",
        ub.WORK / "build.json",
        ub.WORK / "day0_grid.inc",
    ]:
        shutil.copy2(src, backup / src.name)
    print(backup, flush=True)
    for name in prev:
        if ub.sha(ub.DIST / name) != prev[name]:
            shutil.copy2(ub.TARGET / name, ub.DIST / name)
    plan = allocate(original)
    sectors = simulate(plan, ub.DIST / ub.TIER, events=True)
    day0_build.counter_keys(plan, sectors)
    subprocess.run([str(ub.ROOT / "campaign/tools/camera.cmd")], check=True)
    changed = {k: ub.sha(ub.DIST / k) for k in prev}
    assert {k for k in prev if prev[k] != changed[k]} <= {
        ub.PLUGIN,
        *[str(ub.TIER) + "/" + n for n in ["DataMap.dat", "ZZ_Win.dat", "NDF_Win.dat", "ZZ_4.dat"]],
    }
    assert ub.sha(ss.SAVE) == ub.sha(backup / ss.SAVE.name)
    project.check(plan)
    ss.save(ss.SAVE, plan)
    ss.save(ub.WORK / "built-project.json", plan)
    ss.save(ub.WORK / "build.json", changed)
    ss.save(ss.STAGE / "candidate.json", dict(index=prev, project=ub.sha(ss.SAVE), files=changed))
    ss.audit(ub.DIST)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Validation required")
    import sync_strategy as ss

    if sys.argv[1:] == ["prepare"]:
        prepare()
    elif sys.argv[1:] == ["verify"]:
        verify(ss.load(ss.SAVE), ub.TARGET / ub.TIER)
    else:
        raise ValueError("prepare | verify")
