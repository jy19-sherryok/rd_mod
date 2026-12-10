"""Pilot cleanup must preserve native gear and valid list separators."""
import unittest
from strip_pilots import strip_pilots


class PilotCleanup(unittest.TestCase):
    gear = "@object_1 TSubDepiction ( IdName : t07 = 'Landing Gear' Selector = ('InShowRoom') )"
    pilot = "@object_2 TSubDepiction toplevel ( Anchor : t07 = 'Pilot' Depiction = ( Note = 'quoted ) (' ) )"

    def test_list_positions_and_adjacent_pilots(self):
        for children in ([self.pilot, self.gear], [self.gear, self.pilot],
                         [self.pilot], [self.gear, self.pilot, self.pilot],
                         [self.pilot, self.pilot, self.gear]):
            with self.subTest(children=children):
                source = 'SubDepictions = [ ' + ', '.join(children) + ' ]'
                cleaned, count = strip_pilots(source)
                self.assertEqual(count, children.count(self.pilot))
                self.assertEqual(''.join(cleaned.split()),
                                 ''.join(('SubDepictions = [ '+(', '.join(x for x in children if x != self.pilot))+' ]').split()))
                self.assertEqual(strip_pilots(cleaned), (cleaned, 0))

    def test_mesh_identifies_pilot_without_anchor(self):
        source = "[ @object_2 TSubDepiction ( Depiction = ( FileName = w'GameData:/Units/Pilote.Ase2NdfBin' ) ), " + self.gear + ' ]'
        cleaned, count = strip_pilots(source)
        self.assertEqual(count, 1)
        self.assertIn(self.gear, cleaned)
        self.assertNotIn('Pilote.Ase2NdfBin', cleaned)

    def test_promotes_shared_lod_declared_inside_pilot(self):
        source = "[ @object_2 TSubDepiction ( Anchor : t07 = 'Pilot' Depiction = @object_3 TDepictionDescriptor ( SelectorId = 'none' ) ), @object_4 TSubDepiction ( Depiction = &object_3 ) ]"
        cleaned, count = strip_pilots(source)
        self.assertEqual(count, 1)
        self.assertNotIn('Pilot', cleaned)
        self.assertIn("Depiction = @object_3 TDepictionDescriptor ( SelectorId = 'none' )", cleaned)
        self.assertEqual(strip_pilots(cleaned), (cleaned, 0))


if __name__ == '__main__':
    unittest.main()
