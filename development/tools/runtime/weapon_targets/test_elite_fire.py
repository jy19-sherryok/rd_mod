"""Roster-independent policy tests, including a future two-person FPV team."""
import unittest
from weapon_targets.elite_fire import ELITE, RECON, policy, slot


SPECIAL = 'NATO_Special_force'


class InfantryTests(unittest.TestCase):
    def test_training(self):
        for size in (5, 10, 15):
            for fields, expected in [({'TypeUnitValue': 21}, 'special'),
                                     ({'TypeUnitHintToken': RECON}, 'recon')]:
                card = dict(fields, Training=ELITE)
                self.assertEqual(policy(card, SPECIAL, size, False), expected)
                self.assertIsNone(policy(card, SPECIAL, 2, False))
                self.assertIsNone(policy(dict(fields, veterancy='elite'), SPECIAL, size, False))
        self.assertIsNone(policy(dict(TypeUnitValue=21, Training=ELITE), 'NATO_Infantry', 10, False))

    def test_fpv(self):
        for size in (2, 5, 10, 15):
            self.assertEqual(policy({}, None, size, True), 'fpv')
            self.assertEqual(policy(dict(TypeUnitValue=21, Training=ELITE), SPECIAL, size, True), 'fpv')
        self.assertEqual(slot(dict(SalvoStockIndex=28, SalvoStockIndex_ForInterface=-1)), -1)
        self.assertEqual(slot(dict(SalvoStockIndex=3, SalvoStockIndex_ForInterface=2)), 2)


if __name__ == '__main__':
    unittest.main()
