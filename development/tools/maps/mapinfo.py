"""Read native INFO/GRA3 navigation chunks without interpreting unknown flags."""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class Chunk:
    tag: bytes
    index: int
    payload: bytes

    def encode(self):
        return struct.pack('<4sII', self.tag, self.index, len(self.payload)) + self.payload + self.tag


def chunks(data):
    assert data[:8] == b'INFOI0\r\n'
    assert struct.unpack_from('<I', data, 16)[0] == len(data)-20
    pos = 20
    result = []
    while pos < len(data):
        tag, index, size = struct.unpack_from('<4sII', data, pos)
        end = pos + 12 + size
        assert end + 4 <= len(data) and data[end:end+4] == tag
        result.append(Chunk(tag, index, data[pos+12:end]))
        pos = end + 4
    assert pos == len(data)
    assert len(result) == struct.unpack_from('<I', data, 12)[0]
    return result


def nodes(payload):
    assert payload[:4] == b'GRA3' and payload[40:44] == b'GRA3'
    count = struct.unpack_from('<H', payload, 16)[0]
    # The graph loader removes the first magic. Array offsets are relative to
    # the remaining graph, not to the start of the on-disk GRA3 chunk.
    base = 4 + struct.unpack_from('<I', payload, 20)[0]
    assert base + count * 24 <= len(payload)
    return [struct.unpack_from('<3f3I', payload, base + i * 24) for i in range(count)]


def path(data, index):
    matches = [c for c in chunks(data) if (c.tag, c.index) == (b'PATH', index)]
    assert len(matches) == 1
    return matches[0]


def covers(payload, point):
    return any(r > 0 and (x-point[0])**2 + (y-point[1])**2 <= r*r
               for x, y, r, *_ in nodes(payload))


def replace_path(data, replacement):
    assert replacement.tag == b'PATH'
    rows = chunks(data)
    assert sum((c.tag, c.index) == (replacement.tag, replacement.index) for c in rows) == 1
    output = bytearray(data[:20] + b''.join(
        (replacement if (c.tag, c.index) == (replacement.tag, replacement.index) else c).encode()
        for c in rows))
    struct.pack_into('<I', output, 16, len(output)-20)
    output=bytes(output)
    assert path(output, replacement.index) == replacement
    assert [c for c in chunks(output) if c.index != replacement.index or c.tag != b'PATH'] == [
        c for c in rows if c.index != replacement.index or c.tag != b'PATH']
    return output
