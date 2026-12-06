"""Writers for the formats present in the supported 131544 retail archives."""
import hashlib
import struct
import zlib


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


class Edat:
    def __init__(self, path):
        self.data = path.read_bytes()
        if self.data[:8] != b"edat\x02\0\0\0":
            raise ValueError(f"Unsupported EDAT: {path}")
        self.index, self.index_size, self.start = struct.unpack_from("<III", self.data, 25)
        self.align = u32(self.data, 45)
        self.entries = {}
        self.walk(self.index, self.index + self.index_size, "")

    def walk(self, pos, end, prefix):
        while pos < end:
            head, span = struct.unpack_from("<II", self.data, pos)
            stop = pos + span if span else end
            a, b = (pos + 8, pos + head) if head else (pos + 40, stop)
            name = prefix + self.data[a:b].split(b"\0")[0].decode("latin1")
            if head:
                self.walk(b, stop, name)
            else:
                offset, size = struct.unpack_from("<QQ", self.data, pos + 8)
                self.entries[name] = (pos, self.start + offset, size)
            pos = stop

    def get(self, name):
        _, offset, size = self.entries[name]
        return self.data[offset:offset + size]

    def write(self, path, changes):
        if changes.keys() - self.entries.keys():
            raise KeyError("EDAT member missing")
        out = bytearray(self.data[:self.start])
        for name, (entry, original, size) in sorted(self.entries.items(), key=lambda item: item[1][1]):
            content = changes.get(name)
            if content is None:
                content = self.data[original:original + size]
            struct.pack_into("<QQ", out, entry + 8, len(out) - self.start, len(content))
            out[entry + 24:entry + 40] = hashlib.md5(content).digest()
            out.extend(content)
            out.extend(bytes(-len(out) % self.align))
        struct.pack_into("<I", out, 37, len(out) - self.start)
        out[49:65] = hashlib.md5(out[self.index:self.index + self.index_size]).digest()
        path.write_bytes(out)


def unpack_ndf(member):
    data = bytearray(member[:40] + zlib.decompressobj().decompress(member[44:]))
    if len(data) != u32(member, 40) + 40 or len(data) != u32(data, 32):
        raise ValueError("NDF size mismatch")
    toc = u32(data, 16)
    sections = {name.rstrip(b"\0").decode(): (offset, size)
                for name, offset, size in struct.iter_unpack("<8sQQ", data[toc + 8:])}
    return data, sections


def pack_ndf(data):
    compressor = zlib.compressobj(9)
    return (data[:40] + struct.pack("<I", len(data) - 40) +
            compressor.compress(data[40:]) + compressor.flush(zlib.Z_SYNC_FLUSH))


def replace_sections(data, sections, replacements):
    """Rebuild section addresses after object cloning or variable-length edits."""
    out = bytearray(data[:40])
    toc_entries = []
    for name, (offset, size) in sections.items():
        content = replacements.get(name, data[offset:offset + size])
        toc_entries.append((name.encode().ljust(8, b'\0'), len(out), len(content)))
        out.extend(content)
    struct.pack_into('<Q', out, 16, len(out))
    out.extend(b'TOC0' + struct.pack('<I', len(toc_entries)))
    for entry in toc_entries:
        out.extend(struct.pack('<8sQQ', *entry))
    struct.pack_into('<Q', out, 32, len(out))
    return out


def dictionary(data):
    if data[:4] != b"TRAD":
        raise ValueError("Unsupported dictionary")
    rows = struct.iter_unpack("<8sII", data[8:8 + 16 * u32(data, 4)])
    return {token: data[offset:offset + length * 2] for token, offset, length in rows}


def extend_dictionary(data, additions, replacements):
    # Retain the original text pool, including any aliases to the same string.
    rows = list(struct.iter_unpack("<8sII", data[8:8 + 16 * u32(data, 4)]))
    if additions.keys() & {r[0] for r in rows}:
        raise ValueError("New localisation token already in use")
    shift = 16 * len(additions)
    pool = bytearray(data[8 + 16 * len(rows):])
    rows = [(t, o + shift, n) for t, o, n in rows if t not in replacements]
    offset = len(data) + shift
    for token, value in {**additions, **replacements}.items():
        rows.append((token, offset, len(value) // 2))
        pool.extend(value)
        offset += len(value)
    rows.sort(key=lambda row: int.from_bytes(row[0], "little"))
    return (b"TRAD" + struct.pack("<I", len(rows)) +
            b"".join(struct.pack("<8sII", *row) for row in rows) + pool)
