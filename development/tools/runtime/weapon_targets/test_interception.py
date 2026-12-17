import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.classification import Kind
from weapon_targets.interception import projectile_range,group,SHIP_AA,envelope,fpv_only
from weapon_targets.gun_classes import family, LMG, MMG, HMG, ROTARY, AUTOCANNON, reclassifications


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
        for code in (3,6):
            a=dict(TypeArme=ROTARY,Caliber='b21c0c0000000000',PorteeMaximaleTBA=120,Arme=code)
            self.assertEqual(projectile_range(a,Kind.OTHER),(120,'full-AA'))
            self.assertFalse(fpv_only(a))
        a.update(Caliber='b28c948300000000',Arme=3)
        self.assertEqual(projectile_range(a,Kind.OTHER),(60,'half-AA'))
        self.assertTrue(fpv_only(a))

    def test_caliber_before_damage(self):
        for native in (LMG,MMG,HMG,AUTOCANNON,ROTARY):
            gun=dict(TypeArme=native,Caliber='b21c0c0000000000',Arme=5)
            self.assertEqual(family(gun),AUTOCANNON)
            gun.update(Caliber='b26c948500000000')
            self.assertEqual(family(gun),HMG)
        for native in (LMG,MMG):
            self.assertEqual(family(dict(TypeArme=native,Caliber='b23c1c2502000000')),native)
        self.assertEqual(family(dict(TypeArme=MMG,Caliber='b28c948300000000',Arme=1)),HMG)
        self.assertIsNone(family(dict(TypeArme='b75abb7307000000',Caliber='b21c0c0000000000',Arme=6)))
        self.assertIsNone(family(dict(TypeArme='b31e95b36b5e0000',Arme=27)))

    def test_shared_ap_is_local_to_turret_stock_and_caliber(self):
        class DB:
            o=range(12)
            def cls(self,i):
                return 'TAmmunition' if i<5 else 'TMountedWeaponDescriptor' if i<10 else 'TTurretTwoAxisDescriptor'
            def read(self,i):
                if i<5:
                    return dict(TypeArme=MMG,Arme=5 if i==0 else 0,
                                Caliber='b23c1c2502000000' if i==2 else 'b26c948500000000')
                if i<10:
                    return dict(Ammunition={'ref':i-5},SalvoStockIndex=int(i==8))
                return dict(MountedWeaponDescriptorList=[{'ref':j} for j in (range(5,9) if i==10 else [9])])
        self.assertEqual(reclassifications(DB()),{0:HMG,1:HMG})

    def test_other_uses_half_max_and_zero_stays_zero(self):
        self.assertEqual(projectile_range(dict(PorteeMaximaleTBA=200,PorteeMaximaleHA=300),Kind.OTHER),(150,'half-AA'))
        self.assertEqual(projectile_range(dict(PorteeMaximale=1000),Kind.ATGM),(0,'half-AA'))


if __name__=='__main__':unittest.main()
