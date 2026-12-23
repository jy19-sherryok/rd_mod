"""Compare retail and modded Red Dragon TRAD dictionaries without installing anything."""

import argparse
import csv
import hashlib
import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
OUT = TOOLS.parent / "build" / "localization"
sys.path.insert(0, str(TOOLS / "controller"))
from formats import Edat, dictionary, u32  # noqa: E402

GLYPHS = (1 << 63).to_bytes(8, "little")
UNITS = "localisation/unites.dic"
LANG = "localisation/lang.dic"
HAN = re.compile(r"[\u3400-\u9fff]")
CONTROL = re.compile(r"%[0-9]+|%[a-zA-Z%]|#[a-zA-Z0-9_]+|[{}\t\r\n]")


def draft_text(text, convert):
    if not convert or not text or not HAN.search(text):
        return ""
    result = convert(text)
    if CONTROL.findall(result) != CONTROL.findall(text):
        raise ValueError("Conversion altered a format code or line break")
    return result


def packs(game):
    """Resolve the project's replace/append manifests in load order, by whole file."""
    pc = game / "Data/WarGame/PC"
    retail = sorted(pc.rglob("ZZ_Win.dat"), key=lambda p: int(p.parent.name))
    if not retail:
        raise FileNotFoundError(pc / "*/ZZ_Win.dat")
    current = {p.relative_to(pc): p for p in retail}
    extra = []
    mods = game / "mods"
    order = mods / "load_order.txt"
    for line in (
        order.read_text(encoding="utf-8-sig").splitlines() if order.exists() else []
    ):
        if not line.strip() or line.strip().startswith("#"):
            continue
        folder = mods / line.strip()
        manifest = json.loads((folder / "mod.json").read_text(encoding="utf-8-sig"))
        for path in map(Path, manifest["packs"]):
            if path.name.lower() != "zz_win.dat":
                continue
            if manifest["delivery"] == "append":
                extra.append(folder / path)
            elif manifest["delivery"] == "replace" and path in current:
                current[path] = folder / path
            else:
                raise ValueError(f"Unknown dictionary overlay: {folder / path}")
    return retail, [*current.values(), *extra]


def load(paths):
    # Read US/TC plus the shared language selectors needed by the registration probe.
    result = {}
    for path in paths:
        archive = Edat(path)
        for name in archive.entries:
            if not name.startswith("pc\\localisation\\") or not name.endswith(".dic"):
                continue
            _, _, language, relative = name.replace("\\", "/").split("/", 3)
            if language in ("us", "tc") or relative == LANG:
                result[language, relative] = archive.get(name)
    return result


def decode(raw):
    entries = dictionary(raw)
    count = u32(raw, 4)
    if len(entries) != count:
        # Retail lang.dic contains two identical Ukrainian labels.
        for token, offset, length in struct.iter_unpack(
            "<8sII", raw[8 : 8 + 16 * count]
        ):
            if raw[offset : offset + length * 2] != entries[token]:
                raise ValueError(f"Conflicting TRAD rows for {token.hex()}")
    return {k: v.decode("utf-16-le") for k, v in entries.items() if k != GLYPHS}


def flatten(files):
    pairs = defaultdict(dict)
    for (language, path), raw in files.items():
        if language in ("us", "tc"):
            for token, value in decode(raw).items():
                pairs[path, token][language] = value
    return pairs


def review(en, tc, previous):
    if en is None or tc is None:
        return "missing"
    if not en.strip() and not tc.strip():
        return "empty"
    if previous and en != previous.get("us") and tc == previous.get("tc"):
        return "check_old_tc"
    if en == tc:
        return "shared"
    return "different"


def rows(base, live, convert):
    for path, token in sorted(base.keys() | live.keys()):
        key = path, token
        current, previous = live.get(key, {}), base.get(key, {})
        change = "unchanged"
        if not current:
            change = "removed"
        elif not previous:
            change = "added"
        elif current != previous:
            change = "modified"
        en, tc = current.get("us"), current.get("tc")
        source = json.dumps([en, tc], ensure_ascii=False).encode()
        yield {
            "dictionary": path,
            "token_hex": "0x" + token.hex(),
            "change": change,
            "comparison": review(en, tc, previous),
            "en": en,
            "tc": tc,
            "sc_draft": draft_text(tc, convert),
            "retail_en": previous.get("us"),
            "retail_tc": previous.get("tc"),
            "source_sha256": hashlib.sha256(source).hexdigest(),
        }


def write_csv(path, fields, records):
    with path.open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=fields, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(records)


def unit_terms(delta):
    groups = defaultdict(list)
    for row in delta:
        if row["dictionary"] == UNITS and row["change"] != "removed":
            groups[row["en"], row["tc"], row["sc_draft"]].append(row["token_hex"])
    for (en, tc, sc), tokens in sorted(
        groups.items(), key=lambda item: (item[0][0] or "").strip()
    ):
        yield dict(en=en, tc=tc, sc_draft=sc, uses=len(tokens), tokens=" ".join(tokens))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument(
        "--draft", action="store_true", help="Generate draft text with OpenCC t2s"
    )
    args = parser.parse_args()
    convert = None
    if args.draft:
        from opencc import OpenCC

        convert = OpenCC("t2s").convert
    retail, current = packs(args.game)
    base, live = flatten(load(retail)), flatten(load(current))
    all_rows = list(rows(base, live, convert))
    delta = [row for row in all_rows if row["change"] != "unchanged"]
    terms = list(unit_terms(delta))
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("reference", all_rows), ("mod_delta", delta)):
        write_csv(OUT / f"{name}.csv", list(all_rows[0]), data)
    write_csv(OUT / "unit_terms.csv", ["en", "tc", "sc_draft", "uses", "tokens"], terms)
    print(
        f"Retail {len(base)}, modded {len(live)}, delta {len(delta)}, unit terms {len(terms)}"
    )
    print(OUT)


if __name__ == "__main__":
    main()
