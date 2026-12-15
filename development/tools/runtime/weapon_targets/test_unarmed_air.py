"""Regression for ammunition-EVAC eligibility, independent of in-flight stock."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.unarmed_air import unarmed


class Aircraft(unittest.TestCase):
    def setUp(self):
        self.unit = {'Modules':[('AttacheAeroport',{'ref':1}),('WeaponManager',{'ref':2})]}
        self.manager = dict(Salves=[-1]*29,TurretDescriptorList=[])
        self.turret = dict(MountedWeaponDescriptorList=[])
        self.db = type('DB',(),{
            'read':{2:self.manager,3:self.turret}.__getitem__,
            'cls':staticmethod(lambda _:'TWeaponManagerModuleDescriptor')})()

    def test_no_stores_at_spawn(self):
        self.assertTrue(unarmed(self.db,self.unit))
        self.manager['TurretDescriptorList']=[{'ref':3}]
        self.assertTrue(unarmed(self.db,self.unit))

    def test_expended_armed_sortie_still_evacuates(self):
        self.manager['TurretDescriptorList']=[{'ref':3}]
        self.turret['MountedWeaponDescriptorList']=[{'ref':4}]
        for remaining in (4,0,-1):
            self.manager['Salves'][0]=remaining
            self.assertFalse(unarmed(self.db,self.unit))

    def test_other_units_untouched(self):
        self.assertFalse(unarmed(self.db,{'Modules':self.unit['Modules'][1:]}))


if __name__=='__main__':
    unittest.main()
