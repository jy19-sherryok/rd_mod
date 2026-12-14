"""Static inspection of the retail SKW campaign descriptors. Never executes game code."""

import io
import json
import struct
import zlib
from collections import Counter

from business import PC, WORK, Edat


def unpack(raw):
    stream = io.BytesIO(raw)

    def read(n):
        if n < 0 or n > len(raw) or len(block := stream.read(n)) != n:
            raise ValueError("Invalid marshal length")
        return block

    def integer():
        return struct.unpack("<i", read(4))[0]

    def value():
        k = read(1)
        if k == b"c":
            return [integer() for _ in range(4)] + [value() for _ in range(8)] + [integer(), value()]
        if k == b"(":
            return tuple(value() for _ in range(integer()))
        if k in (b"s", b"t", b"u"):
            return read(integer())
        if k == b"i":
            return integer()
        if k == b"l":
            n = integer()
            return (-1 if n < 0 else 1) * sum(
                int.from_bytes(read(2), "little") << (15 * i) for i in range(abs(n))
            )
        if k == b"g":
            return struct.unpack("<d", read(8))[0]
        if k == b"f":
            return float(read(read(1)[0]))
        return {b"T": True, b"F": False, b"N": None}[k]

    return value()


def descriptors(member):
    code, const, names = unpack(zlib.decompress(member[28:]))[4:7]
    names = [v.decode() for v in names]
    stack = []
    result = {}

    def pop(n):
        values = stack[len(stack) - n :]
        if len(values) != n:
            raise ValueError("Unexpected stack depth")
        del stack[len(stack) - n :]
        return values

    for offset in range(0, len(code), 3):
        op, arg = struct.unpack_from("<BH", code, offset)
        if op == 100:
            v = const[arg]
            stack.append(v.decode("utf8", errors="replace") if isinstance(v, bytes) else v)
        elif op == 101:
            stack.append(names[arg])
        elif op == 105:
            stack.append(stack.pop() + "." + names[arg])
        elif op == 103:
            stack.append(pop(arg))
        elif op == 131:
            kv = pop((arg >> 8) * 2)
            params = pop(arg & 255)
            data = dict(
                type=stack.pop().split(".")[-1],
                offset=offset,
                **dict(zip(kv[::2], kv[1::2])),
            )
            if params:
                data["args"] = params
            stack.append(data)
        elif op == 107:
            pop(2)
            stack.append(None)
        elif op == 90:
            entry = stack.pop()
            if entry is not None:
                result[names[arg]] = entry
        elif op == 95:
            target = stack.pop()
            result[target][names[arg]] = stack.pop()
        elif op == 132:
            break
        else:
            raise ValueError((op, offset))
    return result


def verify(variants):
    if set(variants) != {"0110", "1000"}:
        raise ValueError("Expected both SKW variants")

    def clean(rows):
        return {
            i: {k: v for k, v in row.items() if k not in ("EditorName", "GUID")}
            for i, row in rows.items()
        }

    rows = variants["0110"]
    if clean(rows) != clean(variants["1000"]):
        raise ValueError("The two descriptor graphs differ")
    seen = set()

    def visit(key):
        if isinstance(key, list):
            for child in key:
                visit(child)
        if isinstance(key, str) and key.startswith(("IR_", "GR_", "ER_")) and key not in seen:
            seen.add(key)
            for child in rows[key].values():
                visit(child)

    visit("ER_589")
    if len(seen) != 739 or seen != rows.keys():
        raise ValueError("Unexpected descriptor graph")


def extract():
    archive = Edat(PC / "49964/58710/ZZ_Win.dat")
    return {
        key.split("\\")[2]: descriptors(archive.get(key))
        for key in archive.entries
        if key.endswith(r"campdyn_2nd_korean_war\scriptingforalternative1\effetmap.xyz")
    }


if __name__ == "__main__":
    out = WORK.parent / "campaign-map-research"
    out.mkdir(parents=True, exist_ok=True)
    variants = extract()
    verify(variants)
    for variant, data in variants.items():
        print(variant, len(data), Counter(o["type"] for o in data.values()))
        (out / f"korea-{variant}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
