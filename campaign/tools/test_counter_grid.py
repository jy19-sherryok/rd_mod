"""Campaign visual grid generation. No local game archives required."""
import tempfile
import unittest
from pathlib import Path

from counter_grid import HALF, STEP, generate, stencil


class CounterGridTests(unittest.TestCase):
    zone = {"id":"z", "center":[0,0], "geometry":{"type":"Polygon", "coordinates":[[
        [-100000,-100000],[100000,-100000],[100000,100000],[-100000,100000],[-100000,-100000]]]}}

    def test_sector_boundary_and_facilities(self):
        mask = stencil(self.zone, [(0,0)])
        self.assertEqual(mask[HALF,HALF],0)
        self.assertEqual(mask[HALF,HALF+1],0)
        self.assertEqual(mask[HALF,HALF+7],4)
        self.assertEqual(mask[HALF,HALF+11],1)
        self.assertEqual(mask[HALF,HALF+12],0)
        self.assertEqual(mask.shape,(2*HALF+1,)*2)
        self.assertGreater(STEP*12,100000)

    def test_centroid_does_not_follow_native_origin(self):
        shifted = dict(self.zone, center=[85000, -50000])
        self.assertTrue((stencil(self.zone, [(0,0)]) == stencil(shifted, [(0,0)])).all())
        self.assertEqual(stencil(shifted, [])[HALF, HALF], 4)
        self.assertEqual(shifted["center"], [85000, -50000])

    def test_forms_and_scope(self):
        group = dict(category="ground", transport={"mode":"sea"}, nation="TW",
                     arrival="start", day0Airlift=True)
        plan = dict(day0=True,zones=[self.zone],sites=[],groups=[group])
        def identity(g,suffix):
            return bytes([len(suffix)])*16
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"grid.inc"
            generate(plan,identity,path)
            source = path.read_text()
            for entry in ["Land,1","Ship,0","Plane,0"]:
                self.assertEqual(source.count(entry),1)
            generate({},identity,path)
            self.assertNotIn("Land",path.read_text())
