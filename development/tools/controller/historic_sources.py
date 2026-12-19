"""Rebuild missing prerelease Mod sources from our local retail copies and frozen edit lists."""

import ctypes as ct
import csv
import os
import re
import xml.etree.ElementTree as ET
from build_bundle import ROOT, WORK, CACHE, digest
from formats import Edat


def main():
    os.environ["WGRD_GAME_DIR"] = str(ROOT / "development/build/source-game")
    from build_release import db, change_number, edit_names, NDF, unpack_ndf, pack_ndf

    out = WORK / "historic"
    out.mkdir(exist_ok=True)
    for f in (ROOT / "development/logs/2026-12-05/releases").glob("*/changes.csv"):
        meta = ET.parse(f.with_name("manifest.xml")).getroot()
        ndf, loc = meta
        archive = Edat(CACHE / ndf.get("original"))
        raw, sections = unpack_ndf(archive.get(NDF))
        p = sections["OBJE"][0]
        starts = []
        for obj in db.o:
            starts.append(p)
            p += len(obj) + 4
        names = {}
        for row in csv.DictReader(f.open(encoding="utf-8-sig")):
            k = row["field"]
            if k in ("display_name", "dictionary_glyphs_added"):
                continue
            uid = int(row["unit_id"])
            a = row["before"]
            b = row["after"]
            if k == "NameInMenuToken":
                names[uid] = (bytes.fromhex(a), bytes.fromhex(b), "{name} [RD]")
            if "[" in k:
                uid = int(re.search(r"\[(\d+)\]", k)[1])
                k = k.split(".")[-1]
            spans = {}
            db.decode(uid, spans)
            begin, end = [v + starts[uid] for v in spans[k]]
            if k == "ProductionPrice":
                change_number(raw, (begin, end), row["index"], a, b)
            else:
                assert raw[begin + 4 : end].hex() == a
                raw[begin + 4 : end] = bytes.fromhex(b)
        archive.write(out / ndf.get("modified"), {NDF: bytes(pack_ndf(raw))})
        arc = Edat(CACHE / loc.get("original"))
        arc.write(out / loc.get("modified"), edit_names(arc, names, []))
        for item in meta:
            assert digest(out / item.get("modified")) == item.get("modified")
    # 0.2.0 stored the numerical edit only in its local delta.
    old = ROOT / "development/build/previous-release-0.2.0"
    expected = ET.parse(
        ROOT / "development/logs/2026-12-05/two-unit-trial-0.2.0/manifest.xml"
    ).getroot()[0]
    patch = old / expected.get("patch")
    assert digest(patch) == expected.get("sha256")
    dest = out / expected.get("modified")
    if not dest.exists():
        apply = ct.WinDLL("msdelta", use_last_error=True).ApplyDeltaW
        apply.argtypes = [ct.c_int64, ct.c_wchar_p, ct.c_wchar_p, ct.c_wchar_p]
        if not apply(0, str(CACHE / expected.get("original")), str(patch), str(dest)):
            raise ct.WinError(ct.get_last_error())
    assert digest(dest) == expected.get("modified")
    print("Verified five historic archive identities")


if __name__ == "__main__":
    main()
