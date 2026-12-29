"""One-time map migration for the existing Day 0 project. Coordinates are lon, lat."""
import csv
import math
from collections import Counter
from pathlib import Path

from project import check, shape, sh
from shapely.ops import nearest_points

# OurAirports identifiers and ARPs. Off-map bases use inset symbols.
AIR = {
    "广东": ("ZGOW",116.5033,23.552), "浙江": ("ZSWZ",120.853465,27.910572),
    "江西": ("ZSSR",117.9643,28.3797), "福州": ("ZSFZ",119.672524,25.929254),
    "泉州": ("ZSQZ",118.588599,24.795855), "厦门": ("ZSAM",118.127454,24.543889),
    "台北": ("RCSS",121.552822,25.067244), "桃园": ("RCTP",121.233002,25.0777),
    "新竹": ("RCPO",120.939003,24.818001), "台中": ("RCMQ",120.621002,24.2647),
    "嘉义": ("RCKU",120.390544,23.462577), "台南": ("RCNN",120.206001,22.950399),
    "高雄": ("RCKH",120.349998,22.577101), "屏东": ("RCDC",120.461712,22.672579),
    "台东": ("RCFN",121.101794,22.754856), "花莲": ("RCYU",121.617991,24.023163),
    "金门": ("RCBS",118.359001,24.4279), "澎湖": ("RCQC",119.627998,23.568701),
    "西表·石垣": ("ROIG",124.245,24.396389), "冲绳": ("ROAH",127.639804,26.192437),
    "巴丹北岛": ("RPLT",121.809969,20.722521), "巴丹南岛": ("RPUO",121.980003,20.4513),
    "东沙群岛": ("RCLM",116.721001,20.7066),
}
PORT = {
    "福州": ("马尾",119.43515,26.000305), "厦门": ("厦门港",118.066667,24.45),
    "泉州": ("后渚",118.683333,24.883333), "广东": ("汕头港",116.666667,23.331667),
    "浙江": ("温州港",120.80306,27.97194), "淡水河口": ("台北港",121.358056,25.163611),
    "基隆": ("基隆港",121.739583,25.157361), "宜兰": ("苏澳港",121.875556,24.594444),
    "台中": ("台中港",120.516944,24.29), "花莲": ("花莲港",121.626389,23.986389),
    "高雄": ("高雄港第一港口",120.256944,22.616944), "台南": ("安平港",120.165,22.969167),
    "金门": ("水头",118.285278,24.422778), "澎湖": ("马公港",119.551667,23.561667),
    "兰屿": ("开元港",121.508002,22.057847), "西表·石垣": ("石垣港",124.133333,24.333333),
    "冲绳": ("那霸港",127.67028,26.21065),
}
INSETS = {"夏威夷", "关岛", "日本海", "关岛方向"}


BASE = 35000  # Diameter of grid::Land in counter_grid.h


def inset_facilities(plan):
    """Move only edge markers. Keep ports and airfields on their own island."""
    from opening import INSET

    def arrange(points, face, margin):
        safe = face.buffer(-margin, quad_segs=64)
        if safe.is_empty:
            return None
        # Day 0 has at most two icons per island. Try either priority when
        # the two nearest projections would collide at a cape.
        candidates = []
        for order in (list(points), list(reversed(points))):
            placed = {}
            for key in order:
                pt = points[key]
                if pt.distance(face.boundary) >= BASE:
                    if any(pt.distance(other) < BASE for other in placed.values()):
                        break
                    placed[key] = pt
                    continue
                area = safe
                for other in placed.values():
                    area = area.difference(other.buffer(BASE + 25, quad_segs=64))
                if area.is_empty:
                    break
                placed[key] = nearest_points(pt, area)[1]
            else:
                candidates.append(placed)
        return min(candidates, default=None, key=lambda loc: sum(
            points[k].distance(v)**2 for k, v in loc.items()))

    icons = {s["id"]: s for s in plan["sites"] if s["kind"] in ("airport", "seaAirport", "port")}
    margins = {}
    for zone in plan["zones"]:
        drawn = shape(zone["geometry"]).buffer(-INSET, quad_segs=2)
        for face in sh.get_parts(drawn):
            pts = {k: sh.Point(s["xy"]) for k, s in icons.items() if s["zone"] == zone["id"]
                   and face.contains(sh.Point(s["xy"]))}
            if not pts:
                continue
            # Never jump across the strait to gain clearance on a small island.
            for margin in range(BASE + 25, 0, -500):
                loc = arrange(pts, face, margin)
                if loc:
                    break
            else:
                raise ValueError(f"No room for facilities in {zone['name']}")
            for k, pt in loc.items():
                if not pt.equals(pts[k]):
                    icons[k]["xy"] = list(pt.coords[0])
                margins[k] = pt.distance(face.boundary)
    if margins.keys() != icons.keys():
        raise ValueError(f"Outside rendered area: {icons.keys() - margins.keys()}")
    return margins


def migrate(plan, folder):
    zones = {r["name"]:r for r in plan["zones"]}
    names = {r["id"]:n for n,r in zones.items()}
    west,south,east,north = plan["bounds"]
    sx,sy = plan["worldWidth"]/(east-west),plan["world"]/(north-south)
    def point(lon,lat):
        return sh.Point((lon-west)*sx,(north-lat)*sy)
    def coord(pt):
        return round(west+pt.x/sx,6),round(north-pt.y/sy,6)
    polys = {n:shape(r["geometry"]) for n,r in zones.items()}
    # Climb Narodnaia Link_23 and Link_9 span water via the item's local Y scale.
    # Inset the two land polygons first to avoid aiming through Quanzhou.
    xm,km = "厦门","金门"
    a,b = zones[xm]["id"],zones[km]["id"]
    if not any({r["a"],r["b"]}=={a,b} for r in plan["links"]):
        start,end = nearest_points(polys[xm].buffer(-15000),polys[km].buffer(-15000))
        middle = sh.LineString([start,end]).interpolate(.5,normalized=True)
        plan["links"].append(dict(id="lXiamenKinmen",a=a,b=b,kind="land",ground=True,cost=100,
                                  xy=list(middle.coords[0]),scaleY=14,
                                  angle=math.atan2(start.x-end.x,end.y-start.y)))
    # Keep the anchor inside the inset and leave room for the starting stack.
    stacks = Counter(g["zone"] for g in plan["groups"] if g["arrival"]=="start")
    centers = []
    for k,poly in polys.items():
        z = zones[k]
        old = sh.Point(z["center"])
        goal = poly.centroid
        if k in ("夏威夷","关岛"):
            continue
        radius = 25000 * (.9 + .60*math.sqrt(stacks[z["id"]]))
        safe = poly.buffer(-radius)
        if safe.is_empty:
            safe = poly.buffer(-.78*sh.maximum_inscribed_circle(poly,tolerance=200).length)
        if k in AIR and stacks[z["id"]]:
            away = safe.difference(point(*AIR[k][1:]).buffer(radius+13000))
            if not away.is_empty:
                safe = away
        pos = nearest_points(goal,safe)[1]
        if pos.distance(goal) < old.distance(goal) and old.distance(goal)>12000:
            z["center"] = list(pos.coords[0])
            centers.append([k,*coord(old),*coord(goal),*coord(pos),round(old.distance(goal)),round(pos.distance(goal))])
    facilities = []
    for r in plan["sites"]:
        if r["kind"]=="navalRefit":
            continue
        k = names[r["zone"]]
        if k in INSETS:
            facilities.append([k,r["kind"],"图外入口","","",*coord(sh.Point(r["xy"])),"保留示意位置"])
            continue
        label,lon,lat = (PORT if r["kind"]=="port" else AIR)[k]
        target = point(lon,lat)
        safe = polys[k].buffer(-6500)
        pos = nearest_points(target,safe)[1]
        r["xy"] = list(pos.coords[0])
        facilities.append([k,r["kind"],label,lon,lat,*coord(pos),round(pos.distance(target))])
    inset_facilities(plan)
    for row, site in zip(facilities, (s for s in plan["sites"] if s["kind"] != "navalRefit"), strict=True):
        pos = sh.Point(site["xy"])
        row[5:7] = coord(pos)
        if row[0] not in INSETS:
            row[7] = round(pos.distance(point(*row[3:5])))
    check(plan)
    for filename,header,rows in [
        ("facilities","驻区 类别 参考设施 参考经度 参考纬度 图标经度 图标纬度 偏移地图单位",facilities),
        ("centers","区域 原经度 原纬度 质心经度 质心纬度 新经度 新纬度 原偏差 新偏差",centers)]:
        with (Path(folder)/(filename+".csv")).open("w",encoding="utf-8-sig",newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header.split())
            writer.writerows(rows)
    return len(centers),len(facilities)
