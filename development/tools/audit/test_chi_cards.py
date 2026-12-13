import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from chi_cards import check, evidence


class SpawnCheck(unittest.TestCase):
    card = dict(id='L_a', unit=123, source='CHI_L_A', serializer_id=101, name='A')
    unit = dict(object=123, name='Unit_RD_CHI_L_A', position=[1.,2.,3.], hp=5.)

    def test_deduplicate(self):
        s = dict(tick=1, entities=[self.unit,self.unit])
        self.assertEqual(check([self.card],[('a',s),('b',s)]),[('a',1,101,'A',5.)])

    def test_not_spawned(self):
        for patch in (dict(object=9),dict(name='transport'),dict(hp=0),dict(hp=float('nan')),
                      dict(position=None),dict(position=[0,0,0]),dict(position=[0,0,float('inf')])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check([self.card],[('a',dict(tick=1,entities=[dict(self.unit,**patch)]))])

    def test_no_tick(self):
        with self.assertRaises(ValueError):
            check([self.card],[('a',dict(tick=0,entities=[self.unit]))])

    def test_partial_batch(self):
        other = dict(self.card,unit=12,id='L_b')
        with self.assertRaisesRegex(ValueError,'L_b'):
            check([self.card,other],[('a',dict(tick=1,entities=[self.unit]))])

    def test_archive_fingerprint(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'report.json').write_text(json.dumps(dict(ndf_sha256='a',china=dict(cards=[self.card]))))
            sample = dict(tick=1,entities=[self.unit])
            record = folder/'chi-live-example.json'
            record.write_text(json.dumps(dict(ndf_sha256='b',samples=[sample])))
            with self.assertRaisesRegex(ValueError,'Wrong NDF'):
                evidence(folder,1)
            record.write_text(json.dumps(dict(ndf_sha256='a',samples=[sample])))
            self.assertEqual(len(evidence(folder,1)[2]),1)


if __name__=='__main__':
    unittest.main()
