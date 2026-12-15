"""Use an armed sibling only in memory. Never add a test loadout to the game."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from awacs.build_data import body
from fpv.build_data import Edat, MEMBER
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import BASE
from weapon_targets.unman import apply


@unittest.skipUnless((BASE/'NDF_Win.dat').is_file(),'local TEST archive required')
class OwnerIsolation(unittest.TestCase):
    def test_shared_armed_loadout(self):
        e = APSEditor(Edat(BASE/'NDF_Win.dat').get(MEMBER))
        original = 20613
        sibling = e.clone(original,'unman/test/armed')
        packed,before = e.finish()
        _,after = apply(packed,before,[dict(unit=sibling,id='test',tags=['UNMAN']),
                                     dict(unit=original,id='control',tags=[])])
        self.assertEqual([i for i,x in enumerate(before.o) if after.o[i]!=x],[sibling])
        ordinary = dict(after.read(original)['Modules'])
        protected = dict(after.read(sibling)['Modules'])
        self.assertEqual(ordinary['WeaponManager'],protected['WeaponManager'])
        self.assertTrue(after.read(body(after,protected['WeaponManager']))['TurretDescriptorList'])

        def common(m):
            return after.read(after.read(body(after,m['Damage']))['CommonDamageDescriptor']['ref'])
        control,tagged = common(ordinary),common(protected)
        for field in ('PhysicalDamagesEffects','BlindageProperties','PaliersPhysicalDamages'):
            self.assertEqual(control[field],tagged[field])
        self.assertNotEqual(control['SuppressDamagesEffects'],tagged['SuppressDamagesEffects'])
        for item in tagged['SuppressDamagesEffects']:
            effects = after.read(item['ref'])
            for field in ('VehiculeFiringRateMultiplier','VehiculeDispersionMultiplier',
                          'ArtilleryDispersionMultiplier','CanonFiringRateMultiplier',
                          'InfAndCanonDispersionMultiplier','InfFiringRateMultiplier'):
                self.assertEqual(effects[field],1)
            self.assertEqual(effects.get('HitModifier',0),0)


if __name__=='__main__':
    unittest.main()
