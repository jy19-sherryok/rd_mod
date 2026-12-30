"""Hidden campaign-only units and flag assets. Only the CampDyn_UB overlay is written."""

import hashlib
import math
import struct
import zlib
from uuid import NAMESPACE_URL, uuid5

from PIL import Image, ImageDraw

from business import (
    ART,
    WORK,
    Edat,
    editor,
    edit,
    emit,
    extend_dictionary,
    integer,
)
from formats import pack_ndf, replace_sections, unpack_ndf, u32
from scenario_io import names

GFX = r"pc\ndf\patchable\gfx\everything.ndfbin"
UI = r"pc\ndf\patchable\ui\components.ndfbin"
PACK = r"pc\texture\pack\commoncomponents.ppk"
FLAG = "GameData:/Assets/2D/Interface/Common/Flags/"
FLAGS = {
    "Normal": FLAG + "Normal/ROC_FLAG.png",
    "Long": FLAG + "Long/ROC.png",
}
DONORS = {19487: "M998 HUMVEE", 19352: "M113A1", 20109: "TACOM", 20107: "RIFLEMEN 90"}
LABELS = {
    19487: ("ROC M998 HUMVEE", "ROC M998 悍馬"),
    19352: ("ROC M113A1", "ROC M113A1"),
    20109: ("ROC TACOM", "ROC 指揮班"),
    20107: ("ROC RIFLEMEN '90", "ROC 步兵班 '90"),
}
TRANSPORTS = {20109: 19487, 20107: 19352}

# The editor and story use TW. ROC is the strategic flag and NOR is an
# existing country understood by the native simulation and name generator.
TW_HOST = "NOR"


def editor_country(graph, unit):
    """Keep retail cards distinct from Taiwan's cards in either host slot."""
    country = unit["MotherCountry"]
    flag = unit.get("TextureMotherCountryForInterface", {})
    if country in ("SA", TW_HOST, "ROC") and "ref" in flag:
        path = graph.read(flag["ref"])[0].get("FileName", "")
        if path.upper().endswith("/ROC_FLAG.PNG"):
            return "TW"
    return country


def type_country(nation):
    return TW_HOST if nation == "TW" else nation


def display_country(nation):
    return "ROC" if nation == "TW" else nation


def token(s):
    return hashlib.sha256(("UB/taipei/" + str(s)).encode()).digest()[:7] + b"\x03"


def production(units):
    for k in units.entries:
        if k.endswith("\\unites.dic") and "deprecated" not in k:
            return "US MARINES '20".encode("utf-16le") in units.get(k)
    return False


def add_labels(lang, units):
    live=production(units)
    count = 0
    for k in units.entries:
        if k.endswith("\\unites.dic") and "deprecated" not in k:
            texts = {
                token(i): pair[int("\\tc\\" in k)].encode("utf-16le")
                for i, pair in LABELS.items()
            }
            lang[k] = units.get(k) if live else extend_dictionary(units.get(k), texts, {})
            count += 1
    assert count >= 2, count


def flag_tgv(raw):
    w, h = struct.unpack_from("<II", raw, 8)
    assert raw[28:40] == b"A8R8G8B8_LIN" and raw[64:68] == b"ZIPO"
    # Draw in the same 2:3 coordinate system for either UI aspect ratio.
    blue = (0, 0, 149)
    im = Image.new("RGB", (1440, 960), (254, 0, 0))
    pen = ImageDraw.Draw(im)
    pen.rectangle((0, 0, 719, 479), fill=blue)
    for a in range(0, 360, 30):

        def point(r, angle):
            return (
                360 + r * math.cos(math.radians(angle)),
                240 + r * math.sin(math.radians(angle)),
            )

        pen.polygon([point(180, a), point(90, a - 15), point(90, a + 15)], fill="white")
    for r, color in [(100, blue), (90, "white")]:
        pen.ellipse((360 - r, 240 - r, 360 + r, 240 + r), fill=color)
    pix = (
        im.resize((w, h), Image.Resampling.LANCZOS)
        .convert("RGBA")
        .tobytes("raw", "BGRA")
    )
    c = zlib.compressobj(9)
    payload = b"ZIPO" + integer(len(pix)) + c.compress(pix) + c.flush(zlib.Z_SYNC_FLUSH)
    header = raw[:40] + hashlib.md5(pix).digest() + integer(64, len(payload))
    return header + payload + bytes(-len(payload) % 4)


def textures(out, *, art=ART, work=WORK, replace_nor=False, shop=None, previews=None, menu_art=None):
    pack = work / "reserve-art.ppk"
    pack.write_bytes(Edat(art).get(PACK))
    arc = Edat(pack)
    entries = {k: arc.get(k) for k in arc.entries}
    for kind, path in FLAGS.items():
        key = (
            path.replace("GameData:/", "pc/texture/").replace("/", "\\").lower()[:-4]
            + ".tgv"
        )
        directory = key.rsplit("\\", 1)[0] + "\\"
        sample = directory + ("sa_flag.tgv" if kind == "Normal" else "sa.tgv")
        image=flag_tgv(arc.get(sample))
        if key in entries:
            assert entries[key]==image
        entries[key] = image
        if replace_nor:
            # Tactical detail panels use the host's normal and long flags.
            host = directory + ("nor_flag.tgv" if kind == "Normal" else "norvege.tgv")
            assert entries[host][8:16] == image[8:16]
            entries[host] = image
    # Only replace the common components subarchive. Unit portraits stay in the base mod.
    from edat_create import create

    create(pack, entries, pack)
    packs = {PACK: pack.read_bytes()}
    if menu_art is not None:
        packs[r"pc\texture\pack\outgamemap.ppk"] = menu_art
    if shop is not None:
        import shop_art
        packs[shop_art.PACK] = shop
    if previews is not None:
        import battle_preview
        packs[battle_preview.PACK] = previews
    create(out, packs, art)


def ref(b, i):
    return b.encode(b.ref(i, b.classes[struct.unpack_from("<I", b.objects[i])[0]]))


def copy(b, source, **fields):
    i = len(b.objects)
    b.objects.append(edit(b, source, fields))
    if source in b.topos:
        b.topos.append(i)
    return i


def string(b, s, kind=7):
    return b.encode(b.string(s, kind))


def patch_ui(member):
    b = editor(member)
    fields = {}
    exports = {}
    for kind, sample in [("Normal", 242), ("Long", 219)]:
        flag = copy(b, sample, FileName=string(b, FLAGS[kind], 28))
        prefix = "Wargame2_" if kind == "Long" else ""
        exports[f"CommonTexture_{prefix}MotherCountryFlag_ROC"] = flag
        field = "MapCountryFlag_" + kind
        values = b.template.read(92)[0][field]
        assert dict(values)["SA"] == {"ref": sample} and "ROC" not in dict(values)
        pairs = [(k, v["ref"]) for k, v in values] + [("ROC", flag)]
        raw = integer(18, len(pairs)) + b"".join(
            string(b, k) + ref(b, i) for k, i in pairs
        )
        fields[field] = raw
        if kind == "Normal":
            for i in (90, 327, 391):
                commands = b.template.read(i)[0]["Commands"]
                source = dict(commands)["SA"]["ref"]
                symbol = copy(b, source, Texture=ref(b, flag))
                values = commands + [["ROC", {"ref": symbol}]]
                data = integer(18, len(values))
                for name, value in values:
                    label = name.encode("utf-16le")
                    data += integer(8, len(label)) + label + ref(b, value["ref"])
                b.objects[i] = edit(b, i, {"Commands": data})
    # The strategic HUD is shared. Keep its thresholds in their original
    # order, above UB's 3,010,000-unit maximum camera altitude.
    assert b.template.cls(2437) == "TUIWargame2StrategicMapZoneLabelResources"
    labels, spans = b.template.read(2437)
    b.objects[2437] = edit(b, 2437, {
        key: b.encode((u32(b.template.data, spans[key][0]), labels[key] * 6))
        for key in ("HeightShowCapitals", "HeightShowLandmarks", "HeightShowEverything")
    })
    strategic_ui(b)
    b.objects[92] = edit(b, 92, fields)
    return symbols(emit(b), "EXPR", additions=exports, namespace=("UI", "Components"))


def strategic_ui(b):
    # Zone colours are BGRA. Keep neutral, contested and selection styles
    # untouched. Even an unavailable sea should still indicate its owner.
    roads = dict(b.template.read(2442)[0]["ColorByRoad"])
    for side, fill, muted in [(0, (94, 56, 31, 211), (82, 46, 25, 176)),
                              (1, (36, 35, 83, 211), (32, 31, 72, 176))]:
        oid = dict(roads[2])[side]["ref"]
        assert b.template.cls(oid) == "TUIStrategicZoneColorDescription"
        b.objects[oid] = edit(b, oid, {
            "Default_FillingColor": integer(13) + bytes(fill),
            "Available_FillingColor": integer(13) + bytes(fill),
            "NotAvailable_FillingColor": integer(13) + bytes(muted),
        })


def symbols(member, section, additions=None, namespace=("GFX", "Everything")):
    """Extend Everything exports or retarget imports in the new campaign only."""
    raw, sections = unpack_ndf(member)

    def data(k):
        start, n = sections[k]
        return raw[start : start + n]

    tokens = names(data("TRAN"))
    table = data(section)

    def read(o):
        k, index, n = struct.unpack_from("<III", table, o)
        return [
            k,
            index,
            [read(o + 12 + x) for x in struct.unpack_from(f"<{n}I", table, o + 12)],
        ]

    root = read(0)
    parent = root
    for name in namespace:
        parent = next(x for x in parent[2] if tokens[x[0]] == name)
    before = {tokens[x[0]]: x[1] for x in parent[2]}
    if additions is None:
        return before
    for name, index in (additions or {}).items():
        assert name not in before
        parent[2].append([len(tokens), index, []])
        tokens.append(name)
        before[name] = index
    parent[2].sort(key=lambda x: tokens[x[0]])

    def encode(node):
        children = [encode(x) for x in node[2]]
        offsets = []
        cursor = 4 * len(children)
        for child in children:
            offsets.append(cursor)
            cursor += len(child)
        return integer(node[0], node[1], len(children), *offsets) + b"".join(children)

    out = pack_ndf(
        replace_sections(
            raw,
            sections,
            {
                section: encode(root),
                "TRAN": b"".join(integer(len(s)) + s.encode("latin1") for s in tokens),
            },
        )
    )
    assert symbols(out, section, namespace=namespace) == before
    return out


def clone_unit(b, source, flag, units, exports):
    def read(i):
        return b.template.read(i)[0]
    orig = read(source)
    assert orig["MotherCountry"] == "US" and orig["AliasName"] == DONORS[source]
    modules = dict(orig["Modules"])

    def descriptor(kind, i, **fields):
        name = f"Descriptor_{kind}_UB_ROC_{source}"
        fields.update(
            DescriptorId=integer(26) + uuid5(NAMESPACE_URL, name).bytes_le,
            ClassNameForDebug=string(b, name.removeprefix("Descriptor_")),
            _ShortDatabaseName=string(b, name),
        )
        exports[name] = copy(b, i, **fields)
        return exports[name]

    # The legacy four hidden copies use the same host in every TypeUnit context.
    country = string(b, TW_HOST)
    label = integer(29) + token(source)
    for k in ("CompanyUnit", "TypeUnit"):
        selector = modules[k]["ref"]
        old = read(selector)

        def body(i):
            if k == "TypeUnit":
                return copy(b, i, MotherCountry=country, NameInMenuToken=label)
            company = descriptor("Company", read(i)["CompanyDescriptor"]["ref"])
            return copy(b, i, CompanyDescriptor=ref(b, company))

        selection = []
        for link in old["Selection"]:
            item = link["ref"]
            if "Descriptor" in read(item):
                inner = body(read(item)["Descriptor"]["ref"])
                item = copy(b, item, Descriptor=ref(b, inner))
            selection.append(ref(b, item))
        new = copy(
            b,
            selector,
            Default=ref(b, body(old["Default"]["ref"])),
            Selection=integer(17, len(selection)) + b"".join(selection),
        )
        modules[k] = {"ref": new}
    for infantry, transport in TRANSPORTS.items():
        if source != infantry:
            continue
        item = modules["Transportable"]["ref"]
        assert {"ref": transport} in read(item)["TransportListAvailableForSpawn"]
        modules["Transportable"] = {
            "ref": copy(
                b,
                item,
                TransportListAvailableForSpawn=integer(17, 1)
                + ref(b, units[transport]),
            )
        }
    links = integer(17, len(modules)) + b"".join(
        integer(34) + string(b, k) + ref(b, v["ref"]) for k, v in modules.items()
    )
    # Keep tactical veterancy and prices. No catalog/serializer entries for the four copies.
    return descriptor(
        "Unit",
        source,
        Modules=links,
        MotherCountry=string(b, "ROC"),  # The campaign stat panel queries the root.
        NameInMenuToken=label,
        TextureMotherCountryForInterface=ref(b, flag),
        ShowInMenu=b.encode((17, [(0, False)] * 5)),
        MaxPacks=integer(3, 0),
    )


def gameplay(member):
    # Full US/TW tables already contain permanent units and their flag.
    # Never append the four retired campaign trials a second time.
    from formats import unpack_ndf
    if b'Descriptor_Unit_RD_SPECIAL_TW001_1' in unpack_ndf(member)[0]:
        return member
    b = editor(member)
    exports = {}
    flag = copy(b, 18622, FileName=string(b, FLAGS["Normal"], 28))
    units = {}
    for i in DONORS:
        units[i] = clone_unit(b, i, flag, units, exports)
    return symbols(emit(b), "EXPR", additions=exports)


MESH_ALIAS = "UB_PawnMesh_"
DECK_TAG = "UB_FlightDeck_"


def mesh_alias(filename):
    # Stable across unit-table rebuilds. A mesh may have several resource
    # objects with the same path, so prefer the first top-level one on load.
    return MESH_ALIAS + hashlib.sha256(filename.lower().encode()).hexdigest()[:24]


def pawn_exports(member, script):
    """Expose existing meshes and append private carrier tags to this overlay only."""
    imports = symbols(script, "IMPR")
    needed = {name for name in imports if name.startswith(MESH_ALIAS)}
    tags = sorted(name for name in imports if name.startswith(DECK_TAG))
    if not needed and not tags:
        return member
    graph = editor(member)
    exports = {}
    for i in sorted(graph.topos):
        if graph.template.cls(i) == "TResourceMultiMaterialMesh":
            name = mesh_alias(graph.template.read(i)[0]["FileName"])
            if name in needed:
                exports.setdefault(name, i)
    if needed - exports.keys():
        raise ValueError(f"战役棋子模型已变化，请重新选择外形 {needed - exports.keys()}")
    if tags:
        carrier = symbols(member, "EXPR")["UnitTag_Carrier"]
        assert graph.template.cls(carrier) == "TTypeUnitTag" and carrier in graph.topos
        for name in tags:
            exports[name] = copy(graph, carrier, DebugTagName=string(graph, name),
                                 DescriptorId=graph.encode((26, uuid5(NAMESPACE_URL, name).bytes_le)))
        member = emit(graph)
    return symbols(member, "EXPR", additions=exports)


def inject(files, ndf):
    import battle_roster

    files[battle_roster.KEY] = battle_roster.patch(ndf.get(battle_roster.KEY))
    script = next(v for k, v in files.items() if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    files[GFX] = pawn_exports(gameplay(ndf.get(GFX)), script)
    files[UI] = patch_ui(ndf.get(UI))
