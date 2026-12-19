"""Synthetic two-player fixtures. Run with unittest discovery in this folder."""
import csv
import struct
import tempfile
import unittest
from pathlib import Path

import compare_multiplayer as mp


def packet(slot, body=b'', count=0):
    return struct.pack('<IIIH', 0, slot, count, len(body)) + body


def recording(p0, p1):
    frame = b'\0' * 4
    parts = [(b'rply', b'{"game":{"Map":"test"}}'), (b'star', frame),
             (b'pact', p0), (b'pact', p1), (b'endt', frame)]
    data = bytearray(b'ESAV' + bytes(36))
    for tag, part in parts:
        data.extend(struct.pack('>4sIII', tag, 0, len(part), 0) + part)
    struct.pack_into('>I', data, 8, len(data))
    return data


class Comparison(unittest.TestCase):
    def test_mp045(self):
        raw = bytearray(91)
        struct.pack_into('<BI', raw, 0, 7, 1)
        struct.pack_into('<8s4IB', raw, 61, b'RMD1RMP1', 1, 7, 0x10304, 0x1a000f, 1)
        self.assertEqual(mp.mp045_command(raw), 'add #1 args=00010304,001a000f')
        raw[85] = 0
        self.assertEqual(mp.mp045_command(raw), 'invalid extension')
        self.assertEqual(mp.mp045_command(bytes(91)), '')

    def test_frames(self):
        body = struct.pack('<BII16sI', 7, 1, 123, bytes(16), 0)
        body += struct.pack('<ff28xII18x', 10.5, -5.75, 19, 9)
        deploy = struct.pack('<B13xI24x16s', 13, 40, bytes(16))
        p0 = packet(0, body + deploy, 2)
        _, frames = mp.replay(recording(p0, packet(1)))
        order, buy = list(mp.commands(frames[0][1]))
        self.assertEqual(order[2], [('0000007b', '00'*16)])
        self.assertEqual(order[4:8], ('13', '09', 10.5, -5.75))
        self.assertEqual(buy[-1], deploy)

    def test_reject_incomplete_and_unknown(self):
        good = recording(packet(0), packet(1))
        for data in [good[:-1], recording(packet(1), packet(0)), recording(packet(0)[:-1], packet(1))]:
            with self.assertRaises(ValueError):
                mp.replay(data)
        for data in [packet(0, b'\x07', 1), packet(0, b'\xff', 1), packet(0, b'\x00'), packet(0, b'', 1)]:
            with self.assertRaises(ValueError):
                list(mp.commands(data))

    def test_missing_peer_is_not_a_match(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = root/'a', root/'b'
            a.write_bytes(recording(packet(0), packet(1)))
            b.write_bytes(recording(packet(0), packet(1, b'\x02' + bytes(21), 1)))
            stats = mp.compare_replays(root, [(a, b), (b, None)], {})
            self.assertEqual([s['different_frames'] for s in stats], [1, None])
            with (root/'frames.csv').open(encoding='utf-8-sig') as f:
                self.assertEqual([row['输入对照'] for row in csv.DictReader(f)],
                                 ['一致', '不同', '仅朋友录像', '仅朋友录像'])

    def test_trace_fields_and_session_boundaries(self):
        self.assertEqual(mp.signature('tick=12345678 source=00000001 target=ffffffff command 01010100'),
                         'tick=12345678 source=# target=none command 01010100')
        start = 'PLUGIN air-command: attached 4 tabs'
        event = 'PLUGIN landing: acquired ship=00000001'
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(mp.compare_events(Path(folder), [start, event, event, start],
                                               [start, event, start, event]), (4, 4, 3))


if __name__ == '__main__':
    unittest.main()
