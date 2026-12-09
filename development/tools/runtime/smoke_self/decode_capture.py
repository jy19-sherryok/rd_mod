"""Decode bounded smoke captures. Does not access or alter a game process."""
import argparse
import json
import struct
from pathlib import Path

RECORD_SIZE = 964


def decode(data):
    if len(data) % RECORD_SIZE or len(data) > RECORD_SIZE * 8:
        raise ValueError('Incomplete or oversized capture')
    rows = []
    for offset in range(0, len(data), RECORD_SIZE):
        record = data[offset:offset + RECORD_SIZE]
        fields = struct.unpack_from('<10I', record)
        magic, size, sequence, thread, source, descriptor, result, ns, nd, nr = fields
        if magic != 0x534d4b31 or size != RECORD_SIZE:
            raise ValueError('Unknown record format')
        if not 1 <= sequence <= 8 or ns not in (0, 512) or nd not in (0, 96) or nr not in (0, 128):
            raise ValueError('Invalid record')
        params = record[40:212]
        source_data = record[228:740]
        desc_data = record[740:836]
        result_data = record[836:964]
        u32 = lambda b, at: struct.unpack_from('<I', b, at)[0]
        rows.append({
            'sequence': sequence, 'thread': thread,
            'team': hex(source), 'descriptor': hex(descriptor), 'result': hex(result),
            'position_internal': struct.unpack_from('<3f', params, 0x18),
            'team_vtable': hex(u32(source_data, 0)) if ns else None,
            'team_id': hex(u32(source_data, 0x20)) if ns else None,
            'team_owner_index': u32(source_data, 0x5c) if ns else None,
            'smoke_guid': desc_data[0xc:0x1c].hex() if nd else None,
            'smoke_world': u32(desc_data, 0x20) if nd else None,
            'result_vtable': hex(u32(result_data, 0)) if nr else None,
            'result_descriptor_pointer': hex(u32(result_data, 0x28)) if nr else None,
            'team_words': [hex(x) for x in struct.unpack('<128I', source_data)] if ns else [],
        })
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    args = parser.parse_args()
    print(json.dumps(decode(args.capture.read_bytes()), indent=2))
