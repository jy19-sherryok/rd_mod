import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.classification import classify, Kind, GUIDED_BOMB_TOKEN, RPG_TOKEN


class Categories(unittest.TestCase):
    def test_ecm_guidance(self):
        from weapon_targets.ammo_tags import missile_accuracy, RADAR, SEMIACTIVE_RADAR, SALH
        for kind in (Kind.RADAR_AA,Kind.RADAR_AAM):
            self.assertEqual(missile_accuracy(dict(Caliber=RADAR),kind),'SARH')
            self.assertEqual(missile_accuracy(dict(Caliber=RADAR,IsFireAndForget=True),kind),'ECM_SENSITIVE')
        self.assertEqual(missile_accuracy(dict(Caliber=SEMIACTIVE_RADAR),Kind.ANTISHIP),'SARH')
        for kind in (Kind.ATGM,Kind.IR_AA,Kind.OTHER):
            self.assertEqual(missile_accuracy(dict(Caliber=SALH),kind),'SALH')
        ir=dict(Caliber='a97a9bf73a4f0000',IsFireAndForget=True)
        self.assertEqual(missile_accuracy(ir,Kind.IR_AA),'ECM_EXEMPT_IR')
        self.assertEqual(missile_accuracy(ir,Kind.ATGM),'ECM_SENSITIVE')

    def test_pods_and_mlrs_have_distinct_paths(self):
        from weapon_targets.ammo_tags import describe
        for projectile,token in ((0,'295d975ec5010000'),(1,'e8ac9b56c95d0000')):
            row=dict(TypeArme=token,ProjectileType=projectile)
            kind=classify(row)
            self.assertEqual(kind,Kind.INDIRECT)
            tags=describe(row,kind,[])
            self.assertIn('ROCKET',tags)
            self.assertEqual('DIRECT' in tags,projectile==0)

    def test_classified_input_is_rejected_before_rebuilding(self):
        from types import SimpleNamespace
        from weapon_targets.build_data import recipe
        db=SimpleNamespace(o=[b''],cls=lambda i:'TUniteDescriptor',
                           read=lambda i:{'ClassNameForDebug':'Missile_HJ9_WT_ATGM'})
        with self.assertRaisesRegex(ValueError,'Already classified input'):
            recipe(SimpleNamespace(db=db),{})
    def test_atgm_ship_range_does_not_mean_asm(self):
        a=dict(ProjectileType=5,TypeArme='57e42d0000000000',PorteeMaximale=100,PorteeMaximaleBateaux=100)
        self.assertEqual(classify(a),Kind.ATGM)
        a['PorteeMaximaleBateaux']=80
        self.assertEqual(classify(a),Kind.ATGM)
    def test_non_radar_command_and_ir_share_category(self):
        for weapon in ('d7d2010000000000','d7d245de02000000','d7b2000000000000'):
            a=dict(ProjectileType=5,TypeArme=weapon,PorteeMaximaleTBA=100)
            self.assertEqual(classify(a),Kind.IR_AA)
            a['Guidance']=1
            self.assertEqual(classify(a),Kind.RADAR_AAM if weapon=='d7b2000000000000' else Kind.RADAR_AA)
    def test_gun_is_not_radar_missile(self):
        self.assertEqual(classify(dict(Guidance=1,PorteeMaximaleTBA=100)),Kind.OTHER)
    def test_pgm_before_existing_interception_surface(self):
        a=dict(ProjectileType=5,TypeArme=GUIDED_BOMB_TOKEN,PorteeMaximale=100)
        self.assertEqual(classify(a,native_antiship=True),Kind.GUIDED_BOMB)
    def test_no_targetable_fake_inventory(self):
        self.assertEqual(classify(dict(ProjectileType=5,TypeArme='57e42d0000000000')),Kind.OTHER)
    def test_artillery_and_rocket_same_class(self):
        for token in ('b7fae72e4f4b0000','e8ac9b56c95d0000'):
            self.assertEqual(classify(dict(ProjectileType=1,TypeArme=token)),Kind.INDIRECT)
    def test_infantry_rocket_separate_from_mlrs_and_atgm(self):
        self.assertEqual(classify(dict(TypeArme=RPG_TOKEN,PorteeMaximale=52000)),Kind.RPG)
        self.assertEqual(classify(dict(TypeArme=RPG_TOKEN,ProjectileType=1)),Kind.INDIRECT)
        self.assertNotEqual(classify(dict(TypeArme='e1d2010000000000')),Kind.RPG)


if __name__=='__main__': unittest.main()
