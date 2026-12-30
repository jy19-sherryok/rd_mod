"""Campaign game-design records, area meshes and briefing media."""

import hashlib
import json
import struct
import subprocess
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scenario_io import Scenario, align_scenario, read_areas
from formats import dictionary, extend_dictionary
from ndf_source import Builder
from regions import main, preview, sh
from project import template, shape, has_tactical_link
from relief import SEA, surface
from terrain import OFFSET
from shapely.affinity import translate

# Retail areas sit about 2,000 units back from a shared edge, on each side.
INSET = 4000


def engine_xy(point):
    return [v + OFFSET for v in point]


def link_fields(link):
    # LinkCost belongs to the edge. APCostMove belongs to a battlegroup.
    raw = ints(8, 3, link["cost"])
    # The shared link flag is still needed for the land-side entrance.
    if has_tactical_link(link):
        raw += ints(9, 0) + b"\1"
    if link["ground"]:
        raw += ints(25, 0) + b"\1"
    if link["kind"] == "sea":
        raw += ints(10, 0) + b"\1"
    return raw + ints(11, 0) + b"\1"


def ints(*v):
    return struct.pack("<" + "I" * len(v), *v)


def localisation(data, names, chinese):
    existing = dictionary(data)
    values = {k: labels[int(chinese)].encode("utf-16-le") for k, labels in names.items()}
    added = {k: v for k, v in values.items() if k not in existing}
    replaced = {k: v for k, v in values.items() if k in existing and existing[k] != v}
    if not added and not replaced:
        return data
    result = extend_dictionary(data, added, replaced)
    assert dictionary(result) == {**existing, **values}
    return result


def cost_arrow(link):
    # Leave the native tactical entry at the centre. Draw the two halves
    # in the border layer so neither picking nor movement gets a new edge.
    origin = np.array(engine_xy(link["xy"]))
    x = np.array([-np.sin(link["angle"]), np.cos(link["angle"])])
    axes = np.array([x, [-x[1], x[0]]]) * 1000
    parts = []
    for side in (-1, 1):
        path = [[9, 0], [17, 0], [25, 9], [36, -9], [46, 0], [55, 0]]
        head = [[51, -14], [72, 0], [51, 14]]
        shaft = sh.LineString(origin + path @ (side * axes))
        parts.append(shaft.buffer(3_500, cap_style="flat", join_style="mitre", mitre_limit=2))
        parts.append(sh.Polygon(origin + head @ (side * axes)))
    return sh.union_all(parts)


def area_mesh(poly, sample, arrows=()):
    # Fill, picking contour and border strips have independent index ranges.
    vertices, triangles = [], []

    def add(points, weight):
        vertices.extend([x, y, SEA, 7450, weight] for x, y in points)

    # Bound triangle diameters for picking, and sample the interior relief.
    x0, y0, x1, y1 = poly.bounds
    step = 230400
    x, y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    boxes = sh.box(x.ravel(), y.ravel(), x.ravel() + step, y.ravel() + step)
    pieces = sh.intersection(poly, boxes)
    cells = sh.get_parts(sh.constrained_delaunay_triangles(pieces))
    middle = len(cells) // 2
    groups = []
    for batch in [cells[:middle], cells[middle:]]:
        v, t = len(vertices), len(triangles)
        for cell in batch:
            i = len(vertices)
            add(list(sh.orient_polygons(cell, exterior_cw=True).exterior.coords)[:3], 1)
            triangles.append([i, i + 1, i + 2])
        groups.append((t, len(triangles) - t, v, len(vertices) - v))
    ring = sh.orient_polygons(main(poly)).exterior
    first = len(vertices)
    add(list(ring.coords)[:-1], 0)
    count = len(vertices) - first
    v, t = len(vertices), len(triangles)
    for face in sh.get_parts(sh.orient_polygons(poly)):
        if face.area < 1:
            continue
        for line in [face.exterior, *face.interiors]:
            pts = np.array(line.coords)
            diff = np.diff(pts, axis=0)
            normal = np.column_stack((-diff[:, 1], diff[:, 0]))
            normal /= np.maximum(1, np.linalg.norm(normal, axis=1, keepdims=True))
            mean = (normal + np.roll(normal, 1, axis=0)) * 0.5
            normal = mean / np.maximum(0.25, np.sum(mean * mean, axis=1, keepdims=True))
            i = len(vertices)
            add(pts + np.vstack([normal, normal[0]]) * 3225, 1)
            j = len(vertices)
            add(pts, 0)
            for k in range(len(pts) - 1):
                triangles.extend([[i + k, j + k + 1, i + k + 1], [i + k, j + k, j + k + 1]])
    for arrow in arrows:
        clipped = arrow.intersection(poly)
        for cell in sh.get_parts(sh.constrained_delaunay_triangles(clipped)):
            i = len(vertices)
            add(list(sh.orient_polygons(cell).exterior.coords)[:3], 0.125)
            triangles.append([i, i + 1, i + 2])
    assert len(vertices) < 65536
    vertices = np.asarray(vertices, "<f4")
    vertices[:, 2] = sample(vertices[:, :2])
    return (
        b"AREA"
        + ints(2, *groups[0], *groups[1])
        + b"AREA"
        + ints(t, len(triangles) - t, v, len(vertices) - v)
        + b"AREA"
        + ints(first, count)
        + b"AREA"
        + ints(len(vertices), len(triangles))
        + vertices.tobytes()
        + b"AREA"
        + np.array(triangles, "<u4").tobytes()
        + b"AREA"
        + ints(0)
        + b"AREAEND0"
    )


def drawing(part, rows, zones, sample, links=()):
    arrows = {}
    for link in links:
        if link["ground"] and link["kind"] == "land" and link["cost"] == 200:
            arrow = cost_arrow(link)
            for end in ("a", "b"):
                arrows.setdefault(link[end], []).append(arrow)
    areas = read_areas(part)[3]
    end = part.index(b"AREAEND0") + 8
    out = bytearray(part[:end])
    assert struct.unpack_from("<I", out, 28)[0] == len(areas)
    struct.pack_into("<I", out, 28, len(zones) + 1)
    for i, (title, poly) in enumerate(zones.items(), 1):
        row = rows[title]
        if i < len(areas):
            name = areas[i]["name"].encode()
        else:
            name = ("zone_{" + str(uuid5(NAMESPACE_URL, "CampDyn_UB/" + row["id"])) + "}").encode()
        anchor = engine_xy(row["center"])
        height = sample(anchor)[0]
        poly = translate(poly.buffer(-INSET, quad_segs=2), OFFSET, OFFSET)
        if poly.is_empty or not poly.contains(sh.Point(anchor)):
            raise ValueError("渲染留缝后战区中心不在区内 " + title)
        out.extend(b"AREA" + ints(2, i, len(name)) + name + bytes(-len(name) % 4))
        out.extend(b"AREA" + struct.pack("<3f", *anchor, height))
        # Long straight boundaries need intermediate samples to follow ridges.
        if row["terrain"] == "land":
            poly = sh.segmentize(poly, 60000)
        out.extend(area_mesh(poly, sample, arrows.get(row["id"], ())))
    struct.pack_into("<I", out, 8, len(out) - 12)
    assert len(read_areas(out)[3]) == len(zones) + 1
    return bytes(out)


ENGLISH = dict(
    zip(
        ("350100", "350200", "350300", "350400", "350500", "350600", "350700", "350800", "350900"),
        "Fuzhou Xiamen Putian Sanming Quanzhou Zhangzhou Nanping Longyan Ningde".split(),
    )
)
ENGLISH.update(BatanesSouth="Batan South", BatanesNorth="Batan North", Yaeyama="Iriomote-Ishigaki")
ENGLISH.update(GreenIsland="Green Island", Lanyu="Lanyu")


ENGLISH.update({
    "日本海": "Sea of Japan",
    "新北西": "West New Taipei", "新北东": "East New Taipei", "淡水河口": "Tamsui Estuary",
    "马祖列岛": "Matsu", "日本方向": "Japan", "太平洋方向": "Pacific", "关岛方向": "Guam",
    "东沙群岛": "Pratas Islands", "宫古北": "North Miyako", "宫古南": "South Miyako", "温州海域": "Wenzhou",
    "东海": "East China Sea", "南海方向": "South China Sea", "关岛": "Guam",
})


def strategic_plan(plan=None):
    plan = template() if plan is None else plan
    titles = {}
    separate_guam = any(r["name"] == "关岛" for r in plan["zones"])
    for r in plan["zones"]:
        label = r["source"] or r["name"]
        titles[r["id"]] = ("Guam Approach" if separate_guam and label == "关岛方向"
                           else ENGLISH.get(label, label))
    rows = {titles[r["id"]]: r for r in plan["zones"]}
    if len(rows) != len(plan["zones"]):
        raise ValueError("战区内部名称重复")
    zones = {name: shape(z["geometry"]) for name, z in rows.items()}
    paths = [(titles[r["a"]], titles[r["b"]], r["xy"], r["angle"]) for r in plan["links"]]
    facilities = [(s["kind"], titles[s["zone"]], s["xy"]) for s in plan["sites"]]
    return rows, zones, paths, facilities


def sector_deck_type(zone):
    # The strategic pre-battle roster reads DeckUnitesType independently of
    # the tactical map's mixed-mode flag. Retail Sonchon uses 2 (land + sea).
    return {"land": 2, "sea": 1}[zone["terrain"]]


def sector_slots(a, other, rows):
    # Reserve the original departure keys and use sea maps only at sea.
    slots = {i: a.read(i)[0] for i in range(146, 291) if a.cls(i) == a.cls(152)}
    pinned = {"z02": 212, "z15": 275, "z25": 229, "z56": 230, "z0d0ea9c646": 161}
    used = {f["MapGUID"] for f in slots.values()}
    extra = []
    sea_maps, spare_labels = [], []
    for i in range(len(other.objects)):
        if other.cls(i) == a.cls(152):
            f = other.read(i)[0]
            if not f.get("MapGUID"):
                continue
            if f["MapGUID"] in used:
                if f.get("IsTerre"):
                    spare_labels.append(f)
            elif f.get("IsTerre") or f.get("IsMer"):
                (sea_maps if f.get("IsMer") else extra).append(f)
                used.add(f["MapGUID"])
    # Keep the tactical maps previously assigned to Fujian and the islands.
    fixed = {f"z{i}": f for i, f in enumerate(extra[:13], 43)}
    pools = {"land": [], "sea": []}
    for i, f in slots.items():
        if i not in pinned.values():
            pools["sea" if f.get("IsMer") else "land"].append((i, f))
    pools["land"].extend((None, f) for f in extra[13:])
    # The Korean campaign repeats the same naval localisation keys. Pair
    # its unused sea maps with spare keys from duplicate land map GUIDs.
    for sea, label in zip(sea_maps, spare_labels):
        pools["sea"].append((None, dict(sea, SectorName=label["SectorName"], Name=label["Name"])))
    for row in rows.values():
        key = row["id"]
        if key == "zGuam":
            # The SKW off-board airfield has no tactical map or land access.
            airfield = other.read(297)[0]
            assert airfield["SectorName"] == "Fukuoka" and "MapGUID" not in airfield
            yield None, airfield
        elif key in pinned:
            i = pinned[key]
            yield i, slots[i]
        elif key in fixed:
            yield None, fixed[key]
        else:
            pool = pools[row["terrain"]]
            if not pool:
                raise ValueError("缺少可用战术地图 " + row["name"])
            yield pool.pop(0)


def opening(data, work, dev, extra_scenario, extra_dev, field, plan=None, sector_names=None):
    sample = surface(field)
    sc = Scenario(data)
    a = sc.ndf
    b = Builder(a)
    plan = template() if plan is None else plan
    rows, zones, paths, facilities = strategic_plan(plan)
    keys = {v.decode("utf-16-le"): k for k, v in dictionary(dev).items()}
    extra = {v.decode("utf-16-le"): k for k, v in dictionary(extra_dev).items()}
    names = {}
    records = []

    def prefix(oid, name, key):
        guid = uuid5(NAMESPACE_URL, "CampDyn_UB/" + key).bytes_le
        return (ints(a.classes.index(a.cls(oid)), 5) + b.encode(b.string(name))
                + ints(6) + b.encode(b.string("Sector")) + ints(7) + b.encode((26, guid)))

    donors = sector_slots(a, Scenario(extra_scenario).ndf, rows)
    for (title, row), (oid, fields) in zip(rows.items(), donors, strict=True):
        sea = row["terrain"] == "sea"
        assert sea == bool(fields.get("IsMer"))
        token = (keys if oid else extra)[fields["SectorName"]]
        if sector_names is not None:
            sector_names[row["id"]] = fields["SectorName"]
        if oid:
            _, spans = a.read(oid)
            raw = a.objects[oid][: spans["SectorName"][1] - a.object_offsets[oid]]
        else:
            oid = 152
            label = fields["SectorName"].encode("utf-16-le")
            raw = prefix(oid, fields["Name"], "sector/" + row["id"]) + ints(12, 8, len(label)) + label
        assert token not in names
        names[token] = (title.removesuffix(" City"), row["name"])
        if fields.get("MapGUID"):
            raw += ints(13) + b.encode(b.string(fields["MapGUID"]))
        raw += ints(14, 3, 2 if sea else 1, 18 if sea else 15, 0) + b"\1"
        if row["side"] != "neutral":
            raw += ints(20 if row["side"] == "red" else 16, 0) + b"\1"
        raw += ints(b.props[a.cls(oid), "DeckUnitesType"], 3, sector_deck_type(row))
        if row["score"]:
            raw += ints(26, 3, row["score"])
        for side, prop in (("red", 17), ("blue", 23)):
            if row["access"] in (side + "Blocked", "closed"):
                raw += ints(prop, 0) + b"\1"
        if oid == 212:
            raw += ints(29, 0) + b"\1"
        pos = engine_xy(row["center"])
        records.append((oid, raw, [*pos, sample(pos)[0]], None))

    for j, link in enumerate(plan["links"], 1):
        oid = 166
        raw = prefix(oid, f"Link_{j}", "link/" + link["id"]) + link_fields(link)
        pos = engine_xy(link["xy"])
        records.append((oid, raw, [*pos, sample(pos)[0]], link["angle"]))

    producers = set()
    if plan.get("day0"):
        from day0_build import producer_sites, site_key
        producers = {site["id"] for site, _ in producer_sites(plan)}
    for j, (site, (kind, title, pos)) in enumerate(zip(plan["sites"], facilities), 1):
        pos = engine_xy(pos)
        side = rows[title]["side"]
        oid = {
            "airport": {"z56": 225, "zGuam": 236}.get(site["zone"], 175),
            "port": 202 if side == "red" else 216,
            "navalRefit": 157,
            "seaAirport": 163,
        }[kind]
        # Preserve the stock descriptor, but take allegiance from the editor.
        raw = prefix(oid, f"UnitSpawnPosition_{j}", "site/" + site["id"])
        descriptor = ("$/GFX/Everything/" + site_key(site) if site["id"] in producers
                      else a.read(oid)[0]["Private_UnitDescriptor"])
        raw += ints(21) + b.encode(b.string(descriptor))
        if side == "neutral":
            raw += ints(22, 3, 3)
        elif side == "red":
            raw += ints(22, 3, 1, 24, 0) + b"\1"
        else:
            raw += ints(28, 0) + b"\1"
        records.append((oid, raw, [*pos, sample(pos)[0]], None))
    size = len(records)
    b.add(
        a.cls(0),
        {"GameDesignItemList": (17, [b.ref(i + 1, a.cls(1)) for i in range(size)])},
    )
    for j, (oid, raw, pos, rotation) in enumerate(records):
        item = {"Position": (11, pos), "AddOn": b.ref(size + j + 1, a.cls(oid))}
        if rotation is not None:
            item["Rotation"] = (5, rotation)
            link = plan["links"][j - len(rows)]
            if "scaleY" in link:
                item["Scale"] = (11, [1., link["scaleY"], 1.])
        b.add(a.cls(1), item)
    b.objects.extend(row[1] for row in records)
    parts = [drawing(sc.parts[0], rows, zones, sample, plan["links"]), b.emit(), sc.parts[2]]
    result = bytearray(data[:36] + b"".join(ints(len(p)) + p for p in parts))
    result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
    result = align_scenario(bytes(result))
    check = Scenario(result)
    for i in range(2 * size + 1):
        check.ndf.read(i)
    for i, row in enumerate(rows.values(), size + 1):
        assert check.ndf.read(i)[0]["DeckUnitesType"] == sector_deck_type(row), row["id"]
    preview(zones, paths, facilities, work, rows)
    (work / "layout.json").write_text(
        json.dumps(dict(sectors=list(zones), paths=paths, kinds=[r["kind"] for r in plan["links"]], sites=facilities), indent=2)
    )
    return result, names


def briefing(work):
    frame = Image.new("RGB", (1280, 960), "#0f202c")
    preview = Image.open(work / "preview.png").resize((1367, 960))
    frame.paste(preview, (500, 0))
    gradient = Image.linear_gradient("L").rotate(90).resize(frame.size)
    frame = Image.composite(
        frame,
        Image.new("RGB", frame.size, "#0f202c"),
        gradient.point(lambda x: max(0, min(160, 3 * (x - 107)))),
    )
    draw = ImageDraw.Draw(frame)

    def line(pos, text, size, color="white", regular=False):
        draw.text(
            pos,
            text,
            fill=color,
            font=ImageFont.truetype("arial.ttf" if regular else "arialbd.ttf", size),
        )

    line((57, 52), "STRATEGIC MAP     /     TAIWAN STRAIT", 23, "#96cad7")
    draw.rectangle((59, 110, 150, 116), fill="#e99a78")
    line((53, 146), "unfinished business", 78)
    line((59, 268), "RED   /   PLAYER", 24, "#ffb497")
    line((345, 268), "BLUE   /   COMPUTER", 24, "#8cd5ff")
    line((59, 315), "Mainland", 28, regular=True)
    line((345, 315), "Islands and sea", 28, regular=True)
    draw.rectangle((0, 450, 1280, 960), fill="#10232f")
    frame.save(work / "briefing.png")
    files = {}
    for suffix, codec in [("wmv", "wmv2"), ("webm", "libvpx")]:
        dest = work / ("ub." + suffix)
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-loop",
                "1",
                "-framerate",
                "12",
                "-i",
                str(work / "briefing.png"),
                "-t",
                "4",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                codec,
                "-b:v",
                "1600k",
                str(dest),
            ],
            check=True,
        )
        files["assets\\videos\\campagne\\ub." + suffix] = dest.read_bytes()
    return files
