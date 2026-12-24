"""Read the installed tactical maps for the local campaign editor."""

from functools import lru_cache
from io import BytesIO
import mmap
import struct
from uuid import UUID
import zlib

from PIL import Image

from business import BASE, GAME, OLD, PC, Edat, editor
from opening import sector_slots
from project import sh
from scenario_io import Scenario, read_areas

SOURCE = PC / "48574"
CAMPAIGNS = {
    "campdyn_2nd_korean_war": "二次朝战", "campdyn_climbnarodnaia": "攀登纳罗达峰",
    "campdyn_crown_jewel": "王冠宝石", "campdyn_pusan_pocket": "釜山防御圈",
}
SPAWNS = {
    "TacticalStartingPoint": "start", "ReinforcementLocation": "ground",
    "MaritimeCorridor": "sea", "AerialCorridor": "air", "StartingFOB": "fob",
    "StartingCommandUnit": "command",
}


class Buffer:
    """Give Edat an in-memory archive or a read-only mapped file."""

    def __init__(self, data):
        self.data = data

    def read_bytes(self):
        return self.data


@lru_cache(maxsize=1)
def scenarios():
    archives = [Edat(SOURCE / "DataMap.dat"), Edat(PC / "49964/58710/DataMap.dat"),
                Edat(PC / "116084/130278/DataMap.dat")]
    return {k.split("\\")[2]: (arc, k) for arc in archives for k in arc.entries
            if k.startswith("map\\scenario\\") and k.endswith("\\leveldesign.scenario")}


def scenario(name):
    archive, key = scenarios()[name.lower()]
    return Scenario(archive.get(key))


@lru_cache(maxsize=1)
def minimaps():
    arc = Edat(SOURCE / "ZZ_4.dat")
    return Edat(Buffer(arc.get(r"pc\texture\pack\outgamemap.ppk")))


@lru_cache(maxsize=1)
def maps():
    archive = Edat(BASE / "131544/NDF_Win.dat")
    info = editor(archive.get(r"pc\ndf\patchable\mapinfo.ndfbin")).template
    sectors = {}
    for campaign, title in CAMPAIGNS.items():
        db = scenario(campaign).ndf
        for i in range(len(db.objects)):
            row = db.read(i)[0]
            if row.get("MapGUID") and "SectorName" in row:
                sectors[str(UUID(row["MapGUID"]))] = (
                    title + " · " + row["SectorName"], "sea" if row.get("IsMer") else "land"
                )
    result = {}
    for i in range(len(info.objects)):
        if info.cls(i) != "TMapLoadInfo":
            continue
        row = info.read(i)[0]
        path = row["Path"]
        if (path.lower() not in scenarios() or path.lower().startswith("campdyn_")
                or row.get("MapTypeMask") != 16 or "showroom" in path.lower()):
            continue
        uid = str(UUID(row["GUID"]))
        source, terrain = sectors.get(uid, ("其他战术图", "other"))
        root = row["RootDatapackName"]
        if not (GAME / "Maps/WarGame/PC" / (root + "_v11.dat")).is_file():
            continue
        result[uid] = dict(id=uid, path=path, root=root, source=source, terrain=terrain)
    return result


def catalog(zones):
    original = scenario(OLD).ndf
    korea = scenario("campdyn_2nd_korean_war").ndf
    defaults = {}
    donors = sector_slots(original, korea, {z["id"]: z for z in zones})
    try:
        for z, (_, row) in zip(zones, donors):
            if row.get("MapGUID"):
                defaults[z["id"]] = str(UUID(row["MapGUID"]))
    except ValueError:
        # New strategic sectors may exceed the current build's stock slots.
        pass
    return dict(maps=list(maps().values()), defaults=defaults)


@lru_cache(maxsize=12)
def preview(uid):
    root = maps()[uid]["root"].lower()
    key = "pc\\texture\\map\\levelbuild\\" + root + "\\minimap.tgv"
    raw = minimaps().get(key)
    if raw[28:40] != b"A8R8G8B8_LIN":
        raise ValueError("不支持的缩略图格式")
    size = struct.unpack_from("<II", raw, 8)
    pixels = zlib.decompressobj().decompress(raw[raw.index(b"ZIPO") + 8:])
    out = BytesIO()
    Image.frombytes("RGBA", size, pixels, "raw", "BGRA").convert("RGB").save(out, "PNG")
    return out.getvalue()


@lru_cache(maxsize=64)
def dimensions(root):
    path = GAME / "Maps/WarGame/PC" / (root + "_v11.dat")
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        terrain = Edat(Buffer(raw)).get(r"output\highdef.tms")
        return struct.unpack_from("<2f", terrain, 584)


@lru_cache(maxsize=16)
def layout(uid):
    """Read command polygons and match positional records in native world XY."""
    info = maps()[uid]
    size = dimensions(info["root"])
    sc = scenario(info["path"])
    db = sc.ndf

    def xy(v):
        return [round(10000 * a / b, 3) for a, b in zip(v, size)]

    areas, shapes, spawns = [], [], []
    skipped = 0
    for region in read_areas(sc.parts[0])[1]:
        start, count = region["border_vertices"]
        ring = [xy(v) for v in region["vertices"][start:start + count]]
        if len(ring) < 3:
            skipped += 1
            continue
        poly = sh.Polygon(ring)
        if not poly.is_valid or poly.area <= 0 or not sh.box(0, 0, 10000, 10000).covers(poly):
            skipped += 1
            continue
        shapes.append(poly)
        areas.append(dict(id="a" + str(region["id"]), name="区域 " + str(region["id"] + 1),
                          polygon=ring, points=0, link=""))
    for obj in db.read(0)[0].get("GameDesignItemList", []):
        item = db.read(obj["ref"])[0]
        i = item["AddOn"]["ref"]
        kind = db.cls(i).removeprefix("TGameDesignAddOn_")
        if kind != "CommandPoints" and kind not in SPAWNS:
            continue
        pos = xy(item["Position"])
        matches = [j for j, poly in enumerate(shapes) if poly.covers(sh.Point(pos))]
        if len(matches) != 1:
            skipped += 1
            continue
        area = areas[matches[0]]
        props = db.read(i)[0]
        if kind == "CommandPoints":
            area["points"] = props.get("Points", 0)
            continue
        road = props.get("RenfortName")
        if road:
            area["name"] = road + " · " + area["id"][1:]
        spawns.append(dict(id="s" + str(i), area=area["id"], kind="alamo" if road == "Alamo" else SPAWNS[kind],
                           xy=pos, angle=round(item.get("Rotation", 0) * 180 / 3.141592653589793) % 360))
    return dict(areas=areas, spawns=spawns, skipped=skipped)
