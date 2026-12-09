"""Summarize read-only inspect_live snapshots; never access the game process."""
import argparse
import json
from pathlib import Path
import struct


def summarize(path):
    snapshot = json.loads(Path(path).read_text(encoding='utf-8'))
    result = {'file': str(path), 'pid': snapshot['pid'],
              'tick': snapshot.get('simulation_tick'), 'units': []}
    for unit in snapshot.get('units', []):
        header = bytes.fromhex(unit['header'])
        row = {'uid': hex(struct.unpack_from('<I', header, 0x20)[0]),
               'address': unit['address']}
        for module in unit['modules']:
            raw = bytes.fromhex(module['data'])
            if len(raw) < 4:
                continue
            vtable = struct.unpack_from('<I', raw)[0]
            if vtable == 0x19a1184 and len(raw) >= 0x3c:
                row['position'] = struct.unpack_from('<3f', raw, 0x30)
            elif vtable == 0x19b5a98 and len(raw) >= 0x1c:
                training, policy, xp = struct.unpack_from('<IIf', raw, 0x10)
                row['experience'] = dict(training=training, policy=policy, xp=xp)
            elif vtable == 0x19b5b08 and len(raw) >= 0x230:
                maximum = struct.unpack_from('<f', raw, 0x194)[0]
                received = struct.unpack_from('<f', raw, 0x19c)[0]
                row['health'] = dict(maximum=maximum, received=received, remaining=maximum-received)
                row['armor_table_indices'] = struct.unpack_from('<5I', raw, 0x21c)
            elif vtable == 0x19b3dbc and len(raw) >= 0x20:
                capacity, amount = struct.unpack_from('<2f', raw, 0x18)
                row['fuel'] = dict(capacity=capacity, amount=amount)
        result['units'].append(row)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshots', nargs='+', type=Path)
    for path in parser.parse_args().snapshots:
        print(json.dumps(summarize(path), ensure_ascii=False, indent=2))
