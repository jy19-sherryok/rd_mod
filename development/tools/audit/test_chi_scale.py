"""Small numeric checks independent of the local Toolkit workspace."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_probe"))
from rotary_scale import (
    GROUND,
    MI8,
    FLOOR,
    blade_factor,
    floor_offset,
    hub,
    oriented_ids,
    scale,
    units,
)


class ScaleTest(unittest.TestCase):
    def test_winding(self):
        tri = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype="f")
        copies = np.stack([tri, np.roll(tri, 1, axis=0), tri[::-1], np.roll(tri[::-1], 2, axis=0)])
        copies[1, 2, 2] = -0.0
        self.assertEqual(oriented_ids(copies).tolist(), [0, 2])

    def test_z8_disc_and_tail(self):
        mast = np.array(hub(True, 1))
        tail = np.array(hub(True, 2))
        diameter = 30.20901 / 1.25 * blade_factor(True, 1) * scale(True) * 100 / MI8
        tail_diameter = 7.37004 / 1.25 * blade_factor(True, 2) * scale(True) * 100 / MI8
        self.assertAlmostEqual(diameter, 18.90)
        self.assertAlmostEqual(tail_diameter, 4.0)
        span = (mast[0] - tail[0]) * 100 / MI8 + (diameter + tail_diameter) / 2
        self.assertAlmostEqual(span, 23.05)

    def test_precalibrated_keeps_one_conversion(self):
        for key in ("Z20TR", "Z20F", "Z8G", "Z8LTR"):
            self.assertEqual(units(key, "heli"), GROUND)
        self.assertAlmostEqual(25.17562 / 1.25 * scale(False) * 100 / MI8, 16.36)
        self.assertAlmostEqual(hub(False, 1)[2] - FLOOR, (1.89414 - FLOOR) * scale(False))
        self.assertNotEqual(units("new", "heli"), GROUND)
        self.assertEqual(units("new", "land"), GROUND)

    def test_preserve_contact_and_socket_height(self):
        v = np.array([[[0, 0, -2.13], [1, 0, 0], [0, 1, 0.51]]])
        for key, kind in (
            ("Z19H", "heli"),
            ("FPVR", "land"),
            ("Z8G", "heli"),
            ("W09", "land"),
        ):
            out = v[:, :, 2] * units(key, kind) + 100 * floor_offset(key, kind, v)
            self.assertAlmostEqual(out.min(), v[:, :, 2].min() * GROUND)
            self.assertAlmostEqual(np.ptp(out), np.ptp(v[:, :, 2]) * units(key, kind))


if __name__ == "__main__":
    unittest.main()
