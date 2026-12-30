"""Exercise the integrated ground cruise overlay in memory, before or after install."""
from pathlib import Path
import math
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets import cruise_ranges as ranges, chi46


class GroundCruiseRanges(unittest.TestCase):
    def test_managed_loadouts_only(self):
        registered = {sid.upper() for sid, (_, _, key) in chi46.ROWS.items()
                      if key in chi46.CRUISE or sid in chi46.CRUISE_LOADOUTS}
        self.assertEqual(len(registered), 5)
        self.assertEqual(registered, {name for _, name, _, _ in ranges.ROUNDS.values()})
        for low, high in ((0, 0), (1, 1), (10, 5)):
            with self.assertRaises(ValueError):
                chi46.cruise_sea_ranges({"PorteeMinimale": low, "PorteeMaximale": high})

    def test_exact_field_offsets_and_repeat_pass(self):
        # Reproduce the old values even on an already updated installation.
        raw = ranges.Edat(ranges.NDF).get(ranges.MEMBER)
        original = ranges.ub.Ndf(bytes(ranges.ub.unpack_ndf(raw)[0]))
        old = bytearray(original.data)
        expected = bytearray(original.data)
        for aid in ranges.ROUNDS:
            _, spans = original.read(aid)
            for field, value in (("PorteeMinimale", 104000.), ("PorteeMaximale", 0.)):
                a, b = spans[field]
                start, end = spans[field + "Bateaux"]
                self.assertEqual(original.data[start:start+4], struct.pack("<I", 5))
                self.assertEqual(end-start, 8)
                struct.pack_into("<f", old, start+4, value)
                expected[start:end] = original.data[a:b]
        fixed = ranges.repair(ranges.ub.pack_ndf(bytes(old)))
        # Compare the entire uncompressed member, including prices, models, smoke and other ammo.
        self.assertTrue(ranges.ub.unpack_ndf(fixed)[0] == expected)
        self.assertEqual(ranges.repair(fixed), fixed)

    def test_pitch_and_surface_envelope(self):
        raw = ranges.Edat(ranges.NDF).get(ranges.MEMBER)
        db = ranges.APSEditor(raw).db
        fixed = ranges.pitch(raw)
        after = ranges.APSEditor(fixed).db
        turrets = {t: a for _, _, _, t, _, a, _ in ranges.installed_racks(db)
                   if a in ranges.ROUNDS}
        self.assertEqual(len(turrets), 5)
        self.assertEqual(len(db.o), len(after.o))
        self.assertTrue(all(a == b or i in turrets
                            for i, (a, b) in enumerate(zip(db.o, after.o))))
        for t, aid in turrets.items():
            low = after.read(t)["AngleRotationMinPitch"]
            self.assertAlmostEqual(math.degrees(low), -10., places=4)
            self.assertEqual(after.read(t), db.read(t) | {"AngleRotationMinPitch": low})
            # Gunboat Diplomacy. Use the recorded launcher's altitude and
            # substitute sea level at near, middle and far horizontal distances.
            _, _, near, far = ranges.ROUNDS[aid]
            for distance in (near, 5739.51, far):
                self.assertLess(low, math.atan2(31948.8 - 38350, distance * chi46.SCALE))
        self.assertEqual(ranges.pitch(fixed), fixed)


if __name__ == "__main__":
    unittest.main()
