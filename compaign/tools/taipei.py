"""Two isolated campaign decks. Only the CampDyn_UB overlay is written."""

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
from formats import pack_ndf, replace_sections, unpack_ndf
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
TW = ((20109, 19487, 1, 1), (20107, 19352, 1, 30))
CN = (
    (135444, 135322, 1, 2),
    (135178, 135322, 2, 6),
    (135200, 135322, 2, 10),
    (135466, 135322, 2, 12),
)
# Strategic labels and simulation country codes are separate. Never remap SA globally.
GROUPS = [
    (
        3881,
        3884,
        3889,
        276,
        "Deck_CN_JAP_INF_40",
        "Deck_UB_Taipei",
        "ROC",
        "SA",
        "TAIPEI RESERVE BDE.",
        "台北預備役旅",
    ),
    (
        2312,
        2327,
        2333,
        182,
        "Deck_CN_URSS_HELI_12",
        "Deck_UB_AirAssault",
        "CHI",
        "CHI",
        "Z-20 AIR ASSAULT BDE.",
        "直-20 空中突擊旅",
    ),
]


def token(s):
    return hashlib.sha256(("UB/taipei/" + str(s)).encode()).digest()[:7] + b"\x03"


def add_labels(lang, stock, units):
    for arc, suffix, labels in [
        (stock, "battlegroup.dic", {token(g[5]): g[-2:] for g in GROUPS}),
        (units, "unites.dic", {token(i): pair for i, pair in LABELS.items()}),
    ]:
        count = 0
        for k in arc.entries:
            if k.endswith("\\" + suffix) and "deprecated" not in k:
                texts = {
                    key: pair[int("\\tc\\" in k)].encode("utf-16le")
                    for key, pair in labels.items()
                }
                lang[k] = extend_dictionary(arc.get(k), texts, {})
                count += 1
        assert count >= 2, (suffix, count)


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


def textures(out):
    pack = WORK / "reserve-art.ppk"
    pack.write_bytes(Edat(ART).get(PACK))
    arc = Edat(pack)
    entries = {k: arc.get(k) for k in arc.entries}
    for kind, path in FLAGS.items():
        key = (
            path.replace("GameData:/", "pc/texture/").replace("/", "\\").lower()[:-4]
            + ".tgv"
        )
        directory = key.rsplit("\\", 1)[0] + "\\"
        sample = directory + ("sa_flag.tgv" if kind == "Normal" else "sa.tgv")
        assert key not in entries
        entries[key] = flag_tgv(arc.get(sample))
    # Only replace the common components subarchive. Unit portraits stay in the base mod.
    from edat_create import create

    create(pack, entries, pack)
    create(out, {PACK: pack.read_bytes()}, ART)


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
    b.objects[92] = edit(b, 92, fields)
    return symbols(emit(b), "EXPR", additions=exports, namespace=("UI", "Components"))


def symbols(member, section, additions=None, renames=None, namespace=("GFX", "Everything")):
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
    if additions is None and renames is None:
        return before
    for old, (new, index) in (renames or {}).items():
        assert before.pop(old) == index
        node = next(x for x in parent[2] if tokens[x[0]] == old)
        node[0] = len(tokens)
        tokens.append(new)
        before[new] = index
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

    # Keep SA for simulation and name generation in every TypeUnit context.
    country = string(b, "SA")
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
    for infantry, transport, _, _ in TW:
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
    b = editor(member)
    exports = {}
    flag = copy(b, 18622, FileName=string(b, FLAGS["Normal"], 28))
    units = {}
    for i in DONORS:
        units[i] = clone_unit(b, i, flag, units, exports)
    for g, roster in zip(GROUPS, (TW, CN)):
        limits = []
        for inf, vehicle, level, count in roster:
            numbers = [0] * 5
            numbers[level] = count
            assert {"ref": vehicle} in b.template.read(
                dict(b.template.read(inf)[0]["Modules"])["Transportable"]["ref"]
            )[0]["TransportListAvailableForSpawn"]
            limitation = copy(
                b,
                119230,
                Descriptor=ref(b, units.get(inf, inf)),
                Transporter=ref(b, units.get(vehicle, vehicle)),
                NbUnitByLevel=b.encode((17, [(2, n) for n in numbers])),
            )
            limits.append(ref(b, limitation))
        exports[g[5]] = copy(
            b, 119226, UnitLimitations=integer(17, len(limits)) + b"".join(limits)
        )
    return symbols(emit(b), "EXPR", additions=exports)


def pawns(member):
    b = editor(member)
    imports = {}
    for pawn, bg, typ, slot, old, new, country, internal, *_ in GROUPS:
        mods = dict(b.template.read(pawn)[0]["Modules"])
        assert mods["BattleGroup"]["ref"] == bg and mods["TypeUnit"]["ref"] == typ
        assert b.template.read(mods["BattleGroupUnitList"]["ref"])[0]["Deck"] == {
            "import": slot
        }
        name = integer(29) + token(new)
        fields = dict(
            BattleGroupName=name,
            BattleGroupShortName=name,
            TitleHint=name,
            MotherCountry=string(b, country),
        )
        if country == "ROC":
            crest = copy(b, 25, FileName=string(b, FLAGS["Normal"], 28))
            fields["TextureEscutcheon"] = ref(b, crest)
        b.objects[bg] = edit(b, bg, fields)
        b.objects[typ] = edit(b, typ, dict(MotherCountry=string(b, internal)))
        imports[old] = (new, slot)
    b.objects[2332] = edit(
        b,
        2332,
        dict(
            DivisionNationality=string(b, "CHI"),
            DivisionName=integer(29) + token(GROUPS[1][5]),
        ),
    )
    # Lower the borrowed destruction threshold for the smaller reserve formation.
    battle = copy(b, 3081, MinimalUnitPointsForDestruction=integer(3, 1))
    original = ref(b, 3081)
    assert b.objects[3881].count(original) == 1
    b.objects[3881] = b.objects[3881].replace(original, ref(b, battle))
    return symbols(emit(b), "IMPR", renames=imports)


def inject(files, ndf):
    files[GFX] = gameplay(ndf.get(GFX))
    files[UI] = patch_ui(ndf.get(UI))
    key = next(k for k in files if k.endswith("\\ndfscripting.ndfbin"))
    files[key] = pawns(files[key])
