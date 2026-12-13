import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.ammo_tags import catalog, common_tags, damage, describe, registry
from weapon_targets.classification import Kind


class TagTests(unittest.TestCase):
    def test_families(self):
        for k,expected in [(0,'SMALL_ARMS'),(1,'HMG'),(3,'HE'),(4,'UNSPECIFIED'),
                           (5,'KE'),(34,'KE'),(35,'HEAT'),(64,'HEAT'),(65,'UNSPECIFIED')]:
            self.assertEqual(damage({'Arme':k}),expected)
        self.assertEqual(damage({}),'UNSPECIFIED')
        self.assertEqual(damage(dict(Arme=3,PhysicalDamages=0)),'NO_DIRECT_DAMAGE')

    def test_template_exceptions(self):
        a=dict(Arme=40,IsSubAmmunition=True,ProjectileType=1,SmokeDescriptor={'ref':1})
        tags=describe(a,Kind.INDIRECT,{'ILLUMINATION','EFFECT_ONLY'})
        self.assertEqual(tags,{'SHELL','ILLUMINATION','EFFECT_ONLY','NO_DIRECT_DAMAGE'})
        self.assertEqual(describe(a,Kind.OTHER,{'INVENTORY'}),{'INVENTORY','NO_DIRECT_DAMAGE'})

    def test_independent_attributes(self):
        a=dict(Arme=3,ProjectileType=5)
        self.assertEqual(describe(a,Kind.GUIDED_BOMB,{'DATALINK'}),{'BOMB','DATALINK','HE'})
        self.assertEqual(describe(a,Kind.OTHER,{'EXTENSION'}),{'MISSILE','HE','EXTENSION'})
        self.assertEqual(describe(dict(a,TypeArme='e8ac9b56c95d0000',IsSubAmmunition=True),
                                  Kind.INDIRECT,set()),{'ROCKET','HE','CLUSTER'})

    def test_shared_entities_do_not_inherit_private_tags(self):
        families={'HE','HEAT'}
        rows=[{'PROXY','HE','SMOKE'},{'PROXY','HEAT'}]
        self.assertEqual(common_tags(rows,families),{'PROXY','VARIABLE_PAYLOAD'})
        self.assertEqual(common_tags(rows[::-1],families),{'PROXY','VARIABLE_PAYLOAD'})
        self.assertEqual(common_tags([{'HE','BOMB'},{'HE','BOMB','FIRE_EFFECT'}],families),{'HE','BOMB'})

    def test_schema_accepts_extensions_and_rejects_collisions(self):
        def spec(extra):
            return dict(schema=1,groups=dict(damage={'HE':4},extra=extra))
        self.assertEqual(registry(spec({'MY_EFFECT':63}))['MY_EFFECT'],63)
        for extra in ({'HE':5},{'BAD':4},{'bad':6},{'BAD':64},{'BAD':-1}):
            with self.assertRaises(ValueError):
                registry(spec(extra))

    def test_unresolved_binding_blocks_generation(self):
        class Empty:
            o=[]
        spec=dict(schema=1,groups={'damage':{'HE':1}},
                  bindings=[dict(guid='a'*32,tags=['HE'],name='missing')])
        graph=dict(ammo=1,top_ammo=2)
        report=dict(ammunition=[],aps=dict(ammo=3),c625=dict(gun=4,aa=5),fixed_wing=[],missile=dict(graph,hj8=graph))
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            catalog(Empty(),report,spec)


if __name__=='__main__':
    unittest.main()
