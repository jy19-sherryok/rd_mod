import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.classification import Kind
from weapon_targets.interception import projectile_range,group,SHIP_AA,envelope


class Ranges(unittest.TestCase):
    def test_game_groups(self):
        for kind in (Kind.RADAR_AA,Kind.IR_AA):
            self.assertEqual(group(dict(TypeArme=SHIP_AA),kind),'SHIP_AA')
        self.assertEqual(group({},Kind.RADAR_AA),'RADAR_AA')
        self.assertEqual(group({},Kind.RADAR_AAM),'RADAR_AAM')
        self.assertIsNone(group({},Kind.IR_AA))
        gun=dict(Arme=3,Guidance=1,PorteeMaximaleHA=1)
        self.assertEqual(group(gun,Kind.OTHER),'RADAR_GUN')
        for change in (dict(Arme=7),dict(Guidance=0),dict(PorteeMaximaleHA=0)):
            self.assertIsNone(group(dict(gun,**change),Kind.OTHER))

    def test_expanded_candidate_radius(self):
        gun = dict(Arme=3,Guidance=1,PorteeMaximaleHA=200,PorteeMaximaleProjectile=100)
        self.assertEqual(envelope(gun,Kind.OTHER,1.5),(100,150,'native-DEF'))
        self.assertEqual(envelope(dict(gun,Guidance=0),Kind.OTHER,1.5),(100,100,'native-DEF'))
        for k in (Kind.RADAR_AA,Kind.RADAR_AAM,Kind.IR_AA):
            self.assertEqual(envelope(dict(gun,ProjectileType=5),k,1.5),(100,100,'native-DEF'))

    def test_native_def_preserved(self):
        self.assertEqual(projectile_range(dict(PorteeMaximaleProjectile=42,PorteeMaximaleHA=100),Kind.RADAR_AA),(42,'native-DEF'))

    def test_full_aa_maximum_including_heli_aam(self):
        for kind in (Kind.RADAR_AA,Kind.IR_AA,Kind.RADAR_AAM):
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
