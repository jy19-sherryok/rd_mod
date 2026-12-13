"""Locate NDF object boundaries without splitting inside typed values."""
import struct


def u32(data, pos):
    return struct.unpack_from('<I', data, pos)[0]


def ambiguous_split(objects, classes, properties):
    # A legitimate next class may itself start with AB. Validate only the
    # preceding records in these runs before paying for a complete typed scan.
    for i, obj in enumerate(objects):
        if i and obj.startswith(b'\xab'):
            try:
                scan_objects(objects[i-1]+b'\xab'*4, 1, classes, properties)
            except (AssertionError, ValueError, struct.error):
                return True
    return False


def scan_objects(raw, count, classes, properties):
    # GUID bytes can end in AB, adjacent to the four-byte terminator.
    # Scan typed values instead of splitting arbitrary payload bytes.
    sizes = {0: 1, 1: 1, 2: 4, 3: 4, 4: 8, 5: 4, 6: 8,
             7: 4, 11: 12, 12: 16, 13: 4, 14: 12, 24: 2,
             25: 2, 26: 16, 28: 4, 29: 8, 31: 8, 33: 8}

    def skip_value(pos):
        kind = u32(raw, pos)
        pos += 4
        if kind in sizes:
            pos += sizes[kind]
        elif kind == 8:
            pos += 4 + u32(raw, pos)
        elif kind == 9:
            marker = u32(raw, pos)
            assert marker in (0xaaaaaaaa, 0xbbbbbbbb)
            pos += 8 if marker == 0xaaaaaaaa else 12
        elif kind in (17, 18):
            count = u32(raw, pos)
            pos += 4
            for _ in range(count * (2 if kind == 18 else 1)):
                pos = skip_value(pos)
        elif kind == 34:
            pos = skip_value(skip_value(pos))
        else:
            raise ValueError(('Unsupported CNDF boundary type', kind, pos-4))
        assert pos <= len(raw)
        return pos

    objects, offsets = [], []
    pos = 0
    for _ in range(count):
        start = pos
        assert u32(raw, pos) < classes
        pos += 4
        while u32(raw, pos) != 0xabababab:
            assert u32(raw, pos) < properties
            pos = skip_value(pos + 4)
        objects.append(raw[start:pos])
        offsets.append(start)
        pos += 4
    assert pos == len(raw)
    return objects, offsets
