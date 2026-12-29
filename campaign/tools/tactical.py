"""Read the installed tactical maps for the local campaign editor."""

from functools import lru_cache
from io import BytesIO
import mmap
import math
import struct
from uuid import UUID
import zlib

from PIL import Image

from business import BASE, GAME, MENU, OLD, PC, TARGET, TIER, Edat, dictionary, editor
from opening import sector_slots
from project import CORRIDORS, sh
from scenario_io import Scenario, read_areas

SOURCE = PC / "48574"
# TModernWarfareTunableConstante.DistanceRenfortProjete_Multi in
# gfx/gdconstanteoriginal.ndfbin, shared by all three native entry types.
ENTRY_DISTANCE = 260150.0


def entry_tail(item, size):
    angle = item.get("Rotation", 0)
    scale = item.get("Scale")
    length = ENTRY_DISTANCE * (scale[0] if scale and any(scale) else 1)
    return [(v - length * d) * 10000 / span for v, d, span in
            zip(item["Position"], (math.cos(angle), math.sin(angle)), size)]


def entry_transform(spawn, size):
    dx, dy = ((v - start) * span / 10000 for v, start, span in
              zip(spawn["xy"], spawn["tail"], size, strict=True))
    return math.atan2(dy, dx), math.hypot(dx, dy) / ENTRY_DISTANCE


OVERLAY = TARGET / TIER
COASTS = {
    "Tamsui Estuary": "淡水河口",
    "Keelung Harbor": "基隆港",
    "Tainan Harbor": "台南港",
    "Kaohsiung Harbor": "高雄港",
    "Okinawa West Coast": "冲绳西海岸",
}
IMPORT_TITLES = {**COASTS, "Taipei Core": "台北", "Penghu Inner Sea": "澎湖", "Kinmen Crossing": "金门"}
LOCAL_MAPS = {"台北":"台北", "澎湖":"澎湖", "金门":"金门", "淡水河口":"淡水河口",
              "基隆":"基隆港", "台南":"台南港", "高雄":"高雄港", "冲绳":"冲绳西海岸"}
TANCHON = "WG3_CampDyn_2KW_6"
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
    result = {k.split("\\")[2]: (arc, k) for arc in archives for k in arc.entries
              if k.startswith("map\\scenario\\") and k.endswith("\\leveldesign.scenario")}
    if (OVERLAY / "DataMap.dat").is_file():
        arc = Edat(OVERLAY / "DataMap.dat")
        result.update({k.split("\\")[2]: (arc, k) for k in arc.entries
                       if k.startswith("map\\scenario\\scenario_import_") and k.endswith("\\leveldesign.scenario")})
    return result


def scenario(name):
    archive, key = scenarios()[name.lower()]
    return Scenario(archive.get(key))


@lru_cache(maxsize=1)
def minimaps():
    arc = Edat(SOURCE / "ZZ_4.dat")
    return Edat(Buffer(arc.get(r"pc\texture\pack\outgamemap.ppk")))


def world_file(root):
    folder = "Maps/WarGame/PC"
    if root.startswith("map_"):
        return TARGET / folder / (root + ".dat")
    return GAME / folder / (root + "_v11.dat")


def minimap_key(root):
    return "pc\\texture\\map\\levelbuild\\" + root.lower() + "\\minimap.tgv"


@lru_cache(maxsize=1)
def overlay_minimaps():
    return Edat(OVERLAY / "ZZ_2.dat")


def conquest_maps():
    """Use only active skirmish packs, not unused objects or filename guesses."""
    installed = all((OVERLAY / f).is_file() for f in ("NDF_Win.dat", "ZZ_Win.dat", "ZZ_2.dat", "DataMap.dat"))
    archive = Edat((OVERLAY if installed else BASE / "131544") / "NDF_Win.dat")
    info = editor(archive.get(r"pc\ndf\patchable\mapinfo.ndfbin")).template
    menu = editor(archive.get(MENU)).template
    labels = dictionary(Edat((OVERLAY if installed else SOURCE) / "ZZ_Win.dat").get(r"pc\localisation\us\localisation\maps.dic"))
    manager, = [i for i in range(len(menu.objects)) if menu.cls(i) == "TMultiPackManager"]
    slots = {}
    for pack in menu.read(manager)[0]["MultiPackList"]:
        for ref in menu.read(pack["ref"])[0].get("MultiList", []):
            slot = menu.read(ref["ref"])[0]
            if (4 in slot.get("GameModeAvailability", []) and not slot.get("CampagneDynamiqueMode")
                    and slot["NetworkName"].startswith("Conquete_")):
                slots[slot["GUID"]] = slot
    for i in range(len(info.objects)):
        if info.cls(i) != "TMapLoadInfo":
            continue
        row = info.read(i)[0]
        slot = slots.get(row.get("GUID"))
        if not slot or row.get("MapTypeMask") != 16:
            continue
        root, path = row["RootDatapackName"], row["Path"]
        custom = root.startswith("map_")
        if (path.lower() not in scenarios() or not world_file(root).is_file()
                or minimap_key(root) not in (overlay_minimaps() if custom else minimaps()).entries):
            continue
        name = labels.get(bytes.fromhex(slot["Description"]), b"").decode("utf-16le")
        title = " ".join(word for word in name.split() if not word.startswith("#")) or path
        terrain = ("sea" if slot.get("IsPlayableOnlyWithNavalUnits") else "amphibious"
                   if slot.get("IsPlayableWithNavalUnitsAndTerrestrialUnits") else "land")
        family = {"land": "陆战", "amphibious": "海陆两栖", "sea": "海战"}[terrain]
        yield dict(id=str(UUID(row["GUID"])), path=path, root=root, source="征服 · " + family,
                   terrain=terrain, title=IMPORT_TITLES.get(title, title), english=title, conquest=True)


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
        if not world_file(root).is_file():
            continue
        result[uid] = dict(id=uid, path=path, root=root, source=source, terrain=terrain)
        if path == TANCHON and root == "N_Hamhung_Gamescon":
            result[uid].update(title="端川（咸兴）", source="二次朝战专用 · Tanchon")
    for row in conquest_maps():
        result[row["id"]] = row
    return result


def allowed(m, name):
    return not m["root"].startswith("map_") or (name in LOCAL_MAPS and m.get("title") == LOCAL_MAPS[name])


def catalog(zones, current=None, zone=None):
    original = scenario(OLD).ndf
    korea = scenario("campdyn_2nd_korean_war").ndf
    registry = maps()
    choices = {uid: m for uid, m in registry.items() if m.get("conquest") or m["path"] == TANCHON}
    if zone is not None:
        name = next(z["name"] for z in zones if z["id"] == zone)
        choices = {uid: m for uid,m in choices.items() if allowed(m, name)}
    defaults = {}
    donors = sector_slots(original, korea, {z["id"]: z for z in zones})
    try:
        for z, (_, row) in zip(zones, donors):
            if row.get("MapGUID"):
                uid = str(UUID(row["MapGUID"]))
                if uid in choices:
                    defaults[z["id"]] = uid
                elif uid in registry:
                    same = [m for m in choices.values() if m["root"] == registry[uid]["root"]]
                    if same:
                        defaults[z["id"]] = same[0]["id"]
    except ValueError:
        # New strategic sectors may exceed the current build's stock slots.
        pass
    def describe(m):
        return dict(m, size=dimensions(m["root"]))

    legacy = describe(registry[current]) if current in registry and current not in choices else None
    return dict(maps=[describe(m) for m in choices.values()], current=legacy,
                defaults=defaults, entryDistance=ENTRY_DISTANCE)


@lru_cache(maxsize=12)
def preview(uid):
    root = maps()[uid]["root"].lower()
    archive = overlay_minimaps() if root.startswith("map_") else minimaps()
    raw = archive.get(minimap_key(root))
    size = struct.unpack_from("<II", raw, 8)
    pixels = zlib.decompressobj().decompress(raw[raw.index(b"ZIPO") + 8:])
    out = BytesIO()
    if raw[28:40] == b"A8R8G8B8_LIN":
        image = Image.frombytes("RGBA", size, pixels, "raw", "BGRA")
    elif raw[28:37] == b"DXT1_SRGB":
        image = Image.frombytes("RGBA", size, pixels, "bcn", 1)
    else:
        raise ValueError("不支持的缩略图格式")
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


@lru_cache(maxsize=64)
def dimensions(root):
    path = world_file(root)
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
        if kind == "StartingPoint" and info.get("conquest"):
            kind = "TacticalStartingPoint"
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
        if road == "Alamo":
            spawns[-1]["alamoPriority"] = props.get("AlamoPriority", 0)
        elif SPAWNS[kind] in CORRIDORS:
            spawns[-1]["tail"] = [round(v, 5) for v in entry_tail(item, size)]
            if item.get("Scale"):
                spawns[-1]["crossScale"] = item["Scale"][1:]
    # Stable scene order resolves retail ties (e.g. BP_7). The screenshot
    # enumerates by area instead, so never leave equal priorities on export.
    cores = [s for s in spawns if s["kind"] == "alamo"]
    last = -1
    for s in sorted(cores, key=lambda s: s["alamoPriority"]):
        last = s["alamoPriority"] = max(last + 1, s["alamoPriority"])
    return dict(areas=areas, spawns=spawns, skipped=skipped)
