"""Campaign shop portraits. Build locally, then install with sync_strategy.py."""

import hashlib
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import business as ub
import taipei as tp

WORK = ub.ROOT / "development/build/card-art"
BOOK = ub.ROOT / "campaign/shop_art.tsv"
PREFIX = "GameData:/Assets/2D/Interface/UseStrategic/battlegroups/UBShop/"
PACK = r"pc\texture\pack\commoninterface.ppk"
PREVIEW_DIR = "pc\\texture\\assets\\2d\\interface\\usestrategic\\tacticalmapscreenshots\\ub\\"
NS = ("UI", "Components")
NDF = r"\campdyn_ub\ndfscripting.ndfbin"


def records():
    rows = [s.split("\t") for s in BOOK.read_text("utf8").splitlines() if s]
    result = {key: (int(crop), sha, page, url) for key, crop, sha, page, url in rows}
    assert len(rows) == len(result)
    return result


def name(key):
    return PREFIX + hashlib.sha256(key.encode()).hexdigest()[:20] + ".png"


def resource(key):
    return name(key).replace("GameData:/", "pc/texture/").replace("/", "\\").lower()[:-4] + ".tgv"


def size(key):
    return (400, 200) if key.startswith("division/") else (492, 252)


def render():
    WORK.mkdir(exist_ok=True, parents=True)
    jobs = []
    for key, (zoom, sha, page, url) in records().items():
        source = WORK / "sources" / sha
        if not source.is_file() or ub.sha(source) != sha:
            raise ValueError(f"Missing verified source for {key}: {page} ({url})")
        assert 100 <= zoom <= 130
        jobs.append(
            "\t".join(map(str, [source, WORK / (name(key).split("/")[-1] + ".bgra"), *size(key), zoom]))
        )
    rasterize(WORK, jobs)


def rasterize(work, jobs):
    batch = work / "render.tsv"
    batch.write_text("\n".join(jobs), encoding="utf8")
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    exe = work / "ShopTextures.exe"
    subprocess.run(
        [
            str(csc),
            "/nologo",
            "/r:System.Drawing.dll",
            f"/out:{exe}",
            str(Path(__file__).with_name("ShopTextures.cs")),
        ],
        check=True,
    )
    subprocess.run([str(exe), str(batch)], check=True)


def texture(key):
    w, h = size(key)
    pixels = (WORK / (name(key).split("/")[-1] + ".bgra")).read_bytes()
    return encode_bgra(w, h, pixels)


def encode_bgra(w, h, pixels):
    assert len(pixels) == w * h * 4
    compressor = zlib.compressobj(7)
    stream = (
        b"ZIPO"
        + ub.integer(len(pixels))
        + compressor.compress(pixels)
        + compressor.flush(zlib.Z_SYNC_FLUSH)
    )
    header = struct.pack(
        "<6I2H12s16sII",
        2,
        1,
        w,
        h,
        w,
        h,
        1,
        12,
        b"A8R8G8B8_LIN",
        hashlib.md5(pixels).digest(),
        64,
        len(stream),
    )
    return header + stream + bytes(-len(stream) % 4)


def bindings(graph, plan):
    import day0_build

    groups = {g["id"]: g for g in plan["groups"]}
    lookup = {day0_build.symbol(groups[o["group"]]): o for o in plan["shop"]}
    assert len(lookup) == len(plan["shop"])
    expected = {}
    seen = set()
    for i in range(len(graph.objects)):
        if graph.cls(i) != "TModularUnitDescriptor":
            continue
        info = graph.read(i)[0]
        label = info.get("_ShortDatabaseName", "")
        base = label.removesuffix("_Air").removesuffix("_Ship").removesuffix("_Rapid")
        if base not in lookup:
            continue
        offer = lookup[base]
        seen.add(label)
        modules = dict(info["Modules"])
        for mod, field, key in (
            ("BattleGroup", "TextureIconInfo", "group/" + offer["group"]),
            ("DynamicCampaignProducerModule", "DivisionTexture", "division/" + offer["division"]),
        ):
            slot = (modules[mod]["ref"], field)
            assert expected.setdefault(slot, key) == key
    assert lookup.keys() <= seen
    assert set(expected.values()) <= records().keys(), set(expected.values()) - records().keys()
    return expected


def symbol(key):
    return "StrategicTexture_UB_" + hashlib.sha256(key.encode()).hexdigest()[:20]


def export_ui(raw):
    b = ub.editor(raw)
    exports = tp.symbols(raw, "EXPR", namespace=NS)
    added = {}
    for key in records():
        sample = (
            "Division_Far_East_Air_Group"
            if key.startswith("division/")
            else "BattleGroupLabel_CN_URSS_AVIA14"
        )
        i = exports["StrategicTexture_" + sample]
        added[symbol(key)] = tp.copy(b, i, FileName=tp.string(b, name(key), 28))
    return tp.symbols(ub.emit(b), "EXPR", additions=added, namespace=NS)


def bind(raw, plan):
    from korea_guide import imports

    b = ub.editor(raw)
    q = b.template
    first = max(imports(q)) + 1
    extra = {}
    for (i, field), key in bindings(q, plan).items():
        idx = extra.setdefault(symbol(key), first + len(extra))
        value = b.encode((9, {"import": idx}))
        if field in q.read(i)[0]:
            b.objects[i] = ub.edit(b, i, {field: value})
        else:
            b.objects[i] += ub.integer(b.props[q.cls(i), field]) + value
    return tp.symbols(ub.emit(b), "IMPR", additions=extra, namespace=NS)


def validate(raw, plan, ui):
    q = ub.editor(raw).template
    u = ub.editor(ui).template
    exports = tp.symbols(ui, "EXPR", namespace=NS)
    imported = {v: k for k, v in tp.symbols(raw, "IMPR", namespace=NS).items()}
    slots = bindings(q, plan)
    for (i, field), key in slots.items():
        sym = imported[q.read(i)[0][field]["import"]]
        assert sym == symbol(key)
        j = exports[sym]
        assert u.cls(j) == "TUIResourceTexture"
        assert u.read(j)[0] == dict(FileName=name(key), UsefulnessMask=67125248)
    print("Verified", len(set(slots.values())), "shop portraits and", len(slots), "bindings")


def merge(art, work, previous=None, *, refresh=False):
    path = work / "common-shop.ppk"
    path.write_bytes(ub.Edat(art).get(PACK))
    arc = ub.Edat(path)
    files = {k: arc.get(k) for k in arc.entries}
    if previous:
        tmp = work / "previous-shop.ppk"
        tmp.write_bytes(previous)
        old = ub.Edat(tmp)
        if not refresh:
            check_pack(old)
        import briefings
        files.update({k: old.get(k) for k in old.entries if k.startswith((PREVIEW_DIR, briefings.DIR))})
    files.update({resource(k): old.get(resource(k)) if previous and not refresh else texture(k) for k in records()})
    ub.create(path, files, path)
    check_pack(ub.Edat(path))
    return path.read_bytes()


def check_pack(arc):
    hashes = set()
    for key in records():
        raw = arc.get(resource(key))
        assert struct.unpack_from("<2I", raw, 8) == size(key)
        pixels = zlib.decompressobj().decompress(raw[72:])
        assert len(pixels) == size(key)[0] * size(key)[1] * 4
        assert min(pixels[3::4]) == 255
        assert hashlib.md5(pixels).digest() == raw[40:56]
        hashes.add(raw[40:56])
    assert len(hashes) == len(records())


def inspect(tier):
    arc = ub.Edat(tier / "NDF_Win.dat")
    (key,) = [k for k in arc.entries if k.endswith(NDF)]
    return key, arc.get(key)


def verify(tier, plan):
    validate(inspect(tier)[1], plan, ub.Edat(tier / "NDF_Win.dat").get(tp.UI))
    tmp = WORK / "verify.ppk"
    tmp.write_bytes(ub.Edat(tier / "ZZ_4.dat").get(PACK))
    check_pack(ub.Edat(tmp))


def build():
    import sync_strategy as ss

    ss.audit(ub.TARGET)
    ss.audit(ub.DIST)
    prev = ss.load(ss.INDEX)
    assert prev == ss.load(ub.WORK / "build.json") == ss.load(ss.STAGE / "candidate.json")["files"]
    plan = ss.load(ub.WORK / "built-project.json")
    render()
    source = ub.TARGET / ub.TIER
    key, raw = inspect(source)
    ui = ub.Edat(source / "NDF_Win.dat").get(tp.UI)
    if PREFIX.encode() in ub.unpack_ndf(ui)[0]:
        validate(raw, plan, ui)
        packed = raw
    else:
        ui = export_ui(ui)
        packed = bind(raw, plan)
    tier = ub.DIST / ub.TIER
    archive = ub.Edat(tier / "ZZ_4.dat")
    previous = archive.get(PACK) if PACK in archive.entries else None
    import battle_preview
    previews = archive.get(battle_preview.PACK) if battle_preview.PACK in archive.entries else None
    tp.textures(tier / "ZZ_4.dat", work=WORK, shop=merge(tp.ART, WORK, previous, refresh=True), previews=previews)
    ss.patch(tier / "NDF_Win.dat", {key: packed, tp.UI: ui})
    verify(tier, plan)
    candidate = dict(index=prev, project=ub.sha(ss.SAVE), files={k: ub.sha(ub.DIST / k) for k in prev})
    assert candidate["project"] == ss.load(ss.STAGE / "candidate.json")["project"]
    ss.save(ub.WORK / "build.json", candidate["files"])
    ss.save(ss.STAGE / "candidate.json", candidate)
    ss.audit(ub.DIST)


if __name__ == "__main__":
    import sync_strategy as ss

    if not __debug__:
        raise RuntimeError("Validation required")
    if sys.argv[1:] == ["build"]:
        build()
    elif sys.argv[1:] == ["verify"]:
        verify(ub.TARGET / ub.TIER, ss.load(ub.WORK / "built-project.json"))
    else:
        raise ValueError("build | verify")
