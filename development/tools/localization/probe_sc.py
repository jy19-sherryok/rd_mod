"""Temporary archive round trip for 131544. No installer or game launch."""

import argparse
import io
import struct
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont
from inventory import (
    GLYPHS,
    HAN,
    LANG,
    TOOLS,
    Edat,
    decode,
    dictionary,
    draft_text,
    load,
    packs,
    u32,
)
from formats import extend_dictionary, pack_ndf, replace_sections, unpack_ndf
from ndf_objects import scan_objects

sys.path.insert(0, str(TOOLS / "maps"))
from edat_create import create  # noqa: E402

MANAGER = r"pc\ndf\nonpatchable\misc\localisation.ndfbin"
TC = bytes.fromhex("8d07000000000000")
SC = bytes.fromhex("4d07000000000000")
PAIR = struct.Struct("<II8sII")


def inspect_manager(member):
    data, sections = unpack_ndf(member)

    def part(key):
        offset, size = sections[key]
        return data[offset : offset + size]

    pool = part("STRG")
    strings = []
    pos = 0
    while pos < len(pool):
        n = u32(pool, pos)
        strings.append(pool[pos + 4 : pos + 4 + n].decode("ascii"))
        pos += n + 4
    objects = part("OBJE")
    items, offsets = scan_objects(objects, u32(part("CHNK"), 4), 6, 11)
    # Version-specific: object 1, property 4, list of (localisation token, string).
    assert u32(items[1], 0) == 1 and b"TLocalisationManager" in part("CLAS")
    marker = struct.pack("<II", 4, 17)
    assert items[1].count(marker) == 1
    count_at = offsets[1] + items[1].index(marker) + len(marker)
    languages = {}
    for i in range(u32(objects, count_at)):
        pair, key, token, kind, idx = PAIR.unpack_from(
            objects, count_at + 4 + i * PAIR.size
        )
        assert (pair, key, kind) == (34, 29, 7) and token not in languages
        languages[token] = strings[idx]
    return data, sections, objects, pool, len(strings), count_at, languages


def register(member):
    data, sections, objects, pool, idx, pos, languages = inspect_manager(member)
    assert len(languages) == 11 and languages[TC] == "TC" and SC not in languages
    end = pos + 4 + PAIR.size * len(languages)
    objects[end:end] = PAIR.pack(34, 29, SC, 7, idx)
    struct.pack_into("<I", objects, pos, len(languages) + 1)
    edited = replace_sections(
        data, sections, {"OBJE": objects, "STRG": pool + struct.pack("<I2s", 2, b"SC")}
    )
    return pack_ndf(edited), {**languages, SC: "SC"}


def font_chars(path):
    # The retail Data.dat is over a gigabyte. Read the index and one font only.
    with path.open("rb") as stream:
        edat = Edat.__new__(Edat)
        index, size, edat.start = struct.unpack_from("<III", stream.read(65), 25)
        stream.seek(0)
        edat.data = stream.read(index + size)
        edat.entries = {}
        edat.walk(index, index + size, "")
        _, offset, size = edat.entries[r"assets\fonts\msjhbd.ttf"]
        stream.seek(offset)
        with TTFont(io.BytesIO(stream.read(size))) as font:
            return set(map(chr, font.getBestCmap()))


def rewrite(raw, texts):
    old = dictionary(raw)
    # Retain all retail codepoints and add missing characters for each dictionary.
    glyphs = old.get(GLYPHS, b"").decode("utf-16-le")
    chars = set("".join(texts.values()))
    if GLYPHS in old or chars:
        texts = {**texts, GLYPHS: glyphs + "".join(sorted(chars - set(glyphs)))}
    encoded = {k: v.encode("utf-16-le") for k, v in texts.items()}
    new = {k: v for k, v in encoded.items() if k not in old}
    changed = {k: v for k, v in encoded.items() if k in old and old[k] != v}
    result = extend_dictionary(raw, new, changed) if new or changed else raw
    assert dictionary(result) == encoded
    return result


def probe(game, work):
    from opencc import OpenCC

    pc = game / "Data/WarGame/PC"
    ndf = pc / "131544/NDF_Win.dat"
    member, expected = register(Edat(ndf).get(MANAGER))
    create(work / "NDF_Win.dat", {MANAGER: member}, ndf)
    assert inspect_manager(Edat(work / "NDF_Win.dat").get(MANAGER))[-1] == expected
    retail, current = packs(game)
    files = load(current)
    convert = OpenCC("t2s").convert
    name = {TC: "繁體中文", SC: "简体中文"}
    archive = {}
    changes = 0
    han = set()
    tc_changes = {}
    for (language, path), raw in files.items():
        if path == LANG and language not in ("dev", "deprecated"):
            menu = {**decode(raw), **name}
            archive[f"pc/localisation/{language}/{path}"] = rewrite(raw, menu)
        if language != "tc":
            continue
        texts = decode(raw)
        draft = {k: draft_text(v, convert) or v for k, v in texts.items()}
        han.update(HAN.findall("".join(draft.values())))
        changes += sum(draft[k] != v for k, v in texts.items())
        if draft != texts:
            tc_changes[f"pc/localisation/tc/{path}"] = rewrite(raw, draft)
        if path == LANG:
            draft.update(name)
        archive[f"pc/localisation/sc/{path}"] = rewrite(raw, draft)
    # create() reopens the temporary EDAT and compares every member byte-for-byte.
    create(work / "test_sc.dat", archive, retail[-1])
    create(work / "test_tc.dat", tc_changes, retail[-1])
    missing = han - font_chars(pc / "48574/Data.dat")
    print("Text language list after readback:", *expected.values())
    print("SC dictionaries:", sum("/sc/" in k for k in archive))
    print("TC dictionaries with changes:", len(tc_changes), "changed strings:", changes)
    print("Draft Han characters:", len(han), "missing from msjhbd.ttf:", len(missing))
    print("Only archive structure and font cmap tested. No runtime test.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    if not __debug__:
        raise RuntimeError("Run without -O to enable round-trip assertions.")
    with tempfile.TemporaryDirectory() as tmp:
        probe(parser.parse_args().game, Path(tmp))
