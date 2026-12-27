"""Rebuild two retail reinforcement sequences in memory. Never install or run them."""

import math
import struct
import zlib
from itertools import accumulate

from business import PC, Edat, integer
from korea_events import descriptors, unpack


def name_table(names):
    return b"(" + integer(len(names)) + b"".join(
        b"s" + integer(len(name)) + name for name in names
    )


def stagger(member, key, gaps):
    """Insert a fresh WaitDuree between each pair of spawns in a straight-line XYZ."""
    original = descriptors(member)
    group = original[key]
    children = group["SubActions"]
    assert group["type"] == "DescriptorSimultaneous" and group["NbExecutions"] == 1
    assert all(original[c]["type"] == "DescriptorDynamicCampaignSpawn" for c in children)
    if len(gaps) != len(children) - 1 or not all(
        math.isfinite(t) and t > 0 for t in gaps
    ):
        raise ValueError("Supply one positive duration per gap")

    raw = zlib.decompress(member[28:])
    module = unpack(raw)
    code, constants, names = module[4:7]
    old_names = name_table(names)
    assert raw[22:22 + len(code)] == code and raw.count(old_names) == 1
    const_offset = 22 + len(code)
    assert raw[const_offset:const_offset + 5] == b"(" + integer(len(constants))
    names_offset = raw.index(old_names)
    # Only append symbols so all references elsewhere in the module stay valid.
    new_names = list(names)
    for symbol in (b"DescriptorWaitDuree", b"DescriptorSequential"):
        if symbol not in new_names:
            new_names.append(symbol)
    extra = b"s" + integer(5) + b"Duree" + b"".join(
        struct.pack("<cd", b"g", t) for t in gaps
    )
    call = group["offset"]
    start = call - 3 * (7 + len(children))
    ops = list(struct.iter_unpack("<BH", code[start:call + 3]))
    assert ops[:3] == [
        (101, names.index(b"leveldesign")), (105, names.index(b"descriptor")),
        (105, names.index(b"DescriptorSimultaneous")),
    ]
    assert ops[6:-2] == [(101, names.index(c.encode())) for c in children]
    assert ops[-2:] == [(103, len(children)), (131, 512)]
    assert module[2] >= 2 * len(children) + 10
    ops[2] = (105, new_names.index(b"DescriptorSequential"))
    ops[-2] = (103, len(children) + len(gaps))
    lines = bytearray(module[-1])
    assert raw.endswith(b"s" + integer(len(lines)) + lines)
    addresses = list(accumulate(lines[::2]))
    # Insert in reverse order. Each wait uses six Python 2.5 instructions.
    for j in reversed(range(len(gaps))):
        at = 7 + j
        wait = ops[:2] + [
            (105, new_names.index(b"DescriptorWaitDuree")),
            (100, len(constants)), (100, len(constants) + j + 1), (131, 256),
        ]
        ops[at:at] = wait
        line = next(i for i, pc in enumerate(addresses) if pc >= start + 3 * at)
        lines[2 * line] += len(wait) * 3
    replacement = b"".join(struct.pack("<BH", *op) for op in ops)
    new_code = code[:start] + replacement + code[call + 3:]
    rebuilt = (
        raw[:18] + integer(len(new_code)) + new_code
        + b"(" + integer(len(constants) + 1 + len(gaps))
        + raw[const_offset + 5:names_offset] + extra + name_table(new_names)
        + raw[names_offset + len(old_names):-len(lines)] + lines
    )
    result = (
        member[:8] + struct.pack(">I", len(rebuilt)) + member[12:28]
        + zlib.compress(rebuilt, 9)
    )
    reread = zlib.decompress(result[28:])
    assert len(reread) == int.from_bytes(result[8:12], "big")
    check = unpack(reread)
    assert check[5] == constants + (b"Duree", *gaps)
    assert check[6] == tuple(new_names) and check[7:-1] == module[7:-1]
    assert sum(check[-1][::2]) - sum(module[-1][::2]) == len(new_code) - len(code)
    # Check every other node, including the trigger, target sectors and PostInit list.
    edited = descriptors(result)
    expected = [children[0]]
    for t, child in zip(gaps, children[1:]):
        expected.extend([dict(type="DescriptorWaitDuree", Duree=t), child])
    group.update(type="DescriptorSequential", SubActions=expected)
    for graph in (original, edited):
        for row in graph.values():
            row.pop("offset", None)
    for item in edited[key]["SubActions"]:
        if isinstance(item, dict):
            item.pop("offset")
    assert edited == original
    return result


def main():
    archive = Edat(PC / "49964/58710/ZZ_Win.dat")
    for campaign, key, gaps in [
        ("pusan_pocket", "IR_139", [0.8] * 5),
        ("2nd_korean_war", "IR_377", [1.5, 0.5, 0.5]),
    ]:
        suffix = rf"\campdyn_{campaign}\scriptingforalternative1\effetmap.xyz"
        variants = set()
        for path in archive.entries:
            if not path.endswith(suffix):
                continue
            variant = path.split("\\")[2]
            variants.add(variant)
            graph = descriptors(stagger(archive.get(path), key, gaps))
            elapsed = 0.0
            print(campaign, variant, key)
            for item in graph[key]["SubActions"]:
                if isinstance(item, dict):
                    elapsed += item["Duree"]
                else:
                    print(f"  {elapsed:.1f}s {graph[item]['PawnName']} {graph[item]['SectorName']}")
        assert variants == {"0110", "1000"}


if __name__ == "__main__":
    main()
