"""Read-only checks for 131545 campaign casualty registration. No process or save access."""

import argparse
import csv
import json
from collections import Counter
from functools import cache
from pathlib import Path
import re
import struct

import business as ub
import taipei


def executable(path):
    data = path.read_bytes()
    header = struct.unpack_from("<I", data, 60)[0]
    count = struct.unpack_from("<H", data, header + 6)[0]
    optional = struct.unpack_from("<H", data, header + 20)[0]
    start = header + 24
    base = struct.unpack_from("<I", data, start + 28)[0]
    assert data[header:header + 4] == b"PE\0\0" and base == 0x400000
    sections = [struct.unpack_from("<III", data, start + optional + 40*i + 12) for i in range(count)]

    def read(va, length):
        for rva, size, offset in sections:
            n = va - base - rva
            if 0 <= n <= size - length:
                return data[offset+n:offset+n+length]
        raise ValueError(hex(va))

    calls = {0xC0A76D: 0xB9CA90, 0xC0A9C7: 0xB9CA90, 0xC0AC97: 0xB9CA90,
             0xBF3F24: 0xCC0B90, 0xA7972E: 0xBF3DA0, 0xC164BF: 0xBF5490,
             0xB95FC4: 0xBF3E40, 0xD7D83D: 0xC45320}
    for site, fn in calls.items():
        assert read(site, 5) == b"\xe8"+struct.pack("<i", fn-site-5), hex(site)
    assert read(0xB94828, 5) == bytes.fromhex("6A306A0068")
    assert read(struct.unpack("<I", read(0xB9482D, 4))[0], 13) == b"GenerateName\0"
    assert read(0xB95D4C, 13) == bytes.fromhex("8B4704807830000F84B1020000")
    print("131545 registration gate and eight retail calls matched")


def audit(ndf, plan, history):
    graph = ub.editor(ub.Edat(ndf).get(taipei.GFX)).template

    @cache
    def unit(i):
        return graph.read(i)[0]

    @cache
    def generates(i):
        ty = dict(unit(i)["Modules"]).get("TypeUnit", {}).get("ref")
        if ty is not None and graph.cls(ty) == "TModuleSelector":
            ty = unit(ty).get("Default", {}).get("ref")
        return unit(ty).get("GenerateName") if ty is not None else None

    groups = json.loads(plan.read_bytes())["groups"]
    for role in ("unitId", "transportId"):
        ids = [r[role] for g in groups for r in g["units"] if r.get(role) for _ in range(r["count"])]
        print(role, "distinct", len(set(ids)), Counter(map(generates, set(ids))),
              "nominal slots", len(ids), Counter(map(generates, ids)))
    if history is None:
        return

    def rows(name):
        return csv.DictReader((history/name).read_text(encoding="utf-8-sig").splitlines())

    old = json.loads((history/"keelung-1837.json").read_bytes())
    by_serial = {v["serial"]: v for v in old["campaign"]}
    cards = Counter()
    slots = Counter()
    # Compare against a recorded snapshot only. A GUID match cannot reveal
    # the serving unit's XP, selected ride, departure reason or later fate.
    for item in rows("keelung-entrances.csv"):
        record = by_serial.pop(int(item["战役序号"]))
        assert record["state"] == record["trstate"] == 0
        assert record["uid"] == record["truid"] == 0xffffffff
        for column, key in (("主牌", "guid"), ("第一载具", "carrier"), ("第二载具", "extra")):
            n = int(item[column]) if item[column] else None
            assert (unit(n)["DescriptorId"] if n else None) == record[key], (record["serial"], key)
            if n:
                cards[column, generates(n)] += 1
                slots[record[key]] += 1
    seen = Counter(v[1] for v in old["deployed"] if v[2])
    assert not by_serial and not (seen - slots)
    print("Keelung", cards, "matching deployed types including repeats", seen.total())
    print("Penghu", Counter((item["指挥"], generates(int(item["单位"]))) for item in rows("penghu-roster.csv")))


def check_log(path):
    """Counters, never a reconstructed kill count. A file may contain several battles."""
    counts = Counter()
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if "UB campaign casualty registration enabled" in line:
                counts["plugin initialized"] += 1
            match = re.search(r"UB roster (bind|leave|unmatched|result)\b(.*)", line)
            if not match:
                continue
            kind, info = match.groups()
            if kind == "bind":
                counts["bound" if " ok 1" in info else "bind failed"] += 1
            elif kind == "leave":
                counts["state 2" if " state 2" in info else "other exit"] += 1
            elif kind == "result":
                counts["state 3" if " state 3" in info else "groups returned"] += 1
            else:
                counts["unmatched (limited logging)"] += 1
    print(path.name, dict(counts))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions are required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ndf", type=Path, default=ub.TARGET/ub.TIER/"NDF_Win.dat")
    parser.add_argument("--plan", type=Path, default=ub.ROOT/"campaign/projects/unfinished-business.json")
    parser.add_argument("--history", type=Path)
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    executable(ub.GAME/"WarGame3.exe")
    audit(args.ndf, args.plan, args.history)
    if args.log:
        check_log(args.log)
