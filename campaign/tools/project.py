"""Editable campaign plans in game XY coordinates. No game archives or runtime access."""

import math
import re
from uuid import uuid4

from regions import RED, WORLD, center, geography, routes, sh, sites
from terrain import BOUNDS, SCALE
from shapely.affinity import scale
from shapely.geometry import mapping, shape
from shapely.ops import split

VERSION = "rd.campaign/2"
LEGACY = "rd.campaign/1"
KINDS = ("zones", "links", "sites", "groups", "objectives", "events", "shop", "formationTemplates")
SIDES = ("red", "blue")
ZONE_SIDES = (*SIDES, "neutral")
GROUP_TYPES = (
    "ground",
    "helicopter",
    "fleet",
    "transportPlane",
    "air",
    "transportShip",
    "amphibious",
    "swim",
    "airborne",
    "other",
)
STATS = (
    ("morale", "maxMorale", "士气"),
    ("ap", "maxAP", "行动力"),
    ("cohesion", "maxCohesion", "凝聚力"),
    ("health", "maxHealth", "生命值"),
)


def group_defaults(group):
    # Missing red fields are inherited by the game. Do not convert them to zero.
    if (group["id"], group.get("template")) in (("g152", "152"), ("g95", "95")):
        red = group["id"] == "g152"
        return dict(
            category="ground",
            morale=5 if red else 6,
            maxMorale=8,
            ap=None if red else 2,
            maxAP=3,
            cohesion=None if red else 4,
            maxCohesion=4,
            health=3,
            maxHealth=3,
            moveCost=2,
            restCost=2,
        )
    return dict(
        category="ground",
        morale=None,
        maxMorale=None,
        ap=None,
        maxAP=None,
        cohesion=None,
        maxCohesion=None,
        health=None,
        maxHealth=None,
        moveCost=None,
        restCost=None,
    )


def fill_defaults(doc):
    doc.setdefault("formationTemplates", [])
    if doc.get("fixedNodes") == 2:
        from fleet_policy import refresh_deck_notes
        refresh_deck_notes(doc)
    for g in [*doc["groups"], *doc["formationTemplates"]]:
        g.setdefault("visionRange", None)
        g.setdefault("defaultVisibilityLevel", None)
    # Preserve legacy permissions, including sea routes and coastal approaches.
    for link in doc["links"]:
        link.setdefault("ground", link["kind"] == "land")
        link.setdefault("cost", 100)
    for z in doc["zones"]:
        z.setdefault("access", "open")
    for g in doc["groups"]:
        g.setdefault("minUnitPoints", None)
        g.setdefault("minUnitPercent", None)
        g.setdefault("survivalBase", "total")
        g.setdefault("canSurviveWithoutUC", None)
        g.setdefault("appearance", None)
        g.setdefault("ai", dict(mode=None, targets=[], purchases=[]))
        g.setdefault(
            "transport",
            dict(
                mode="none",
                initial="base",
                loadCost=None,
                unloadCost=None,
                loadAP="default",
                unloadAP="default",
                loadAlamo="default",
                unloadAlamo="default",
                transportTemplate="",
                returnGroup="",
                deck="shared",
            ),
        )
        for k, v in group_defaults(g).items():
            g.setdefault(k, v)
    return doc


NAMES = "广东 福建 桃园 新竹县 新竹市 苗栗 台中 彰化 云林 嘉义县 台南 高雄 屏东 台东 花莲 宜兰 新北 基隆 浙江 冲绳 金门 巴丹 澎湖 南投 台北 嘉义市 江西".split()
NAMES += ["海峡 " + r + str(i) for r in "ABC" for i in range(1, 5)] + [
    "北部海域",
    "南部海域",
    "东部海域",
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def geometry(poly):
    if poly.geom_type == "GeometryCollection":
        poly = sh.union_all([p for p in sh.get_parts(poly) if p.area > 0])
    return dict(geometry=mapping(poly), center=list(center(poly)))


def template():
    from pacific import apply_plan

    return apply_plan(islands_template())


def islands_template():
    from eastern import expand

    return expand(legacy_template())


def legacy_template():
    zones = geography()
    ids = {k: f"z{i:02}" for i, k in enumerate(zones, 1)}
    doc = dict(
        format=LEGACY,
        title="unfinished business",
        world=WORLD,
        bounds=list(BOUNDS),
        notes="",
        objectives=[],
        events=[],
        groups=[],
        shop=[],
        politicalPoints={"red": 40, "blue": 0},
    )
    doc["zones"] = [
        dict(
            id=ids[k],
            name=NAMES[i],
            source=k,
            side="red" if k in RED else "blue",
            terrain="land" if i < 27 else "sea",
            score=0,
            **geometry(p),
        )
        for i, (k, p) in enumerate(zones.items())
    ]
    doc["links"] = [
        dict(id=f"l{i:02}", a=ids[a], b=ids[b], kind="land", xy=list(pt), angle=angle)
        for i, (a, b, pt, angle) in enumerate(routes(dict(list(zones.items())[:27])), 1)
    ]
    doc["sites"] = [
        dict(id=f"s{i}", zone=ids[k], kind=kind.lower(), xy=list(pt))
        for i, (kind, k, pt) in enumerate(sites(zones), 1)
    ]
    for side, k, desc in [("red", "Fujian", 152), ("blue", "Hualien", 95)]:
        doc["groups"].append(
            dict(
                id="g" + str(desc),
                zone=ids[k],
                side=side,
                name=("红" if side == "red" else "蓝") + "方测试编制",
                arrival="start",
                template=str(desc),
                units=[],
                notes="",
            )
        )
    return fill_defaults(doc)


def lookup(doc, kind):
    return {row["id"]: row for row in doc[kind]}


def point(xy):
    require(
        len(xy) == 2 and all(type(x) in (int, float) and math.isfinite(x) for x in xy),
        "坐标无效",
    )
    return sh.Point(xy)


def resize_project(doc):
    """Rescale all XY data once, including the eastern island overlays."""
    factor = WORLD / doc["world"]
    for z in doc["zones"]:
        poly = scale(shape(z["geometry"]), factor, factor, origin=(0, 0))
        z["geometry"] = mapping(poly)
        z["center"] = [v * factor for v in z["center"]]
    for obj in doc["links"] + doc["sites"]:
        obj["xy"] = [v * factor for v in obj["xy"]]
    if "worldWidth" in doc:
        doc["worldWidth"] *= factor
        doc["islandWater"] = mapping(scale(shape(doc["islandWater"]), factor, factor, origin=(0, 0)))
    doc["world"] = WORLD


SITE_TERRAIN = {"airport": "land", "port": "land", "navalRefit": "sea", "seaAirport": "sea"}
CORRIDORS = {"ground", "sea", "air"}


def amphibious_edge(link):
    return link["kind"] == "coast" and not link["ground"]


def has_tactical_link(link):
    """The shared strategic flag is true when either endpoint has a TO sector."""
    return link["ground"] or link["kind"] != "land"


def entry_name(link, dest):
    return f"向{dest}方向（两栖）" if amphibious_edge(link) else "通往" + dest


def battle_links(doc, zone):
    """Filter endpoints without renumbering the underlying strategic Link_N."""
    at_sea = lookup(doc, "zones")[zone]["terrain"] == "sea"
    return {r["id"]: (i, r["b"] if r["a"] == zone else r["a"])
            for i, r in enumerate(doc["links"], 1)
            if zone in (r["a"], r["b"]) and has_tactical_link(r)
            and not (at_sea and amphibious_edge(r))}


def remove_amphibious_areas(plan):
    """Explicitly retire only the sea ends of air-only coastal approaches."""
    retired = {r["id"] for r in plan["links"] if amphibious_edge(r)}
    removed = 0
    for zone in plan["zones"]:
        battle = zone.get("battle")
        if not battle or zone["terrain"] != "sea":
            continue
        drop = {a["id"] for a in battle["areas"] if a["link"] in retired}
        if drop:
            battle["areas"] = [a for a in battle["areas"] if a["id"] not in drop]
            battle["spawns"] = [s for s in battle["spawns"] if s["area"] not in drop]
            removed += len(drop)
    return removed


def alamo_priorities(battle):
    """Return one shared area -> priority mapping for the scene and preview."""
    cores = [s for s in battle["spawns"] if s["kind"] == "alamo"]
    ranks = {}
    for i, s in enumerate(cores):
        # Legacy single-core projects were exported with an explicit 1.
        rank = s.get("alamoPriority", 1 if len(cores) == 1 else i)
        require(type(rank) is int and 0 <= rank <= 2147483647, "中央防区优先值须为非负整数")
        require(rank not in ranks.values(), "中央防区优先值重复，请调整分配顺序")
        require(s["area"] not in ranks, "同一区域只能有一个中央出生点")
        ranks[s["area"]] = rank
    return ranks


def clear_central_corridors(plan):
    """Explicit migration only. Never erase later edits on save or export."""
    removed = {}
    for z in plan["zones"]:
        battle = z.get("battle")
        if not battle or not any(z["id"] in (r["a"], r["b"]) and (r["ground"] or r["kind"] == "sea")
                                 for r in plan["links"]):
            continue  # Keep the original corridors on islands with no surface links.
        cores = alamo_priorities(battle)
        drop = [s for s in battle["spawns"] if s["area"] in cores and s["kind"] in CORRIDORS]
        if drop:
            removed[z["id"]] = drop
            battle["spawns"] = [s for s in battle["spawns"] if s not in drop]
    return removed


def check_battle(zone):
    battle = zone.get("battle")
    if battle is None:
        return
    require(isinstance(battle, dict) and
            re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", battle["map"]), "战术图编号无效")
    areas, spawns = battle["areas"], battle["spawns"]
    require(isinstance(areas, list) and isinstance(spawns, list), "战术区域或出生点列表无效")
    ids, bound, polys = set(), set(), {}
    for item in areas + spawns:
        ident = item["id"]
        require(re.fullmatch(r"[a-zA-Z][\w-]{0,80}", ident) and ident not in ids, "战术对象编号无效或重复")
        ids.add(ident)
    bounds = sh.box(0, 0, 10000, 10000)
    for area in areas:
        label, ring, link = area["name"], area["polygon"], area["link"]
        require(isinstance(label, str) and label.strip(), "区域名称不能为空")
        require(type(area["points"]) is int and 0 <= area["points"] <= 2147483647, "区域加分须为非负整数")
        # A removed route may be restored with undo. Keep its drawing as
        # an unassigned area until the next explicit tactical edit.
        require(isinstance(link, str) and (not link or (re.fullmatch(r"[a-zA-Z][\w-]{0,80}", link) and link not in bound)),
                "同一条战略通路不能绑定两个区域")
        bound.add(link)
        require(isinstance(ring, list) and 3 <= len(ring) <= 2048, "区域需要 3–2048 个顶点")
        poly = sh.Polygon([point(xy) for xy in ring])
        require(poly.is_valid and poly.area > 0 and bounds.covers(poly), label + " 的轮廓自交、越界或没有面积")
        for other in polys.values():
            require(not poly.relate_pattern(other, "T********"), label + " 与其他区域重叠")
        polys[area["id"]] = poly
    entries = set()
    cores = alamo_priorities(battle)
    require(not any(a["link"] and a["id"] in cores for a in areas), "中央防区不能同时绑定战略出口")
    for s in spawns:
        require(s["kind"] in ("start", "alamo", "ground", "sea", "air", "command", "fob"), "出生点类型无效")
        require(type(s["angle"]) is int and 0 <= s["angle"] < 360, "出生点方向须为 0–359°")
        require(s["area"] in polys and polys[s["area"]].covers(point(s["xy"])), "出生点须在所属区域内")
        if "crossScale" in s:
            require(s["kind"] in CORRIDORS, "仅增援箭头可设置横向缩放")
            point(s["crossScale"])
        if "tail" in s:
            require(s["kind"] in CORRIDORS, "仅增援箭头可设置生成端")
            # The native path projects the tail. Only the tip determines ownership.
            require(point(s["tail"]).distance(point(s["xy"])) > 0.001, "增援箭头的起点和终点不能重合")
            require(polys[s["area"]].contains(point(s["xy"])), "箭头尖端须在所属区域内部")
        if s["kind"] in ("start", "alamo"):
            require(s["area"] not in entries, "每区只能有一个入口或中央出生点")
            entries.add(s["area"])


def check_hierarchy(templates):
    """Headquarters have no inventory. Only their descendants own cards."""
    by_id = {p["id"]: p for p in templates}
    parents, assigned = set(), set()
    for p in templates:
        if p.get("airWingId"):
            wing = by_id.get(p["airWingId"])
            require(p.get("strategicHull") and wing and wing.get("virtual")
                    and wing["category"] == "air" and wing.get("nation") == p.get("nation")
                    and wing["side"] == p["side"] and wing["id"] not in assigned,
                    "舰载机群须为同方独立航空编制，且只能关联一艘母舰")
            assigned.add(wing["id"])
        if p.get("convoyId"):
            convoy = by_id.get(p["convoyId"])
            require(p.get("strategicHull") and convoy and not convoy.get("virtual")
                    and convoy.get("nation") == p.get("nation") and convoy["side"] == p["side"]
                    and not convoy.get("strategicHull"), "须关联同方独立登陆船团")
        if "virtual" in p:
            require(type(p["virtual"]) is bool, "虚拟上级标记无效")
        if p.get("virtual"):
            require(not p["units"] and not p.get("template") and not p.get("plannedUnits"),
                    "虚拟上级不能另带库存或原版编制")
        cursor, seen = p, {p["id"]}
        while cursor.get("parentId"):
            key = cursor["parentId"]
            require(key in by_id and by_id[key].get("virtual"), "编制的上级不存在或不是虚拟上级")
            require(key not in seen, "编制指挥关系成环")
            seen.add(key)
            parents.add(key)
            cursor = by_id[key]
            require(cursor["side"] == p["side"] and cursor.get("nation") == p.get("nation"),
                    "上下级编制的阵营与国别须一致")
        if p.get("parentId") and not p.get("virtual"):
            require(bool(p["units"]), "下属编制须有独立清单")
    require(all(not p.get("virtual") or p["id"] in parents for p in templates), "虚拟上级缺少下属")


def check(doc):
    if doc["format"] == LEGACY:
        require(
            doc["world"] in (1966080, 7864320) and doc["bounds"] == list(BOUNDS)
            and "worldWidth" not in doc and "islandWater" not in doc,
            "旧项目地图尺寸不符",
        )
        if doc["world"] != WORLD:
            resize_project(doc)
        width = WORLD
    else:
        from eastern import FRAME, WIDTH

        if (doc["format"] == VERSION and doc["world"] == 1966080 and WORLD != 1966080
                and doc.get("worldWidth") == WIDTH / SCALE and doc["bounds"] == list(FRAME)):
            resize_project(doc)
        require(
            doc["format"] == VERSION and doc["world"] == WORLD
            and doc.get("worldWidth") == WIDTH and doc["bounds"] == list(FRAME),
            "项目版本或地图尺寸不符",
        )
        width = WIDTH
        water = shape(doc["islandWater"])
        require(
            water.geom_type in ("Polygon", "MultiPolygon") and water.is_valid
            and water.area > 0 and sh.box(0, 0, width, WORLD).covers(water),
            "跨海战区水面轮廓无效",
        )
    require(isinstance(doc["title"], str) and doc["title"].strip(), "请填写战役名称")
    fill_defaults(doc)
    used = set()
    for kind in KINDS:
        require(isinstance(doc[kind], list), "项目缺少列表 " + kind)
        for row in doc[kind]:
            i = row["id"]
            require(
                re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,80}", i) and i not in used,
                "无效或重复的编号 " + i,
            )
            used.add(i)
            if kind not in ("links", "sites"):
                require(
                    isinstance(row["name"], str) and row["name"].strip(),
                    "名称不能为空 " + i,
                )
    zones, groups, objectives = [lookup(doc, k) for k in ("zones", "groups", "objectives")]
    polys = {}

    def integer(value, minimum=0):
        require(
            type(value) is int and minimum <= value <= 2147483647,
            "数值超出范围或不是整数",
        )

    for i, z in zones.items():
        p = shape(z["geometry"])
        require(
            p.geom_type in ("Polygon", "MultiPolygon")
            and p.is_valid
            and p.area > 1
            and p.contains(point(z["center"])),
            z["name"] + " 的轮廓或中心无效",
        )
        require(z["terrain"] in ("land", "sea") and z["side"] in ZONE_SIDES, "区块属性无效")
        integer(z["score"])
        check_battle(z)
        require(z["access"] in ("open", "redBlocked", "blueBlocked", "closed"), "区块通行限制无效")
        polys[i] = p
    total = sh.union_all(list(polys.values()))
    require(
        total.symmetric_difference(sh.box(0, 0, width, WORLD)).area < 1
        and abs(sum(p.area for p in polys.values()) - total.area) < 1,
        "区块发生重叠或留下空隙",
    )
    for s in doc["sites"]:
        require(
            s["zone"] in zones
            and SITE_TERRAIN.get(s["kind"]) == zones[s["zone"]]["terrain"]
            and polys[s["zone"]].contains(point(s["xy"])),
            "机场和港口须在陆区内，海军修复点和运输机机场须在海区内",
        )
    for r in doc["links"]:
        a, b = r["a"], r["b"]
        require(type(r["ground"]) is bool, "地面通行设置无效")
        integer(r["cost"], 1)
        require(
            a in zones and b in zones and a != b and math.isfinite(r["angle"]),
            "通路端点或角度无效",
        )
        require(r["kind"] == link_kind(zones[a], zones[b]), "通路类型与地形不符")
        if "scaleY" in r:
            scale_y = r["scaleY"]
            require(type(scale_y) in (int, float) and 1 < scale_y <= 25 and r["kind"] == "land",
                    "跨海通路缩放或类型无效")
            mid = point(r["xy"])
            require(any(zones[k]["terrain"] == "sea" and poly.contains(mid)
                        for k, poly in polys.items()), "跨海通路中心必须在海区")
            dx, dy = -math.sin(r["angle"]), math.cos(r["angle"])
            # Probe an interval around the offsets consistent with the five
            # scaled retail links. Keep the full segment inside each endpoint.
            for key, sign in ((a, -1), (b, 1)):
                segment = sh.LineString([(mid.x + sign*dx*d*scale_y, mid.y + sign*dy*d*scale_y)
                                         for d in (3000, 4000)])
                require(polys[key].contains(segment), "跨海通路端点偏离陆区 " + r["id"])
            continue
        require(
            all(polys[k].boundary.distance(point(r["xy"])) < 1 for k in (a, b)),
            "通路偏离公共边界 " + r["id"],
        )
    for g in groups.values():
        require(
            g["zone"] in zones and g["side"] in SIDES and g["arrival"] in ("start", "reserve"),
            "编制所属区域或属性无效",
        )
        ai = g["ai"]
        require(isinstance(ai, dict), "AI 计划格式无效")
        if ai["mode"] is not None:
            integer(ai["mode"])
        require(isinstance(ai["targets"], list), "AI 目标序列格式无效")
        for step in ai["targets"]:
            require(isinstance(step, dict) and step.get("kind") in ("zone", "follow"), "AI 目标类型无效")
            ref = step.get("ref")
            if step["kind"] == "zone":
                require(ref in zones, g["name"] + " 的 AI 目标区块不存在")
            else:
                require(ref in groups and ref != g["id"], g["name"] + " 的 AI 跟随对象不存在或为自身")
        require(isinstance(ai["purchases"], list), "AI 预购表格式无效")
        for purchase in ai["purchases"]:
            integer(purchase["turn"])
            ids = purchase["zones"]
            require(
                isinstance(ids, list)
                and ids
                and all(i in zones for i in ids)
                and len(set(ids)) == len(ids),
                g["name"] + " 的 AI 预购需要有效且不重复的出场区块",
            )
    check_hierarchy(doc["formationTemplates"])
    template_names = set()
    for preset in doc["formationTemplates"]:
        name = preset["name"].strip().casefold()
        require(name not in template_names, "编制模板名称重复")
        template_names.add(name)
        require(preset.get("side") in SIDES and not preset["transport"]["returnGroup"]
                and not {"zone", "ai", "arrival"}.intersection(preset), "编制模板不能绑定出场位置或其他棋子")
    for g in [*groups.values(), *doc["formationTemplates"]]:
        require(isinstance(g["units"], list), "编制缺少单位列表")
        if "strategicHull" in g:
            hull = g["strategicHull"]
            require(isinstance(hull, dict) and set(hull) == {"name", "count"}
                    and isinstance(hull["name"], str) and hull["name"].strip()
                    and not g.get("virtual") and not g.get("parentId") and g["category"] == "fleet"
                    and g["units"] and not g.get("template"), "战略舰体须独立成舰队，仅携带明确载荷")
            integer(hull["count"], 1)
            require(not any(i in {156029, 159912} for u in g["units"]
                            for i in (u.get("unitId"), u.get("transportId"))), "舰体不能加入战术载荷")
        require(isinstance(g.get("plannedUnits", []), list), "拟增单位须为列表")
        for proposal in g.get("plannedUnits", []):
            require(set(proposal) == {"code", "name", "count", "price", "notes"}
                    and all(isinstance(proposal[k], str) and proposal[k].strip()
                            for k in ("code", "name", "notes")), "拟增单位缺少说明或错误绑定游戏编号")
            integer(proposal["count"], 1)
            integer(proposal["price"], 1)
        require(g["category"] in GROUP_TYPES, "未知编制大类")
        t = g["transport"]
        require(t["mode"] in ("none", "sea", "air") or (g["category"] in ("swim", "ground", "amphibious", "helicopter") and t["mode"] == "dual"), "运输类型无效")
        require(
            t["initial"] in ("base", "loaded") and t["deck"] in ("shared", "separate"), "运输形态无效"
        )
        if t["mode"] == "dual" or g["category"] == "swim":
            require(t["initial"] == "base" and t["deck"] == "shared" and not t["returnGroup"],
                    "两栖突击与双转换须以本体出场，共用库存并返回本体")
        for key in ("loadCost", "unloadCost"):
            if t[key] is not None:
                integer(t[key])
        for key in ("loadAP", "unloadAP", "loadAlamo", "unloadAlamo"):
            require(t[key] in ("default", "yes", "no"), "运输转换选项无效")
        if t["returnGroup"]:
            target = groups.get(t["returnGroup"])
            require(target and target["side"] == g["side"], "卸载结果必须是同阵营编制")
        for initial, maximum, label in STATS:
            for key in (initial, maximum):
                if g[key] is not None:
                    integer(g[key])
            if g[initial] is not None and g[maximum] is not None:
                require(g[initial] <= g[maximum], g["name"] + "的开局" + label + "超过上限")
        if g["visionRange"] is not None:
            integer(g["visionRange"], -1)
        for key in ("moveCost", "restCost", "minUnitPoints", "defaultVisibilityLevel"):
            if g[key] is not None:
                integer(g[key])
        flag = g["canSurviveWithoutUC"]
        pct = g.get("minUnitPercent")
        require(pct is None or (type(pct) in (float, int) and 0 <= pct <= 100),
                "最小允许存续百分比应在 0 至 100 之间")
        require(g.get("survivalBase", "total") in ("total", "main"), "存续百分比基数无效")
        require(flag is None or type(flag) is bool, "无指挥存续选项必须是布尔值或留空")
        appearance = g["appearance"]
        if appearance is not None:
            require(isinstance(appearance, dict) and appearance.get("kind") in ("unit", "mesh")
                    and isinstance(appearance.get("name"), str) and appearance["name"].strip(),
                    "棋子外形无效")
            integer(appearance.get("id"), 1)
        for unit in g["units"]:
            require(
                isinstance(unit["unit"], str) and unit["unit"].strip(),
                "单位名或编号不能为空",
            )
            if "unitId" in unit:
                integer(unit["unitId"], 1)
            if unit.get("transportId") is not None:
                integer(unit["transportId"], 1)
                require("unitId" in unit and unit["transportId"] != unit["unitId"], "载具缺少主单位或与主单位重复")
            integer(unit["count"], 1)
            integer(unit["level"])
            require(unit["level"] <= 4, "经验等级须在 0–4 之间")
    offers = lookup(doc, "shop")
    for side in SIDES:
        integer(doc["politicalPoints"][side])
    for offer in offers.values():
        require(
            offer["group"] in groups and offer["zone"] in zones,
            "购买项引用的编制或区块不存在",
        )
        require(offer["state"] in ("open", "locked"), "购买状态无效")
        for field in ("price", "turn", "order"):
            integer(offer[field])
        integer(offer["stock"], 1)
        integer(offer["slot"], 1)
        require(offer["slot"] <= 8, "生产槽位须在 1–8 之间")
        for field in ("category", "division", "country"):
            require(isinstance(offer[field], str), "购买分类或编组格式错误")
    done = set()

    def follow(obj, pending):
        key = obj["id"]
        if key in done:
            return
        require(key not in pending, "目标前置关系出现循环")
        require(obj["kind"] in ("main", "side"), "目标类型无效")
        for ref in [obj["parent"], obj["requires"]]:
            if ref != "":
                require(ref in objectives, "前置目标不存在")
                follow(objectives[ref], pending | {key})
        done.add(key)

    for obj in objectives.values():
        follow(obj, set())
    for item in [*objectives.values(), *doc["events"]]:
        integer(item["turn"])
        require(item["side"] in SIDES, "条件阵营无效")
        require(
            item["when"]
            in (
                "turn",
                "control",
                "all",
                "score",
                "complete",
                "flag",
                "onMap",
                "destroyed",
                "inZone",
            ),
            "条件类型无效",
        )
        if item["when"] in ("onMap", "destroyed", "inZone"):
            require(item["watch"] in groups, "请指定触发条件所需的编制")
        require(item["zone"] in zones, "条件区块不存在")
        integer(item["threshold"])
        ref = item["requires"]
        require(
            (ref in objectives and ref != item["id"]) if item["when"] == "complete" else not ref,
            "请指定另一项目标",
        )
        require(item["when"] != "flag" or item["flag"].strip(), "请填写变量名")
        if item["id"] in objectives:
            require(
                item["result"] in ("none", "win", "lose", "points", "flag"),
                "目标结果无效",
            )
            integer(item["reward"])
            require(
                item["result"] != "flag" or item["setFlag"].strip(),
                "请填写要设置的变量",
            )
        else:
            integer(item["order"])
            require(
                item["action"]
                in (
                    "spawn",
                    "points",
                    "flag",
                    "message",
                    "win",
                    "lose",
                    "settle",
                    "check",
                    "unlock",
                    "lock",
                ),
                "事件动作无效",
            )
            if item["action"] in ("unlock", "lock"):
                require(item["offer"] in offers, "请选择购买菜单条目")
            integer(item["points"])
            require(item["target"] in zones, "事件目的地无效")
            require(
                item["action"] != "flag" or item["setFlag"].strip(),
                "请填写要设置的变量",
            )
            require(item["action"] != "spawn" or item["group"] in groups, "请指定出场编制")
            require(not item["group"] or item["group"] in groups, "引用了已删除的编制")
    return doc


def link_kind(a, b):
    return a["terrain"] if a["terrain"] == b["terrain"] else "coast"


def border(p, q):
    return sh.line_merge(sh.intersection(p.boundary, q.boundary, grid_size=0.001 * SCALE))


def add_link(doc, a, b, xy):
    zones = lookup(doc, "zones")
    require(a != b, "请选择另一区块")
    left, right = zones[a], zones[b]
    lines = border(shape(left["geometry"]), shape(right["geometry"]))
    require(lines.length > 1, "两区没有共同边界")
    pos = point(xy)
    line = min(sh.get_parts(lines), key=pos.distance)
    dist = line.project(pos)
    margin = min(line.length / 2, 6000 * SCALE)
    at = max(margin, min(dist, line.length - margin))
    x, y = line.interpolate(at - margin).coords[0]
    u, v = line.interpolate(at + margin).coords[0]
    doc["links"].append(
        dict(
            id="l" + uuid4().hex[:10],
            a=a,
            b=b,
            kind=link_kind(left, right),
            ground=True,
            cost=100,
            xy=list(line.interpolate(at).coords[0]),
            angle=math.atan2(v - y, u - x),
        )
    )


def cut(doc, i, points):
    z = lookup(doc, "zones")[i]
    poly = shape(z["geometry"])
    require(2 <= len(points) <= 500, "至少点击两个切割点")
    line = sh.LineString([point(p) for p in points])
    require(line.is_simple and line.length > 1, "切线不能自交或重合")
    coords = list(line.coords)
    for a, b in [(0, 1), (-1, -2)]:
        if poly.covers(sh.Point(coords[a])):
            x, y = coords[a]
            dx, dy = x - coords[b][0], y - coords[b][1]
            length = math.hypot(dx, dy)
            require(length > 1, "端点重合")
            coords[a] = (x + dx * WORLD * 2 / length, y + dy * WORLD * 2 / length)
    line = sh.LineString(coords)
    require(line.is_simple, "请将切线两端延伸到区块之外")
    parts = [p for p in split(poly, line).geoms if p.area > 0]
    require(len(parts) > len(sh.get_parts(poly)), "切线未切开选区，请从边界一侧画到另一侧")
    # A jagged coastline may create many small fragments. Group by side.
    sides = [[], []]
    for p in parts:
        pt = p.representative_point()
        t = line.project(pt)
        x, y = line.interpolate(max(0, t - 1)).coords[0]
        u, v = line.interpolate(min(line.length, t + 1)).coords[0]
        sides[int((u - x) * (pt.y - y) > (v - y) * (pt.x - x))].append(p)
    large, small = sorted(map(sh.union_all, sides), key=lambda p: -p.area)
    require(small.area > 1, "切割产生空区，请调整折线")
    new = "z" + uuid4().hex[:10]
    z.update(geometry(large))
    doc["zones"].append(
        {
            **{key: value for key, value in z.items() if key != "battle"},
            **geometry(small),
            "id": new,
            "source": "",
            "score": 0,
            "name": z["name"] + " · 分区",
        }
    )
    for row in doc["sites"] + doc["links"]:
        pt = point(row["xy"])
        if small.distance(pt) < large.distance(pt):
            for key in ("zone", "a", "b"):
                if row.get(key) == i:
                    row[key] = new
    return new


def merge(doc, i, j):
    zones = lookup(doc, "zones")
    a, b = zones[i], zones[j]
    require(i != j and a["terrain"] == b["terrain"], "请选择地形相同的另一区块")
    p, q = shape(a["geometry"]), shape(b["geometry"])
    require(border(p, q).length > 1, "只能合并相邻区块")
    a.update(geometry(p | q))
    a["score"] += b["score"]
    if b.get("battle") and not a.get("battle"):
        a["battle"] = b["battle"]
    doc["zones"].remove(b)
    for group in doc["groups"]:
        ai = group.get("ai")
        if not ai:
            continue
        # Repeated objectives are significant. ZoneList is a set of choices.
        for step in ai["targets"]:
            if step["kind"] == "zone" and step["ref"] == j:
                step["ref"] = i
        for purchase in ai["purchases"]:
            purchase["zones"] = list(dict.fromkeys(i if z == j else z for z in purchase["zones"]))
    for kind in KINDS[1:]:
        for row in doc[kind]:
            for key in ("zone", "target", "a", "b"):
                if row.get(key) == j:
                    row[key] = i
    doc["links"] = [r for r in doc["links"] if r["a"] != r["b"]]
    return i
