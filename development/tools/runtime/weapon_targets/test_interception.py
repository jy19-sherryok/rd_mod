import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.classification import Kind
from weapon_targets.interception import group,envelope
from weapon_targets.gun_classes import family, LMG, MMG, HMG, ROTARY, AUTOCANNON, reclassifications


class Ranges(unittest.TestCase):
    def test_explicit_permissions(self):
        for kind in Kind:
            self.assertEqual(group({},kind),kind.name if kind in (Kind.RADAR_AA,Kind.RADAR_AAM) else None)
        self.assertEqual(group({},Kind.IR_AA,aps=True),'APS')
        self.assertEqual(group({},Kind.IR_AA,ship_def=True),'SHIP_DEF')
        self.assertIsNone(group({},Kind.IR_AA))
        for native,role in [(LMG,'LIGHT_MG'),(MMG,'LIGHT_MG'),(HMG,'HEAVY_GUN')]:
            gun=dict(TypeArme=native,Caliber='b23c1c2502000000')
            self.assertEqual(group(gun,Kind.OTHER),role)
            self.assertIsNone(group(gun,Kind.OTHER,fixed=True))
        gun=dict(TypeArme=ROTARY,Caliber='b21c0c0000000000',PorteeMaximaleTBA=120,Arme=3)
        self.assertEqual(group(gun,Kind.OTHER),'HEAVY_GUN')
        gun['PorteeMaximaleHA']=100
        self.assertEqual(group(gun,Kind.OTHER),'IR_GUN')
        gun['Guidance']=1
        self.assertEqual(group(gun,Kind.OTHER),'RADAR_GUN')
        self.assertIsNone(group(gun,Kind.OTHER,fixed=True))
        self.assertEqual(group(gun,Kind.OTHER,ship_def=True),'SHIP_DEF')

    def test_maximum_all_unit_channels_only(self):
        for field in ('PorteeMaximale','PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux'):
            a={field:200,'PorteeMaximaleProjectile':800}
            self.assertEqual(envelope(a,'SHIP_DEF',1.5)[:2],(200,200))
            self.assertEqual(envelope(dict(a,Guidance=1),'RADAR_AAM',1.5)[:2],(200,300))
            self.assertEqual(envelope(a,None,1.5)[:2],(0,0))
        self.assertEqual(envelope({},'HEAVY_GUN',1.5)[:2],(0,0))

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


if __name__=='__main__':unittest.main()
