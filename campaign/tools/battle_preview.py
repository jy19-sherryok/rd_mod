"""Build UB's strategic battle previews from the actual exported tactical scenes."""

import hashlib
import io
import mmap
from functools import lru_cache
import math
import struct
import sys
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import business as ub
from opening import engine_xy
import project
import entry_roads
import shop_art
import tactical as t
import terrain
from scenario_io import Scenario, read_areas

sys.path.insert(0, str(ub.ROOT / "development/tools/localization"))
from campaign_terms import sector

SIZE = 1024
DEFINITION = "TTacticalScreenshotDefinition"
ZONE = "TTacticalScreenshotZone"
TEXTURE = "TUIResourceTexture"
PREFIX = "GameData:/Assets/2D/Interface/UseStrategic/TacticalMapScreenshots/UB/"
CLUSTER = r"pc\ndf\patchable\scenario\campdyn_ub\scenarioalternative1\clustermap.ndfbin"
PACK_NAME = "Pack/CampDyn_UB/NdfScriptingTexturePack_CampDyn.ppk"
DONOR_NAME = PACK_NAME.replace(ub.NEW, ub.OLD)
PACK = "pc\\texture\\" + PACK_NAME.replace("/", "\\").lower()
CORRIDORS = dict(
    ground="HasReinforcementLocation",
    sea="HasMaritimeCorridor",
    air="HasAerialCorridor",
)


def resource(name):
    return (
        name.replace("GameData:/", "pc/texture/")
        .replace("/", "\\")
        .lower()
        .removesuffix(".png")
        + ".tgv"
    )


@lru_cache(None)
def callsign(index):
    # Unlinked tactical objectives are named by the engine using the PACT
    # alphabet. Never replace those global strings in other campaigns.
    dic = ub.dictionary(ub.Edat(t.SOURCE / "ZZ_Win.dat").get(
        r"pc\localisation\us\localisation\interface_ingame.dic"))
    return dic[(0x091960f68b35e94b + index).to_bytes(8, "little")].decode("utf-16le")


def layout(plan, z, scene):
    battle = z["battle"]
    cores = project.alamo_priorities(battle)
    spawns = entry_roads.exported(battle)
    size = t.dimensions(t.maps()[battle["map"]]["root"])
    w, h = SIZE, SIZE if size[0] == size[1] else 952
    left, top = (SIZE - w) // 2, (SIZE - h) // 2

    def pixel(xy):
        return (round(left + xy[0] * w / size[0]), round(top + xy[1] * h / size[1]))

    links = project.battle_links(plan, z["id"])
    names = {s["id"]: sector(s["name"]) for s in plan["zones"]}
    zones = []
    reserved = []
    drawing = []
    # Keep a recognisable length of each explicit approach visible beside
    # the dynamic flags. Reserve the tail, never move the actual spawn.
    paired = {s["area"] for s in spawns if len(cores) > 1 and s["area"] in cores
              and s["kind"] == "ground"}
    leads = []
    for s in spawns:
        if s["kind"] in CORRIDORS and "tail" in s:
            start, end = [pixel([v*d/10000 for v,d in zip(s[k],size)]) for k in ("tail","xy")]
            line = project.sh.LineString([start,end])
            length = 50 if s["area"] in paired else 33
            leads.append(project.sh.LineString([start, line.interpolate(length)]))
    approaches = project.sh.union_all(leads).buffer(5)
    for area, spec in zip(read_areas(scene.parts[0])[1], battle["areas"], strict=True):
        i = area["id"]
        assert i == len(zones)
        start, count = area["border_vertices"]
        ring = [v[:2] for v in area["vertices"][start : start + count]]
        # area_mesh writes counterclockwise contours even when a retail
        # import or a hand-drawn polygon uses the opposite winding.
        poly = project.sh.orient_polygons(project.sh.Polygon(spec["polygon"]))
        for xy, uv in zip(ring, list(poly.exterior.coords)[:-1], strict=True):
            assert all(
                abs(x / span * 10000 - u) < 0.01 for x, span, u in zip(xy, size, uv)
            )
        # Keep the complete text/flag stack inside the widest part of an irregular zone.
        xy = project.sh.maximum_inscribed_circle(poly, tolerance=5).coords[0]
        center = pixel([v * d / 10000 for v, d in zip(xy, size)])
        row = dict(PosOnScreenshot=list(center))
        if i:
            row["Id"] = i
        if spec["points"]:
            row["GeneratedCommandPoints"] = spec["points"]
        kinds = {s["kind"] for s in battle["spawns"] if s["area"] == spec["id"]}
        title = spec["name"]
        if spec["link"]:
            index, other = links[spec["link"]]
            row["RoadLink"] = f"Link_{index}"
            edge = plan["links"][index - 1]
            title = project.entry_name(edge, names[other]) if project.amphibious_edge(edge) else names[other]
        elif "alamo" in kinds:
            row.update(RoadLink="Alamo", AlamoPriority=cores[spec["id"]])
        if not spec["link"]:
            title += " " + callsign(i)
        row.update({flag: True for kind, flag in CORRIDORS.items() if kind in kinds})
        zones.append(row)
        arrows = tuple(
            k for k in ("air", "ground", "sea") if k in kinds and spec["link"]
        )
        # Retain the original caption-aware placement on untouched maps.
        # Edited entries, including local entrances without a Link, have
        # individual directions and lengths in the editor.
        entries = [s for s in spawns if s["area"] == spec["id"] and s["kind"] in CORRIDORS]
        if any("tail" in s for s in entries):
            def route(s):
                head = [v * span / 10000 for v, span in zip(s["xy"], size)]
                tail = s.get("tail")
                if tail is None:
                    tail = t.entry_tail(dict(Position=head, Rotation=math.radians(s["angle"])), size)
                return s["kind"], pixel([v * span / 10000 for v, span in zip(tail, size)]), pixel(head)
            arrows = tuple(map(route, entries))
        angle = next(
            (
                s["angle"]
                for s in battle["spawns"]
                if s["area"] == spec["id"] and s["kind"] == "air"
            ),
            0,
        )
        outline = [pixel(v) for v in ring]
        drawing.append((outline, center, title, spec["points"], arrows, angle))

    # A second island Alamo can be very close to the first. Fit the one
    # with short road and air arrows first without reordering zone IDs.
    order = sorted(range(len(zones)), key=lambda i: battle["areas"][i]["id"] not in paired)
    for i in order:
        outline, center, title, points, arrows, angle = drawing[i]
        center, box = label_position(outline, center, title, reserved, approaches, leads)
        reserved.append(box)
        zones[i]["PosOnScreenshot"] = list(center)
        drawing[i] = (outline, center, title, points, arrows, angle)

    # Independently match the actual addons to command polygons by position.
    db = scene.ndf
    expected = [{} for _ in zones]
    shapes = [project.sh.Polygon(spec["polygon"]) for spec in battle["areas"]]
    for j, ref in enumerate(db.read(0)[0]["GameDesignItemList"]):
        item = db.read(ref["ref"])[0]
        idx = item["AddOn"]["ref"]
        kind = db.cls(idx).removeprefix("TGameDesignAddOn_")
        value = db.read(idx)[0]
        pos = project.sh.Point([x / d * 10000 for x, d in zip(item["Position"], size)])
        (target,) = [r for r, shape in zip(expected, shapes) if shape.covers(pos)]
        if "RenfortName" in value:
            assert "RoadLink" not in target
            target["RoadLink"] = value["RenfortName"]
            if value["RenfortName"] == "Alamo":
                assert value["Ranking"] == "StartingPoints_Alamo"
                target["AlamoPriority"] = value["AlamoPriority"]
            else:
                assert value["Ranking"] == "StartingPoints_Renfort" and "AlamoPriority" not in value
        elif kind == "CommandPoints" and value.get("Points"):
            target["GeneratedCommandPoints"] = value["Points"]
        elif t.SPAWNS.get(kind) in CORRIDORS:
            target[CORRIDORS[t.SPAWNS[kind]]] = True
            spawn = spawns[j]
            assert spawn["kind"] == t.SPAWNS[kind]
            if "tail" in spawn:
                assert math.dist(t.entry_tail(item, size), spawn["tail"]) < 0.01
                assert math.dist(pos.coords[0], spawn["xy"]) < 0.01
    for row, actual in zip(zones, expected):
        assert actual == {
            k: v
            for k, v in row.items()
            if k not in ("Id", "PosOnScreenshot")
        }, z["name"]
    return zones, ((left, top, w, h), drawing)


@lru_cache(None)
def font(face, size):
    # Use the same local fonts as the game. Do not redistribute the font files.
    with (
        (ub.PC / "48574/Data.dat").open("rb") as stream,
        mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data,
    ):
        raw = ub.Edat(t.Buffer(data)).get("assets\\fonts\\" + face + ".ttf")
    return ImageFont.truetype(io.BytesIO(raw), size)


def label_position(ring, center, title, reserved, approaches=None, leads=()):
    """Move the preview flag with its caption, never the tactical polygon."""
    shape = project.sh.Polygon(ring)
    bounds = project.sh.box(0, 0, SIZE, SIZE)
    fallback = None
    best_visible = -1
    for radius in range(0, 155, 3):
        if fallback and radius > 55:
            return fallback
        count = min(32, max(1, radius * 2))
        for i in range(count):
            a = math.tau * i / count
            xy = round(center[0]+radius*math.cos(a)), round(center[1]+radius*math.sin(a))
            if not shape.contains(project.sh.Point(xy)):
                continue
            _, box = caption(title, xy)
            if bounds.covers(box) and all(box.disjoint(other) for other in reserved):
                if approaches is None or approaches.disjoint(box):
                    return xy, box
                # A narrow sector may have no completely clear label slot.
                # Keep the greatest visible portion of adjacent approaches.
                mask = box.buffer(4)
                visible = min((line.difference(mask).length for line in leads
                               if line.intersects(mask)), default=math.inf)
                if visible > best_visible:
                    fallback = (xy, box)
                    best_visible = visible
    return center, caption(title, center)[1]


@lru_cache(maxsize=4096)
def caption(title, center):
    x, y = center
    limit = 134 if title.startswith(("核心防区", "中央目标 ")) else 162
    face = next(
        font("msjhbd", n)
        for n in range(25, 10, -1)
        if font("msjhbd", n).getlength(title) <= min(limit, 2 * min(x, SIZE - x) - 6)
    )
    half = max(41, math.ceil(face.getlength(title) / 2) + 2)
    return face, project.sh.box(x - half, y - 55, x + half, y + 49)


def corridors(pen, ring, center, kinds, angle, excluded):
    """Project the approach along the spawn heading. Clip to the pop-up and flags."""
    x, y = center
    shape = project.sh.Polygon(ring)
    canvas = project.sh.box(6, 6, SIZE - 6, SIZE - 6)

    # Aim both symbols together. Short, edge-adjacent approaches may need
    # a small offset so the live flag never obscures one of the arrows.
    def propose(turn):
        heading = angle + turn
        dx, dy = math.cos(math.radians(heading)), math.sin(math.radians(heading))

        def point(d, offset):
            return (round(x - d * dx - offset * dy), round(y - d * dy + offset * dx))

        paths = []
        for offset, kind in zip((-13, 13), kinds):
            approach = project.sh.LineString([point(0, offset), point(500, offset)])
            edge = approach.intersection(shape)
            reach = max(
                (
                    approach.project(project.sh.Point(v))
                    for v in project.sh.get_coordinates(edge)
                ),
                default=45,
            )
            sections = approach.intersection(canvas).difference(excluded)
            for line in project.sh.get_parts(sections):
                if line.length < 18:
                    continue
                lo, hi = sorted(
                    round(approach.project(project.sh.Point(v)))
                    for v in (line.coords[0], line.coords[-1])
                )
                a, b = max(lo, round(reach) - 22), min(hi, round(reach) + 128)
                if b - a >= 18 and a <= reach + 95:
                    paths.append((a, b, kind, offset))
                    break
        length = min((b - a for a, b, *_ in paths), default=0)
        return (
            1000 * len(paths) + min(length, 86) - abs(turn) * 1.4,
            point,
            paths,
            heading,
        )

    best = propose(0)
    if best[0] < 1000 * len(kinds) + 70:
        best = max(
            (best, *(propose(t) for t in (-9, 9, -18, 18, -30, 30, -44, 44, -65, 65))),
            key=lambda p: p[0],
        )
    _, point, paths, heading = best
    assert len(paths) == len(kinds), (center, kinds, angle)
    for a, b, kind, offset in paths:
        if kind == "air":
            pen.line([point(b, offset), point(a + 9, offset)], "white", 5)
        else:
            for d in range(a + 10, b, 12):
                pen.line([point(d, offset), point(min(d + 7, b), offset)], "white", 6)
        pen.polygon(
            [point(a, offset), point(a + 13, offset - 6), point(a + 13, offset + 6)],
            "white",
        )
        label = Image.new("L", (38, 18))
        ImageDraw.Draw(label).text(
            (19, 9),
            dict(air="Air", sea="Sea", ground="Land")[kind],
            font=font("bombard", 16),
            anchor="mm",
            fill=255,
        )
        rotated = label.rotate(
            -(heading + 90) % 180 - 90, expand=True, resample=Image.Resampling.BICUBIC
        )
        for dist in range(b - 18, a + 9, -4):
            u, v = point(dist, offset + (-12 if offset < 0 else 12))
            left, top = u - rotated.width // 2, v - rotated.height // 2
            box = project.sh.box(left, top, left + rotated.width, top + rotated.height)
            if project.sh.box(0, 0, SIZE, SIZE).covers(box) and excluded.disjoint(box):
                pen.bitmap((left, top), rotated, fill="white")
                break


def drawn_corridor(pen, kind, tail, tip, reserved, offsets=(-15, 15)):
    """Keep the edited line of approach. Clip only the visual, never the spawn."""
    path = project.sh.LineString([tail, tip])
    if path.length < 1:
        return
    visible = path.intersection(project.sh.box(4, 4, SIZE-4, SIZE-4)).difference(reserved)
    for segment in project.sh.get_parts(visible):
        if segment.length < 8:
            continue
        a, b = sorted(path.project(project.sh.Point(p)) for p in (segment.coords[0],segment.coords[-1]))
        x, y = tip
        dx, dy = (x-tail[0])/path.length, (y-tail[1])/path.length

        def at(distance, side=0):
            return (tail[0]+distance*dx-side*dy, tail[1]+distance*dy+side*dx)

        head = min(12, (b-a)*.4)
        if kind == "air":
            pen.line([at(a), at(b-head*.6)], "white", 4)
        else:
            for d in range(round(a), round(b-head*.6), 12):
                pen.line([at(d), at(min(d+7, b-head*.6))], "white", 5)
        pen.polygon([at(b), at(b-head,-head/2), at(b-head,head/2)], "white")
        if b-a >= 45:
            word = dict(air="Air", sea="Sea", ground="Land")[kind]
            face = font("bombard", 16)
            for offset in offsets:
                pos = at((a+b)/2, offset)
                box = project.sh.box(*pen.textbbox(pos, word, font=face, anchor="mm"))
                if reserved.disjoint(box) and project.sh.box(0, 0, SIZE, SIZE).covers(box):
                    pen.text(pos, word, fill="white", font=face, anchor="mm")
                    break


def render(uid, layout):
    from battle_surface import overview

    (left, top, w, h), drawing = layout
    image = Image.new("RGB", (SIZE, SIZE), "black")
    image.paste(overview(uid, w, h), (left, top))
    pen = ImageDraw.Draw(image, "RGBA")
    labels = [caption(row[2], row[1]) for row in drawing]
    reserved = project.sh.union_all([box for _, box in labels]).buffer(4)
    for ring, *_ in drawing:
        pen.polygon(ring, fill=(216, 202, 196, 80))
        pen.line(ring + ring[:1], fill=(250, 238, 230, 186), width=3, joint="curve")
    for ring, center, title, _, kinds, angle in drawing:
        if kinds and isinstance(kinds[0], tuple):
            for kind, start, end in kinds:
                offsets = (-15, 15)
                if title.startswith("岛内增援 ") and len(kinds) == 2:
                    # Write labels outside the parallel pair of arrows.
                    other = kinds[1 if kinds[0][0] == kind else 0][1]
                    cross = ((end[0] - start[0]) * (other[1] - start[1])
                             - (end[1] - start[1]) * (other[0] - start[0]))
                    offsets = (-22, 22) if cross > 0 else (22, -22)
                drawn_corridor(pen, kind, start, end, reserved, offsets)
        elif kinds:
            corridors(pen, ring, center, kinds, angle, reserved)
    for (_, (x, y), title, points, _, _), (face, box) in zip(drawing, labels):
        if points:
            cy = y - 42
            pen.text(
                (x - 11, cy),
                f"+{points}",
                anchor="mm",
                font=font("bombard", 29),
                fill="white",
            )
            cx = x + 15
            pen.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), outline="white", width=2)
            for start in (-38, 142):
                pen.arc(
                    (cx - 10, cy - 10, cx + 10, cy + 10),
                    start,
                    start + 76,
                    fill="white",
                    width=2,
                )
            pen.polygon(
                [
                    (
                        cx + math.sin(i * math.pi / 5) * r,
                        cy - math.cos(i * math.pi / 5) * r,
                    )
                    for i, r in enumerate([5, 2.3] * 5)
                ],
                fill="white",
            )
        bounds = face.getbbox(title, anchor="mm")
        pos = x, y - 16 - (bounds[1] + bounds[3]) // 2
        assert pos[1] + bounds[3] < y and box.bounds[1] >= 0 and box.bounds[3] <= SIZE
        pen.text(
            (pos[0] + 1, pos[1] + 1),
            title,
            font=face,
            anchor="mm",
            fill=(15, 14, 13, 140),
        )
        pen.text(pos, title, font=face, anchor="mm", fill="white")
    header = struct.pack("<6I2H4s", 2, 1, SIZE, SIZE, SIZE, SIZE, 1, 4, b"DXT1")
    return terrain.tgv(header + bytes(16), [terrain.bc1(image)])


def screenshots(plan, data):
    from battle_export import path

    result = {}
    # The native map keys are strategic AREA ids. Slot zero is the map boundary.
    (key,) = [
        k for k in data.entries if k.endswith(r"\campdyn_ub\leveldesign.scenario")
    ]
    areas = read_areas(Scenario(data.get(key)).parts[0])[3]
    assert areas[0]["id"] == 0
    for area, z in zip(areas[1:], plan["zones"], strict=True):
        n = area["id"]
        assert n > 0 and n not in result
        assert all(
            abs(x - y) < 1 for x, y in zip(area["attachment"], engine_xy(z["center"]))
        )
        if not z.get("battle"):
            continue
        scene = Scenario(
            data.get("map\\scenario\\" + path(z).lower() + "\\leveldesign.scenario")
        )
        rows, visual = layout(plan, z, scene)
        result[n] = (PREFIX + path(z) + ".png", rows, z["battle"]["map"], visual)
    return result


def root(db):
    (i,) = [i for i in range(len(db.objects)) if db.cls(i) == DEFINITION + "List"]
    return i


def bind(raw, screens):
    b = ub.editor(raw)
    a = b.template
    parent = root(a)
    # Retain existing indices, including TOPO references. Only the screenshot
    # list owns these definitions and their private texture and zone objects.
    defs = [ref["ref"] for _, ref in a.read(parent)[0]["ScreenshotDefinitions"]]
    textures = [a.read(i)[0]["Texture"]["ref"] for i in defs]
    zones = [r["ref"] for i in defs for r in a.read(i)[0].get("ZoneList", [])]
    owned = set(defs + textures + zones)
    assert len(owned) == len(defs + textures + zones)
    pool = {DEFINITION: iter(defs), TEXTURE: iter(textures), ZONE: iter(zones)}

    def put(cls, **fields):
        i = next(pool[cls], None)
        new = b.add(cls, fields)
        if i is None:
            i = new
            if cls != ZONE:
                b.topos.append(i)
        else:
            assert a.cls(i) == cls
            b.objects[i] = b.objects.pop()
        return b.ref(i, cls)

    refs = []
    for n, (name, rows, _, _) in screens.items():
        texture = put(
            TEXTURE, UsefulnessMask=(3, 67125248), FileName=b.string(name, 28)
        )
        areas = []
        for row in rows:
            fields = {}
            for key, v in row.items():
                if key == "RoadLink":
                    fields[key] = b.string(v)
                else:
                    kind = {"PosOnScreenshot": 31, "Id": 3}.get(
                        key, 0 if isinstance(v, bool) else 2
                    )
                    fields[key] = (kind, v)
            areas.append(put(ZONE, **fields))
        ref = put(DEFINITION, Texture=texture, ZoneList=(17, areas))
        refs.append(b.encode((2, n)) + b.encode(ref))
    mapping = ub.integer(18, len(refs)) + b"".join(refs)
    b.objects[parent] = ub.edit(b, parent, {"ScreenshotDefinitions": mapping})
    packed = ub.emit(b)
    updated = ub.editor(packed).template
    assert all(
        i == parent or i in owned or updated.objects[i] == obj
        for i, obj in enumerate(a.objects)
    )
    return packed


def texture_loader(db):
    # The game resolves local texture references using the pack assigned to
    # the declaring NDF. A file in commoninterface alone has no dimensions here.
    source = "Scenario/" + ub.NEW + "/NdfScripting.NdfBin"
    (i,) = [
        i
        for i in range(len(db.objects))
        if db.cls(i) == "TResourceDescriptorTexturePack"
        and source in db.read(i)[0].get("FillResourceListFileNames", [])
    ]
    assert db.read(i)[0]["LoadResourceAtRegister"]
    return i


def cluster(raw):
    b = ub.editor(raw)
    i = texture_loader(b.template)
    name = b.template.read(i)[0]["PackName"]
    if name == PACK_NAME:
        return raw
    assert name == DONOR_NAME
    b.objects[i] = ub.edit(b, i, {"PackName": shop_art.tp.string(b, PACK_NAME, 28)})
    return ub.emit(b)


def build(tier, plan):
    import sync_strategy as ss

    screens = screenshots(plan, ub.Edat(tier / "DataMap.dat"))
    key, raw = shop_art.inspect(tier)
    script = bind(raw, screens)
    archive = tier / "ZZ_4.dat"
    outer = ub.Edat(archive)
    with tempfile.TemporaryDirectory(dir=ub.WORK) as tmp:
        path = Path(tmp) / "interface.ppk"
        path.write_bytes(
            outer.get(shop_art.PACK)
            if shop_art.PACK in outer.entries
            else ub.Edat(shop_art.tp.ART).get(shop_art.PACK)
        )
        old = ub.Edat(path)
        shared = {
            k: old.get(k) for k in old.entries if not k.startswith(shop_art.PREVIEW_DIR)
        }
        packs = {k: outer.get(k) for k in outer.entries}
        if len(shared) != len(old.entries):
            ub.create(path, shared, path)
            packs[shop_art.PACK] = path.read_bytes()
        donor = PACK.replace(ub.NEW.lower(), ub.OLD.lower())
        path.write_bytes(ub.Edat(ub.PC / "48574/ZZ_4.dat").get(donor))
        base = ub.Edat(path)
        files = {
            k: base.get(k)
            for k in base.entries
            if "\\tacticalmapscreenshots\\" not in k
        }
        for name, _, uid, visual in screens.values():
            files[resource(name)] = render(uid, visual)
        ub.create(path, files, path)
        packs[PACK] = path.read_bytes()
        ub.create(archive, packs, archive)
    ndf = tier / "NDF_Win.dat"
    ss.patch(ndf, {key: script, CLUSTER: cluster(ub.Edat(ndf).get(CLUSTER))})


def verify(tier, plan, data, *, redraw=False):
    screens = screenshots(plan, data)
    b = ub.editor(shop_art.inspect(tier)[1])
    a = b.template
    entries = a.read(root(a))[0]["ScreenshotDefinitions"]
    assert len(entries) == len(screens) and set(dict(entries)) == set(screens)
    db = ub.editor(ub.Edat(tier / "NDF_Win.dat").get(CLUSTER)).template
    loader = db.read(texture_loader(db))[0]
    assert loader["PackName"] == PACK_NAME
    pack_key = "pc\\texture\\" + loader["PackName"].replace("/", "\\").lower()
    pack = ub.Edat(t.Buffer(ub.Edat(tier / "ZZ_4.dat").get(pack_key)))
    assets = {k for k in pack.entries if k.startswith(shop_art.PREVIEW_DIR)}
    for n, ref in entries:
        name, rows, uid, visual = screens[n]
        definition = a.read(ref["ref"])[0]
        texture = definition["Texture"]["ref"]
        assert texture in b.topos and ref["ref"] in b.topos
        assert a.read(texture)[0] == {"FileName": name, "UsefulnessMask": 67125248}
        assert [a.read(r["ref"])[0] for r in definition["ZoneList"]] == rows, n
        assets.remove(resource(name))
        raw = pack.get(resource(name))
        assert raw[28:32] == b"DXT1" and raw[56:60] == b"ZIPO"
        pixels = zlib.decompress(raw[64:])
        assert (
            len(pixels) == SIZE * SIZE // 2
            and hashlib.md5(pixels).digest() == raw[32:48]
        )
        if redraw:
            assert render(uid, visual) == raw, n
    assert not assets
    print(
        "Battle previews",
        len(entries),
        "zones",
        sum(len(v[1]) for v in screens.values()),
    )
