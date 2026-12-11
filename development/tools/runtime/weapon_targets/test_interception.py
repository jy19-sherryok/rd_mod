import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.classification import Kind
from weapon_targets.interception import projectile_range


class Ranges(unittest.TestCase):
    def test_native_def_preserved(self):
        self.assertEqual(projectile_range(dict(PorteeMaximaleProjectile=42,PorteeMaximaleHA=100),Kind.RADAR_AA),(42,'native-DEF'))

    def test_full_aa_maximum_including_heli_aam(self):
        for kind in (Kind.RADAR_AA,Kind.IR_AA):
            self.assertEqual(projectile_range(dict(PorteeMaximaleTBA=120,PorteeMaximaleHA=200),kind),(200,'full-AA'))

    def test_cannon_and_rotary_machine_gun_are_distinct(self):
        a=dict(TypeArme='ececc6b919010000',PorteeMaximaleTBA=120,Arme=3)
        self.assertEqual(projectile_range(a,Kind.OTHER),(120,'full-AA'))
        a['Arme']=0
        self.assertEqual(projectile_range(a,Kind.OTHER),(60,'half-AA'))

    def test_other_uses_half_max_and_zero_stays_zero(self):
        self.assertEqual(projectile_range(dict(PorteeMaximaleTBA=200,PorteeMaximaleHA=300),Kind.OTHER),(150,'half-AA'))
        self.assertEqual(projectile_range(dict(PorteeMaximale=1000),Kind.ATGM),(0,'half-AA'))


if __name__=='__main__':unittest.main()
