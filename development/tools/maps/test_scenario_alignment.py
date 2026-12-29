"""Asset-free tests for the tactical scenario stream alignment."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_io import Scenario, align_scenario, verify_scenario


def fixture(remainder, points=1):
    # A syntactically valid empty object table with one variable-length string.
    sections = {
        b'CLAS': b'', b'PROP': b'', b'OBJE': b'', b'CHNK': bytes(8),
        b'STRG': struct.pack('<I', remainder) + b'x' * remainder,
    }
    toc = bytearray(struct.pack('<4sI', b'TOC0', len(sections)))
    ndf = bytearray(struct.pack('<4sI4sIQQQ', b'EUG0', 0, b'CNDF', 0, 0, 40, 0))
    for tag, data in sections.items():
        toc += struct.pack('<8sQQ', tag, len(ndf), len(data))
        ndf += data
    struct.pack_into('<QQQ', ndf, 16, len(ndf), 40, len(ndf) + len(toc))
    ndf += toc
    area = struct.pack('<4sII', b'AREA', 0, 0)
    gdp = struct.pack('<4s4I', b'GDP0', 0, 12 + 16 * points, 0, points)
    gdp += struct.pack('<fffI', 1, 2, 3, 1) * points + bytes(4)
    raw = bytearray(b'SCENARIO\r\n' + bytes(18) + struct.pack('<II', 4, 3))
    for part in (area, ndf, gdp):
        raw += struct.pack('<I', len(part)) + part
    return signed(raw)


def signed(raw):
    raw[10:26] = hashlib.md5(raw[:10] + raw[28:]).digest()
    return bytes(raw)


class ScenarioAlignment(unittest.TestCase):
    def test_padding_retains_payloads(self):
        for remainder in range(4):
            for points in (0, 1, 2950):
                with self.subTest(remainder=remainder, points=points):
                    raw = fixture(remainder, points)
                    before = Scenario(raw)
                    if remainder:
                        with self.assertRaises(ValueError):
                            verify_scenario(raw)
                    corrected = align_scenario(raw)
                    self.assertEqual(verify_scenario(corrected), points)
                    self.assertEqual(align_scenario(corrected), corrected)
                    if not remainder:
                        self.assertEqual(corrected, raw)
                    after = Scenario(corrected)
                    self.assertEqual(before.parts[0], after.parts[0])
                    self.assertEqual(before.parts[1] + bytes(-remainder % 4), after.parts[1])
                    self.assertEqual(before.parts[2], after.parts[2])

    def test_kinmen_loader_would_skip_gdp(self):
        raw = fixture(2, 2950)
        for data, expected in ((raw, 0x44470000), (align_scenario(raw), 47224)):
            scene = Scenario(data)
            cursor = (scene.part_offsets[1] + len(scene.parts[1]) + 3) & ~3
            self.assertEqual(struct.unpack_from('<I', data, cursor)[0], expected)

    def test_rejects_invalid_record_count_or_nonzero_padding(self):
        raw = align_scenario(fixture(3))
        gdp = Scenario(raw).part_offsets[2]
        for pos in (gdp + 16, gdp - 5):
            malformed = bytearray(raw)
            malformed[pos] ^= 1
            with self.assertRaises(ValueError):
                align_scenario(signed(malformed))


if __name__ == '__main__':
    unittest.main()
