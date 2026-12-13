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

    def add_sibling(self, path, template, name, content):
        """Add a file beside a known indexed leaf, keeping existing data offsets."""
        self.add_siblings(path, template, {name: content})

    def add_siblings(self, path, template, entries):
        """Append sorted leaves in a single pass, retaining a single directory terminator."""
        if not entries:
            raise ValueError('Expected at least one new EDAT leaf')
        entry, _, _ = self.entries[template]

        def parents(pos, end, prefix=''):
            while pos < end:
                head, span = struct.unpack_from('<II', self.data, pos)
                stop = pos + span if span else end
                if pos == entry:
                    return prefix, []
                if head and pos < entry < stop:
                    part = self.data[pos + 8:pos + head].split(b'\0', 1)[0].decode('latin1')
                    location, nodes = parents(pos + head, stop, prefix + part)
                    return location, [(pos, span)] + nodes
                pos = stop
            raise ValueError(f'Index entry not found for {template}')

        prefix, directories = parents(self.index, self.index + self.index_size)
        if not self.align or self.index + self.index_size > self.start:
            raise ValueError('Unsupported EDAT alignment')

        relative = len(self.data) - self.start
        records, tail = bytearray(), bytearray(-relative % self.align)
        last = max(entries)
        for name, content in sorted(entries.items()):
            suffix = name.removeprefix(prefix)
            if (name in self.entries or name == suffix or '\\' in suffix or not suffix
                    or any(ord(char) < 32 for char in suffix)):
                raise ValueError(f'Expected a new sibling file in {prefix}')
            filename = suffix.encode('latin1') + b'\0'
            filename += bytes(-len(filename) % 2)
            span = 0 if name == last else 40 + len(filename)
            records.extend(struct.pack('<IIQQ16s', 0, span, relative + len(tail), len(content),
                                       hashlib.md5(content).digest()) + filename)
            tail.extend(content)
            tail.extend(bytes(-(relative + len(tail)) % self.align))
        # A zero span ends a directory. Extend the checked final leaf and put
        # the directory terminator on the appended sibling.
        if min(entries) <= template or u32(self.data, entry + 4) != 0:
            raise ValueError('New EDAT leaf must sort after the final template leaf')
        index_end = next((pos + span for pos, span in reversed(directories) if span),
                         self.index + self.index_size)
        old_leaf_span = index_end - entry
        if old_leaf_span < 42:
            raise ValueError('Invalid final EDAT leaf bounds')

        index = bytearray(self.data[self.index:self.index + self.index_size])
        for pos, extent in directories:
            if extent:
                struct.pack_into('<I', index, pos - self.index + 4, extent + len(records))
        struct.pack_into('<I', index, entry - self.index + 4, old_leaf_span)
        insert = index_end - self.index
        index[insert:insert] = records

        header = bytearray(self.data[:self.index])
        new_start = self.index + len(index)
        new_start += -new_start % self.align
        struct.pack_into('<III', header, 29, len(index), new_start, relative + len(tail))
        header[49:65] = hashlib.md5(index).digest()
        with path.open('wb') as out:
            out.write(header)
            out.write(index)
            out.write(bytes(new_start - self.index - len(index)))
            out.write(memoryview(self.data)[self.start:])
            out.write(tail)

    def write(self, path, changes, *, share_textures=False):
        if changes.keys() - self.entries.keys():
            raise KeyError("EDAT member missing")
        out = bytearray(self.data[:self.start])
        textures = {}
        for name, (entry, original, size) in sorted(self.entries.items(), key=lambda item: item[1][1]):
            content = changes.get(name)
            if content is None:
                content = self.data[original:original + size]
            checksum = hashlib.md5(content).digest()
            offset = len(out)
            if share_textures and name.endswith('.tgv') and content:
                prior = textures.setdefault((checksum,len(content)), offset)
                if prior!=offset and out[prior:prior+len(content)]==content:
                    offset = prior
            struct.pack_into("<QQ", out, entry + 8, offset - self.start, len(content))
            out[entry + 24:entry + 40] = checksum
            if offset != len(out):
                continue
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
