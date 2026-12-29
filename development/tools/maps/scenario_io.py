"""Read/write existing tactical scenario fields without touching the game."""
from pathlib import Path
import hashlib
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'development/tools/controller'))
from formats import Edat
from ndf_objects import scan_objects, u32


def names(data, properties=False):
    result, pos = [], 0
    while pos < len(data):
        length = u32(data, pos)
        pos += 4
        text = data[pos:pos + length].decode('latin1')
        pos += length
        if properties:
            result.append((text, u32(data, pos)))
            pos += 4
        else:
            result.append(text)
    assert pos == len(data)
    return result


class Ndf:
    def __init__(self, data):
        assert data[:4] == b'EUG0'
        self.data = data
        end = struct.unpack_from('<Q', data, 32)[0]
        toc = struct.unpack_from('<Q', data, 16)[0]
        assert data[toc:toc + 4] == b'TOC0'
        count = u32(data, toc + 4)
        self.sections = {}
        for index in range(count):
            name, offset, size = struct.unpack_from('<8sQQ', data, toc + 8 + 24 * index)
            assert offset + size <= end
            self.sections[name.rstrip(b'\0').decode()] = (offset, size)
        def section(name):
            offset, size = self.sections[name]
            return data[offset:offset + size]
        self.classes = names(section('CLAS'))
        self.strings = names(section('STRG'))
        self.properties = names(section('PROP'), True)
        self.objects, offsets = scan_objects(section('OBJE'), u32(section('CHNK'), 4),
                                             len(self.classes), len(self.properties))
        self.object_offsets = [self.sections['OBJE'][0]+start for start in offsets]

    def cls(self, oid):
        return self.classes[u32(self.objects[oid], 0)]

    def read(self, oid):
        data, pos = self.objects[oid], 4
        spans = {}

        def take(fmt):
            nonlocal pos
            result = struct.unpack_from('<' + fmt, data, pos)
            pos += struct.calcsize('<' + fmt)
            return result[0] if len(result) == 1 else list(result)

        def value():
            kind = take('I')
            formats = {0: '?', 1: 'B', 2: 'i', 3: 'I', 4: 'Q', 5: 'f', 6: 'd',
                       11: '3f', 12: '4f', 13: '4B', 14: '3i', 24: 'h', 25: 'H',
                       26: '16s', 29: '8s', 31: '2i', 33: '2f'}
            if kind in formats:
                result = take(formats[kind])
                return result.hex() if isinstance(result, bytes) else result
            if kind in (7, 28):
                return self.strings[take('I')]
            if kind == 8:
                return take(str(take('I')) + 's').decode('utf-16-le')
            if kind == 9:
                marker = take('I')
                if marker == 0xbbbbbbbb:
                    target, cls = take('2I')
                    if target == cls == 0xffffffff:
                        return None
                    assert self.cls(target) == self.classes[cls]
                    return {'ref': target}
                assert marker == 0xaaaaaaaa
                return {'import': take('I')}
            if kind in (17, 18):
                return [value() if kind == 17 else [value(), value()] for _ in range(take('I'))]
            if kind == 34:
                return [value(), value()]
            raise ValueError((oid, self.cls(oid), kind, pos))

        result = {}
        while pos < len(data):
            prop_index = take('I')
            name, owner = self.properties[prop_index]
            assert owner < len(self.classes) and name not in result
            start = pos
            result[name] = value()
            spans[name] = (self.object_offsets[oid] + start, self.object_offsets[oid] + pos)
        assert pos == len(data)
        return result, spans

    def patch(self, changes):
        result = bytearray(self.data)
        normalized = {}
        for oid, fields in changes.items():
            previous, spans = self.read(oid)
            for name, after in fields.items():
                start, end = spans[name]
                kind = u32(result, start)
                fmt = {0: '?', 2: 'i', 3: 'I', 5: 'f', 11: '3f'}.get(kind)
                if fmt is None:
                    raise ValueError(('Unsupported patch type', kind))
                args = after if isinstance(after, list) else [after]
                encoded = struct.pack('<I' + fmt, kind, *args)
                values = struct.unpack('<'+fmt,encoded[4:])
                normalized[(oid,name)]=list(values) if isinstance(after,list) else values[0]
                assert len(encoded) == end - start
                result[start:end] = encoded
        check = Ndf(bytes(result))
        for oid, fields in changes.items():
            readback, _ = check.read(oid)
            for name, expected in fields.items():
                assert readback[name] == normalized[(oid,name)], (oid, name, readback[name], expected)
        for oid in range(len(self.objects)):
            if oid not in changes:
                assert self.objects[oid] == check.objects[oid]
        return bytes(result)


class Scenario:
    def __init__(self, data):
        self.data = data
        assert data[:10] == b'SCENARIO\r\n'
        assert hashlib.md5(data[:10] + data[28:]).digest() == data[10:26]
        self.parts, self.part_offsets = [], []
        pos = 36
        for _ in range(u32(data, 32)):
            size = u32(data, pos)
            pos += 4
            self.part_offsets.append(pos)
            self.parts.append(data[pos:pos + size])
            pos += size
        assert pos == len(data)
        self.ndf = Ndf(self.parts[1])

    def patch_ndf(self, changes):
        result = bytearray(self.data)
        start = self.part_offsets[1]
        replacement = self.ndf.patch(changes)
        result[start:start + len(replacement)] = replacement
        result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
        check = Scenario(bytes(result))
        assert self.parts[0] == check.parts[0]
        assert self.parts[2] == check.parts[2]
        return align_scenario(bytes(result))


def verify_scenario(raw: bytes) -> int:
    """Read the GDP0 record count from the position used by the game loader."""
    scenario = Scenario(raw)
    area, ndf, gdp = scenario.parts
    start = scenario.part_offsets[1]
    size = struct.unpack_from('<Q', ndf, 32)[0]
    # The game rounds the stream position up before reading the GDP0 length.
    # The outer section size includes those zeros, the CNDF size does not.
    cursor = (start + len(ndf) + 3) & ~3
    if (area[:4] != b'AREA' or start % 4 or not 40 <= size <= len(ndf)
            or ndf[size:] != bytes(-size % 4) or cursor != scenario.part_offsets[2] - 4):
        raise ValueError('Invalid scenario CNDF alignment')
    if (u32(raw, cursor) != len(gdp) or len(gdp) < 24 or gdp[:4] != b'GDP0'
            or u32(gdp, 8) + 12 != len(gdp) or 24 + 16 * u32(gdp, 16) != len(gdp)):
        raise ValueError('Invalid scenario GDP0 records')
    return u32(gdp, 16)


def align_scenario(raw: bytes) -> bytes:
    """Pad the outer CNDF section without changing any embedded game data."""
    scenario = Scenario(raw)
    start = scenario.part_offsets[1]
    size = len(scenario.parts[1])
    padding = -size % 4
    if padding:
        result = bytearray(raw)
        result[start + size:start + size] = bytes(padding)
        struct.pack_into('<I', result, start - 4, size + padding)
        result[10:26] = hashlib.md5(result[:10] + result[28:]).digest()
        raw = bytes(result)
    verify_scenario(raw)
    return raw


def read_areas(data, *, accept_import_marker=False, end_offsets=None):
    """Decode the AREA drawing meshes; no claim about runtime capture baking."""
    pos = 0
    def take(fmt):
        nonlocal pos
        result = struct.unpack_from('<' + fmt, data, pos)
        pos += struct.calcsize('<' + fmt)
        return result[0] if len(result) == 1 else list(result)
    def magic(expected=b'AREA'):
        nonlocal pos
        assert data[pos:pos + 4] == expected, (pos, data[pos:pos + 4])
        pos += 4
    magic()
    assert take('I') == 0
    length = take('I')
    assert length + 12 == len(data)
    layers = []
    for layer_index in range(take('I')):
        areas = []
        for _ in range(take('I')):
            magic()
            assert take('I') == 2
            area_id, name_length = take('2I')
            name = data[pos:pos + name_length].decode('utf-8').rstrip('\0')
            pos += (name_length + 3) // 4 * 4
            magic()
            attachment = take('3f')
            magic()
            clipped = [take('4I') for _ in range(take('I'))]
            magic()
            border_triangles = take('4I')
            magic()
            border_vertices = take('2I')
            magic()
            vertex_count, triangle_count = take('2I')
            vertices = [take('5f') for _ in range(vertex_count)]
            magic()
            triangles = [take('3I') for _ in range(triangle_count)]
            assert all(max(t) < vertex_count for t in triangles)
            magic()
            take('I')
            magic()
            if end_offsets is not None:end_offsets.append(pos)
            magic(b'EUG0' if accept_import_marker and data[pos:pos+4]==b'EUG0' else b'END0')
            areas.append({'id': area_id, 'name': name, 'attachment': attachment,
                          'clipped': clipped, 'border_triangles': border_triangles,
                          'border_vertices': border_vertices, 'vertices': vertices,
                          'triangles': triangles})
        layers.append(areas)
    assert pos == len(data)
    return layers
