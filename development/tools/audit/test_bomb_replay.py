import contextlib
import io
import unittest

from bomb_replay import audit, guided_events
from projectile_fx import check_family


class FlightAudit(unittest.TestCase):
    def test_derivatives(self):
        copies = {3:1, 4:2}
        self.assertEqual(check_family({1,3}, copies, 1), {1})
        for members in ({1}, {1,3,4}, {3}):
            with self.assertRaises(AssertionError):
                check_family(members, copies, 1)

    def test_guided(self):
        launch = 'PLUGIN weapon-targets: guided bomb launch entity=ab tick=3\n'
        damage = 'PLUGIN weapon-targets: guided bomb damage entity=ab tick=7\n'
        destroy = 'PLUGIN weapon-targets: guided bomb destroy entity=ab tick=7\n'
        self.assertEqual(guided_events(launch+damage+destroy), [('ab',3,7,False,7)])
        self.assertEqual(guided_events(launch+damage.replace('damage','contact')+destroy),
                         [('ab',3,None,True,7)])
        for bad in (launch, destroy, launch+launch+destroy):
            with self.assertRaises(AssertionError):
                guided_events(bad)

    def test_world_reset(self):
        marker = 'PLUGIN awacs: airborne providers=0 tick=0\n'
        bomb = ('PLUGIN weapon-targets: proxy kind=6 shot=1 entity=ab\n'
                'PLUGIN weapon-targets: attached bomb shot=1 entity=ab\n'
                'PLUGIN weapon-targets: impact shot=1 proxy=ab cancelled=0 primary=1\n')
        shell = 'PLUGIN weapon-targets: impact shot=1 proxy=cd cancelled=0 primary=1\n'
        with contextlib.redirect_stdout(io.StringIO()):
            audit(marker+bomb+marker+shell)
            with self.assertRaises(AssertionError):
                audit(marker+bomb+shell)
            with self.assertRaises(AssertionError):
                audit(marker+bomb+marker+'PLUGIN weapon-targets: proxy spawn FAILED kind=6')


if __name__ == '__main__':
    unittest.main()
